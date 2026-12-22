package io.github.avtarfr.kurooto;

import android.Manifest;
import android.app.Activity;
import android.app.AlarmManager;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.BatteryManager;
import android.os.Build;
import android.os.PowerManager;
import android.os.SystemClock;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** The phone's senses (0.8.0): each one off until you switch it on in the Phone tab. Every 15 minutes (Android batches
 *  the alarm, so it's cheap) it takes one reading of each sensor that's on, keeps it as a 5-minute bin on this phone, and
 *  sends what it holds, sealed with this phone's key, to your computer through the call line (the line can't read it; if
 *  your computer is off it waits there). Motion is worked out here from the step counter's change and the accelerometer's
 *  spread; neither leaves the phone. The microphone isn't a sense. A sense that's on but can't read says why (status).
 *  Rules: SensesRules. */
public class Senses extends BroadcastReceiver {
    static final String ACTION = "io.github.avtarfr.kurooto.SENSES";
    static final long EVERY_MS = 15 * 60_000L;
    static final int HOLD_MAX = 300;
    private static final String P = "senses";
    private static boolean unlockReceiverOn = false;

    @Override public void onReceive(Context c, Intent i) {
        final PendingResult pr = goAsync();
        new Thread(() -> {
            try { sample(c.getApplicationContext()); } catch (Exception ignored) { } finally { pr.finish(); }
        }).start();
    }

    // ------------------------------------------------------------------------------------------------ switches
    static SharedPreferences sp(Context c) { return c.getSharedPreferences(P, Context.MODE_PRIVATE); }
    static boolean on(Context c, String sensor) { return sp(c).getBoolean("on." + sensor, false); }
    static boolean any(Context c) {
        for (String s : SensesRules.SENSORS) if (on(c, s)) return true;
        return false;
    }

    static String label(String s) {
        switch (s) {
            case "screen": return "Screen on and unlocks";
            case "charging": return "Charging";
            case "motion": return "Moving (still, walking, in a vehicle)";
            case "light": return "Room light (dark, dim, bright)";
            case "places": return "Arriving at and leaving your saved places";
            case "headphones": return "Headphones connected";
            case "dnd": return "Do Not Disturb";
            case "alarm": return "Your next alarm";
            default: return s;
        }
    }

    static String note(String s) {
        switch (s) {
            case "motion": return "Needs the physical activity permission.";
            case "places": return "Needs location reminders on (Places).";
            default: return "";
        }
    }

    /** Switch one on or off. Turning on may ask for the permission it needs; it takes effect once that's allowed. */
    static void set(Activity a, String sensor, boolean value) {
        sp(a).edit().putBoolean("on." + sensor, value).apply();
        if (value) {
            if (sensor.equals("motion") && Build.VERSION.SDK_INT >= 29
                    && a.checkSelfPermission(Manifest.permission.ACTIVITY_RECOGNITION) != PackageManager.PERMISSION_GRANTED) {
                a.requestPermissions(new String[]{Manifest.permission.ACTIVITY_RECOGNITION}, 71);
            }
        } else {
            clearHeld(a, sensor);
        }
        schedule(a);
        if (sensor.equals("screen")) watchUnlocks(a);
    }

    // ------------------------------------------------------------------------------------------------ schedule
    /** Set (or cancel) the repeating alarm; call at app start, after boot and whenever a switch changes. */
    static void schedule(Context c) {
        try {
            AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
            PendingIntent pi = PendingIntent.getBroadcast(c, 710, new Intent(c, Senses.class).setAction(ACTION),
                    PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0));
            if (!Prefs.paired(c) || !any(c)) { am.cancel(pi); return; }
            am.setInexactRepeating(AlarmManager.ELAPSED_REALTIME_WAKEUP, SystemClock.elapsedRealtime() + 60_000L, EVERY_MS, pi);
        } catch (Exception ignored) { }
    }

    /** Unlocks are counted by a receiver that lives while the app's process does (Android won't start one for us). */
    static synchronized void watchUnlocks(Context c) {
        if (unlockReceiverOn || !on(c, "screen")) return;
        unlockReceiverOn = true;
        final Context app = c.getApplicationContext();
        app.registerReceiver(new BroadcastReceiver() {
            @Override public void onReceive(Context x, Intent i) {
                if (Intent.ACTION_USER_PRESENT.equals(i.getAction())) sp(x).edit().putInt("unlocks", sp(x).getInt("unlocks", 0) + 1).apply();
            }
        }, new IntentFilter(Intent.ACTION_USER_PRESENT));
    }

    // ------------------------------------------------------------------------------------------------ readings
    static void sample(Context c) {
        if (!Prefs.paired(c) || !any(c)) return;
        long now = System.currentTimeMillis();
        List<String> held = held(c);
        try {
            if (on(c, "screen")) {
                PowerManager pm = (PowerManager) c.getSystemService(Context.POWER_SERVICE);
                int unlocks = sp(c).getInt("unlocks", 0);
                sp(c).edit().putInt("unlocks", 0).apply();
                held = SensesRules.keep(held, SensesRules.bin("screen", now, new String[]{"unlocks", "on_min"},
                        new Object[]{unlocks, pm.isInteractive() ? 15 : 0}), HOLD_MAX);
            }
            if (on(c, "charging")) {
                Intent b = c.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
                int st = b == null ? 0 : b.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0);
                held = SensesRules.keep(held, SensesRules.bin("charging", now, new String[]{"on"}, new Object[]{st != 0 ? 1 : 0}), HOLD_MAX);
            }
            if (on(c, "motion") || on(c, "light")) held = motionAndLight(c, now, held);
            if (on(c, "headphones")) {
                AudioManager am = (AudioManager) c.getSystemService(Context.AUDIO_SERVICE);
                boolean any = false;
                if (Build.VERSION.SDK_INT >= 23) {
                    for (AudioDeviceInfo d : am.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) {
                        int t = d.getType();
                        if (t == AudioDeviceInfo.TYPE_WIRED_HEADPHONES || t == AudioDeviceInfo.TYPE_WIRED_HEADSET
                                || t == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP || t == AudioDeviceInfo.TYPE_BLUETOOTH_SCO) any = true;
                    }
                }
                held = SensesRules.keep(held, SensesRules.bin("headphones", now, new String[]{"on"}, new Object[]{any ? 1 : 0}), HOLD_MAX);
            }
            if (on(c, "dnd") && Build.VERSION.SDK_INT >= 23) {
                NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
                boolean dnd = nm.getCurrentInterruptionFilter() > NotificationManager.INTERRUPTION_FILTER_ALL;
                held = SensesRules.keep(held, SensesRules.bin("dnd", now, new String[]{"on"}, new Object[]{dnd ? 1 : 0}), HOLD_MAX);
            }
            if (on(c, "alarm")) {
                AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
                AlarmManager.AlarmClockInfo next = am.getNextAlarmClock();
                held = SensesRules.keep(held, SensesRules.bin("alarm", now, new String[]{"at"}, new Object[]{next == null ? 0 : next.getTriggerTime()}), HOLD_MAX);
            }
            held = SensesRules.keep(held, SensesRules.status(now, status(c)), HOLD_MAX);
        } catch (Exception ignored) { }
        saveHeld(c, held);
        send(c);
    }

    /** What a sense that's on says beside its readings, as {sense, word} pairs for the computer: why it can't read
     *  (its words for each are in mind/senses/phone.py NEEDS), and "ok" for places when a crossing would be heard. */
    static List<String[]> status(Context c) {
        List<String[]> out = new ArrayList<>();
        if (on(c, "motion") && Build.VERSION.SDK_INT >= 29
                && c.checkSelfPermission(Manifest.permission.ACTIVITY_RECOGNITION) != PackageManager.PERMISSION_GRANTED) {
            out.add(new String[]{"motion", "activity"});
        }
        if (on(c, "places")) {
            String why = Places.lack(c);
            out.add(new String[]{"places", why.isEmpty() ? "ok" : why});
        }
        return out;
    }

    /** Motion (the step counter's change since the last reading plus the accelerometer's spread over two seconds) and
     *  light (one reading), taken together with one short listener. The raw readings stay here. */
    private static List<String> motionAndLight(Context c, long now, List<String> held) {
        final SensorManager sm = (SensorManager) c.getSystemService(Context.SENSOR_SERVICE);
        if (sm == null) return held;
        final double[] mags = new double[200];
        final int[] n = {0};
        final float[] steps = {-1};
        final float[] lux = {-1};
        SensorEventListener l = new SensorEventListener() {
            @Override public void onSensorChanged(SensorEvent e) {
                switch (e.sensor.getType()) {
                    case Sensor.TYPE_ACCELEROMETER:
                        if (n[0] < mags.length) mags[n[0]++] = Math.sqrt(e.values[0] * e.values[0] + e.values[1] * e.values[1] + e.values[2] * e.values[2]);
                        break;
                    case Sensor.TYPE_STEP_COUNTER: steps[0] = e.values[0]; break;
                    case Sensor.TYPE_LIGHT: lux[0] = e.values[0]; break;
                    default: break;
                }
            }
            @Override public void onAccuracyChanged(Sensor s, int a) { }
        };
        if (on(c, "motion")) {
            Sensor acc = sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), st = sm.getDefaultSensor(Sensor.TYPE_STEP_COUNTER);
            if (acc != null) sm.registerListener(l, acc, SensorManager.SENSOR_DELAY_GAME);
            if (st != null) sm.registerListener(l, st, SensorManager.SENSOR_DELAY_NORMAL);
        }
        if (on(c, "light")) { Sensor li = sm.getDefaultSensor(Sensor.TYPE_LIGHT); if (li != null) sm.registerListener(l, li, SensorManager.SENSOR_DELAY_NORMAL); }
        try { Thread.sleep(2500); } catch (InterruptedException ignored) { }
        sm.unregisterListener(l);
        if (steps[0] >= 0 && on(c, "motion")) {
            SharedPreferences s = sp(c);
            int since = (int) Math.max(0, steps[0] - s.getFloat("stepsLast", steps[0]));
            s.edit().putFloat("stepsLast", steps[0]).apply();
            double[] w = java.util.Arrays.copyOf(mags, n[0]);
            held = SensesRules.keep(held, SensesRules.bin("motion", now, new String[]{"state", "min"},
                    new Object[]{SensesRules.motion(since, SensesRules.spread(w)), 15}), HOLD_MAX);
        }
        if (lux[0] >= 0 && on(c, "light")) held = SensesRules.keep(held, SensesRules.bin("light", now, new String[]{"band"}, new Object[]{SensesRules.light(lux[0])}), HOLD_MAX);
        return held;
    }

    /** Arriving at or leaving a saved place (Places calls this): the label the computer already knows. */
    static void place(Context c, String name, boolean arrive) {
        if (!on(c, "places")) return;
        List<String> held = held(c);
        held = SensesRules.keep(held, SensesRules.bin("places", System.currentTimeMillis(), new String[]{"event", "label"}, new Object[]{arrive ? "arrive" : "leave", name}), HOLD_MAX);
        saveHeld(c, held);
        send(c);
    }

    // ------------------------------------------------------------------------------------------------ held and sent
    static synchronized List<String> held(Context c) {
        List<String> out = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(sp(c).getString("held", "[]"));
            for (int i = 0; i < a.length(); i++) out.add(a.getString(i));
        } catch (Exception ignored) { }
        return out;
    }

    static synchronized void saveHeld(Context c, List<String> held) { sp(c).edit().putString("held", new JSONArray(held).toString()).apply(); }

    static synchronized void clearHeld(Context c, String sensor) {
        List<String> keep = new ArrayList<>();
        for (String b : held(c)) if (!b.startsWith("{\"s\":\"" + sensor + "\"")) keep.add(b);
        saveHeld(c, keep);
    }

    /** Send what's held, 40 bins at a time; kept for next time if the line can't be reached. When your computer is off the
     *  line keeps one sealed batch for it, and nothing more is sent while that batch still waits there (what comes
     *  meanwhile stays here, up to HOLD_MAX), so the senses never crowd the line's room for chat and answers; once your
     *  computer has taken it, the next reading sends again (SensesRules.maySend). Call off the main thread. */
    static synchronized void send(Context c) {
        List<String> held = held(c);
        if (held.isEmpty()) return;
        SharedPreferences s = sp(c);
        if (s.contains("queuedAt")) s.edit().remove("queuedAt").apply(); // before 0.8.13: a 12-hour hold by the clock
        String onLine = s.getString("onLine", "");
        if (!onLine.isEmpty()) {
            if (!SensesRules.maySend(onLine, Chat.lineWaiting(c))) return;
            s.edit().remove("onLine").apply();
        }
        try {
            while (!held.isEmpty()) {
                int n = Math.min(40, held.size());
                JSONArray bins = new JSONArray();
                for (String b : held.subList(0, n)) bins.put(new JSONObject(b));
                String id = Chat.newId();
                int r = Chat.sendSenses(c, id, bins);
                if (r == 0) break;
                held = new ArrayList<>(held.subList(n, held.size()));
                if (r == 2) { s.edit().putString("onLine", id).apply(); break; }
            }
        } catch (Exception ignored) { }
        saveHeld(c, held);
    }
}
