package io.github.avtarfr.kurooto;

import java.util.ArrayList;
import java.util.List;

/** The phone senses' plain rules (0.8.0): motion, light, bins, what a sense lacks, what is held. */
public class SensesTest {
    static int failed = 0;

    static void check(boolean ok, String what) {
        if (!ok) { failed++; System.out.println("FAIL: " + what); }
    }

    public static void main(String[] a) {
        check(SensesRules.motion(10, 1.5).equals("walking"), "steps and shaking: walking");
        check(SensesRules.motion(0, 0.02).equals("still"), "nothing: still");
        check(SensesRules.motion(0, 0.4).equals("vehicle"), "a steady shake without steps: a vehicle");
        check(!SensesRules.motion(1, 0.5).equals("walking"), "one step is not walking");
        check(SensesRules.light(2).equals("dark") && SensesRules.light(50).equals("dim") && SensesRules.light(500).equals("bright"), "light bands");
        check(Math.abs(SensesRules.spread(new double[]{9.8, 9.8, 9.8})) < 1e-9, "no shake: no spread");
        check(SensesRules.spread(new double[]{9, 11, 9, 11}) > 0.9, "shaking has spread");
        check(SensesRules.spread(new double[]{1}) == 0, "one sample has no spread");
        check(SensesRules.bin(1_000_000_123L) % SensesRules.BIN_MS == 0, "bins start on five minutes");
        String b = SensesRules.bin("charging", 1_000_000_123L, new String[]{"on"}, new Object[]{1});
        check(b.equals("{\"s\":\"charging\",\"t\":" + SensesRules.bin(1_000_000_123L) + ",\"on\":1}"), "a bin's shape: " + b);
        String w = SensesRules.bin("places", 5, new String[]{"event", "label"}, new Object[]{"arrive", "the \"lab\"\n"});
        check(w.contains("\"label\":\"the  lab\"") || !w.contains("\n"), "quotes and newlines can't break the JSON: " + w);
        check(SensesRules.bin("microphone", 5, new String[]{"level"}, new Object[]{3}).isEmpty(), "no microphone sensor exists");
        check(!SensesRules.known("microphone") && SensesRules.known("alarm"), "the sensor list");
        check(!SensesRules.known("steps") && !SensesRules.known("usage") && !SensesRules.known("wifi"), "dropped in 0.10.7");
        check(SensesRules.placesNeed(true, true, true, 1, 1).isEmpty(), "nothing lacking");
        check(SensesRules.placesNeed(false, false, false, 0, 0).equals("location"), "no permission is said first");
        check(SensesRules.placesNeed(false, true, true, 1, 0).equals("places_off"), "location reminders off");
        check(SensesRules.placesNeed(true, true, false, 1, 1).equals("location_off"), "location off");
        check(SensesRules.placesNeed(true, true, true, 0, 0).equals("no_place"), "no place saved");
        check(SensesRules.placesNeed(true, true, true, 2, 1).equals("no_alert"), "a place with no alert");
        List<String[]> words = new ArrayList<>();
        check(SensesRules.status(5, words).isEmpty(), "nothing to say: no bin");
        words.add(new String[]{"motion", "activity"});
        words.add(new String[]{"places", "ok"});
        String st = SensesRules.status(5, words);
        check(st.equals("{\"s\":\"status\",\"t\":0,\"motion\":\"activity\",\"places\":\"ok\"}"), "the status bin: " + st);
        List<String> two = SensesRules.keep(new ArrayList<>(), SensesRules.bin("places", 5, new String[]{"event", "label"}, new Object[]{"leave", "a"}), 5);
        two = SensesRules.keep(two, SensesRules.bin("places", 6, new String[]{"event", "label"}, new Object[]{"arrive", "b"}), 5);
        check(two.size() == 2, "leaving one place and reaching the next in five minutes: both are kept");
        check(SensesRules.keep(two, "", 5).size() == 2, "an empty bin changes nothing");
        List<String> held = new ArrayList<>();
        held = SensesRules.keep(held, SensesRules.bin("charging", 300_000L, new String[]{"on"}, new Object[]{0}), 5);
        held = SensesRules.keep(held, SensesRules.bin("charging", 300_500L, new String[]{"on"}, new Object[]{1}), 5);
        check(held.size() == 1 && held.get(0).contains("\"on\":1"), "the same bin is replaced by the later reading");
        for (int i = 0; i < 10; i++) held = SensesRules.keep(held, SensesRules.bin("light", i * 300_000L + 1_000_000L, new String[]{"band"}, new Object[]{"dim"}), 5);
        check(held.size() == 5, "past the limit the oldest go");
        // 0.8.13: a batch kept on the line holds the phone back only while it still waits there, never by the clock
        check(SensesRules.maySend("", null) && SensesRules.maySend(null, null), "nothing on the line: send");
        check(!SensesRules.maySend("a1", java.util.Arrays.asList("x9", "a1")), "the batch still waits on the line: hold");
        check(SensesRules.maySend("a1", java.util.Arrays.asList("x9")), "your computer took the batch: send again at once");
        check(SensesRules.maySend("a1", new ArrayList<>()), "the line holds nothing from this phone: send");
        check(!SensesRules.maySend("a1", null), "the line can't be asked: hold, ask again next time");
        if (failed > 0) { System.out.println(failed + " failed"); System.exit(1); }
        System.out.println("SensesTest ok");
    }
}
