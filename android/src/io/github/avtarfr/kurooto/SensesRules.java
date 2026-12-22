package io.github.avtarfr.kurooto;

import java.util.ArrayList;
import java.util.List;

/** The plain rules behind the phone's senses (0.8.0), kept free of Android so the JVM tests can run them: what a
 *  reading becomes (a bin: sensor, time, fields), the motion state from steps and shaking, the light band, and what a
 *  sense lacks. Nothing here reads a sensor; Senses does, and hands numbers to these. */
final class SensesRules {
    static final String[] SENSORS = {"screen", "charging", "motion", "light", "places", "headphones", "dnd", "alarm"};
    static final long BIN_MS = 5 * 60_000L;
    static final double SHAKE_WALK = 1.2;   // accelerometer standard deviation (m/s2) that, with steps, means walking
    static final double SHAKE_VEHICLE = 0.25; // a steady low shake with no steps: in a vehicle
    static final double SHAKE_STILL = 0.08;
    static final float DARK_LUX = 10, DIM_LUX = 100;

    private SensesRules() { }

    static boolean known(String sensor) {
        for (String s : SENSORS) if (s.equals(sensor)) return true;
        return false;
    }

    /** The start of the 5-minute bin a time falls in. */
    static long bin(long ms) { return ms - (ms % BIN_MS); }

    /** still, walking or vehicle, from the steps counted in the sample window and the accelerometer's spread. */
    static String motion(int steps, double shake) {
        if (steps >= 3 && shake >= SHAKE_STILL) return "walking";
        if (steps < 3 && shake >= SHAKE_VEHICLE && shake < SHAKE_WALK) return "vehicle";
        return "still";
    }

    /** dark, dim or bright from the ambient light in lux. */
    static String light(float lux) { return lux < DARK_LUX ? "dark" : lux < DIM_LUX ? "dim" : "bright"; }

    /** The standard deviation of a window of accelerometer magnitudes. */
    static double spread(double[] mags) {
        if (mags == null || mags.length < 2) return 0;
        double m = 0;
        for (double v : mags) m += v;
        m /= mags.length;
        double s = 0;
        for (double v : mags) s += (v - m) * (v - m);
        return Math.sqrt(s / mags.length);
    }

    /** Why the places sense can't hear of a crossing, or "" when it can: location not allowed all the time, location
     *  reminders off on this phone, location off, no place saved, or a saved place whose alert isn't set. */
    static String placesNeed(boolean remindersOn, boolean permitted, boolean locationOn, int places, int alerts) {
        return !permitted ? "location" : !remindersOn ? "places_off" : !locationOn ? "location_off"
                : places == 0 ? "no_place" : alerts < places ? "no_alert" : "";
    }

    /** The bin beside the readings, {"s": "status", "t": ms, sense: word}: which senses can't read and why, and "ok" for
     *  places when it can (no crossing isn't silence). "" when there's nothing to say. A computer older than 0.10.7
     *  ignores it. */
    static String status(long ms, List<String[]> words) {
        if (words.isEmpty()) return "";
        StringBuilder b = new StringBuilder("{\"s\":\"status\",\"t\":").append(bin(ms));
        for (String[] w : words) b.append(",\"").append(w[0]).append("\":\"").append(w[1]).append('"');
        return b.append('}').toString();
    }

    /** One reading as the bin the computer takes: {"s": sensor, "t": ms, ...fields}, as JSON text. Fields are numbers or
     *  short words; a label is cut to 30 characters. Returns "" for an unknown sensor. */
    static String bin(String sensor, long ms, String[] keys, Object[] values) {
        if (!known(sensor) || keys.length != values.length) return "";
        StringBuilder b = new StringBuilder("{\"s\":\"").append(sensor).append("\",\"t\":").append(bin(ms));
        for (int i = 0; i < keys.length; i++) {
            b.append(",\"").append(keys[i]).append("\":");
            Object v = values[i];
            if (v instanceof Number) b.append(v);
            else b.append('"').append(String.valueOf(v).replaceAll("[\"\\\\\\p{Cntrl}]", " ").trim()).append('"');
        }
        return b.append('}').toString();
    }

    /** Readings kept until they're sent: the oldest are dropped past `max`, and a bin already there for the same sensor and
     *  time is replaced (a later reading of the same five minutes wins). A place's arrivals and leavings are events, not
     *  readings: all of them are kept (leaving one and reaching the next can fall in the same five minutes). */
    static List<String> keep(List<String> held, String bin, int max) {
        if (bin.isEmpty()) return held;
        List<String> out = new ArrayList<>();
        String key = bin.replaceAll("^(\\{\"s\":\"[a-z]+\",\"t\":\\d+).*$", "$1");
        boolean event = bin.startsWith("{\"s\":\"places\"");
        for (String x : held) if (event || !(x.startsWith(key + ",") || x.equals(key + "}"))) out.add(x);
        out.add(bin);
        while (out.size() > max) out.remove(0);
        return out;
    }

    /** Whether the phone may send what it holds (0.8.13). `onLine`: the id of the batch the call line kept for your
     *  computer while it was off ("" none); `waiting`: the ids the line still holds from this phone, or null when the line
     *  couldn't be asked. Only while that batch still waits does the phone hold back, so at most one batch of senses is
     *  ever on the line, and sending starts again the moment your computer takes it. (Before 0.8.13 a clock did this:
     *  12 hours of nothing after any batch waited, even when your computer was off for ten minutes.) */
    static boolean maySend(String onLine, List<String> waiting) {
        if (onLine == null || onLine.isEmpty()) return true;
        return waiting != null && !waiting.contains(onLine);
    }
}
