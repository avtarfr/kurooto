package io.github.avtarfr.kurooto;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TimeZone;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The chat's rules that need no Android (0.8.10), so `build.sh --test` checks them on the JVM (test/ChatTest.java):
 * the Markdown the bubbles show (blocks and inline spans), session ids, the sealed file links ("f1": the key only in
 * the #fragment), how long your own message stays editable, the 10 MB limit, a new chat's title from its first words,
 * the date separators, the slash-command list, (0.8.16) your computer's read marks, and (0.10.2) maths written in
 * TeX shown with Unicode symbols (since 0.10.3 only where KaTeX can't draw: notifications, a chat's last line;
 * hasMath picks the messages the chat draws with KaTeX).
 */
final class ChatRules {
    private ChatRules() { }

    static final String MAIN = "main";
    /** (0.9.1) The Desk chat: what you and Kurooto said aloud at your desk (calls.chat_desk; sessions.py DESK). */
    static final String DESK = "de5c000000000000";

    /** (0.9.2) A message added to the chat without a notification, sound or vibration (its unread count still shows):
     *  one the call line marked quiet, and anything in the Desk chat (an older call line doesn't mark it). */
    static boolean silent(boolean quiet, String session) {
        return quiet || DESK.equals(session);
    }
    /** Files the chat carries, at most (the call line's limit). */
    static final long FILE_MAX = 10L * 1024 * 1024;
    /** Your own message can be edited for this long after it was sent. */
    static final long EDIT_MS = 15 * 60 * 1000L;
    private static final Pattern SESSION = Pattern.compile("[0-9a-f]{16}");

    /**
     * Read marks from your computer (0.8.16): each session's newest message read there (`computer`, session to message
     * id: the dashboard's Chat page, another phone, or this one), against this phone's own (`phone`, session to the
     * local number "ln" read up to). A mark moves on only to a message this phone has, in that session, and only
     * forward, so reading on either side clears both and nothing read here comes back unread. Returns the sessions
     * whose mark moves, with the new number.
     */
    static Map<String, Long> readMarks(Map<String, Long> phone, Map<String, String> computer, Map<String, Long> lnById,
                                       Map<String, String> sessionById) {
        Map<String, Long> out = new HashMap<>();
        for (Map.Entry<String, String> e : computer.entrySet()) {
            String sid = e.getKey(), id = e.getValue();
            if (!isSession(sid) || id == null || id.isEmpty() || !sid.equals(sessionById.get(id))) continue;
            Long ln = lnById.get(id), had = phone.get(sid);
            if (ln != null && ln > (had == null ? 0L : had)) out.put(sid, ln);
        }
        return out;
    }

    /** A session id the protocol takes: 16 hex characters, or "main". */
    static boolean isSession(String s) {
        return s != null && (MAIN.equals(s) || SESSION.matcher(s).matches());
    }

    static boolean editable(boolean mine, long atSec, long nowMs) {
        return mine && atSec > 0 && nowMs - atSec * 1000 <= EDIT_MS && nowMs - atSec * 1000 >= -60_000;
    }

    static boolean tooBig(long size) {
        return size > FILE_MAX;
    }

    /** "412 KB", "3.4 MB", "900 B". */
    static String size(long n) {
        if (n < 1024) return n + " B";
        if (n < 1024 * 1024) return Math.round(n / 1024.0) + " KB";
        double mb = n / (1024.0 * 1024);
        return (mb < 10 ? String.format(Locale.ROOT, "%.1f", mb) : String.valueOf(Math.round(mb))) + " MB";
    }

    /** A chat's title from its first message, as the computer makes it: the first few words. */
    static String title(String text) {
        String t = text == null ? "" : text.replaceAll("[*_`#>\\[\\]()]", " ").trim().replaceAll("\\s+", " ");
        if (t.isEmpty()) return "New chat";
        String[] w = t.split(" ");
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < w.length && i < 6; i++) {
            if (s.length() + w[i].length() > 40) break;
            if (s.length() > 0) s.append(' ');
            s.append(w[i]);
        }
        if (s.length() == 0) s.append(t, 0, Math.min(40, t.length()));
        return Character.toUpperCase(s.charAt(0)) + s.substring(1);
    }

    /** The two letters on a chat's avatar: the first letters of its first two words ("TO" for "Thesis outline"). */
    static String initials(String title) {
        String t = title == null ? "" : title.trim();
        if (t.isEmpty()) return "?";
        String[] w = t.split("\\s+");
        int a = t.codePointAt(0);
        String s = new String(Character.toChars(a));
        if (w.length > 1 && !w[1].isEmpty() && Character.isLetterOrDigit(w[1].codePointAt(0))) s += new String(Character.toChars(w[1].codePointAt(0)));
        return s.toUpperCase(Locale.ROOT);
    }

    // ------------------------------------------------------------------------------------- the f1 link
    /** A sealed file link from the computer: {where to fetch it, the key (base64url), the name}, or null. The link is
     *  "<line>/file#i=<fid>&k=<key>&n=<name>"; the sealed bytes are at "<line>/sealed/<fid>". */
    static String[] f1(String url) {
        if (url == null || !url.startsWith("https://")) return null;
        int hash = url.indexOf('#');
        if (hash < 0) return null;
        String base = url.substring(0, hash), frag = url.substring(hash + 1);
        if (!base.endsWith("/file")) return null;
        String i = null, k = null, n = "";
        for (String kv : frag.split("&")) {
            int eq = kv.indexOf('=');
            if (eq < 0) continue;
            String key = kv.substring(0, eq), v = decode(kv.substring(eq + 1));
            if ("i".equals(key)) i = v;
            else if ("k".equals(key)) k = v;
            else if ("n".equals(key)) n = v;
        }
        if (i == null || k == null || !i.matches("[A-Za-z0-9_-]{8,64}")) return null;
        return new String[] {base.substring(0, base.length() - "/file".length()) + "/sealed/" + i, k, n};
    }

    private static String decode(String s) {
        try {
            return java.net.URLDecoder.decode(s, "UTF-8");
        } catch (Exception e) {
            return s;
        }
    }

    // ----------------------------------------------------------------------------------- date separators
    /** The separator over a day's messages: "Today", "Yesterday", the weekday within a week, else "3 Oct" (this
     *  year) or "3 Oct 2025". */
    static String day(long atSec, long nowMs, TimeZone tz) {
        Calendar a = Calendar.getInstance(tz, Locale.ENGLISH), n = Calendar.getInstance(tz, Locale.ENGLISH);
        a.setTimeInMillis(atSec * 1000);
        n.setTimeInMillis(nowMs);
        int days = daysBetween(a, n);
        if (days == 0) return "Today";
        if (days == 1) return "Yesterday";
        if (days > 1 && days < 7) return a.getDisplayName(Calendar.DAY_OF_WEEK, Calendar.LONG, Locale.ENGLISH);
        String m = a.getDisplayName(Calendar.MONTH, Calendar.SHORT, Locale.ENGLISH);
        String s = a.get(Calendar.DAY_OF_MONTH) + " " + m;
        return a.get(Calendar.YEAR) == n.get(Calendar.YEAR) ? s : s + " " + a.get(Calendar.YEAR);
    }

    /** The same calendar day. */
    static boolean sameDay(long aSec, long bSec, TimeZone tz) {
        Calendar a = Calendar.getInstance(tz), b = Calendar.getInstance(tz);
        a.setTimeInMillis(aSec * 1000);
        b.setTimeInMillis(bSec * 1000);
        return daysBetween(a, b) == 0;
    }

    private static int daysBetween(Calendar a, Calendar b) {
        Calendar x = (Calendar) a.clone(), y = (Calendar) b.clone();
        for (Calendar c : new Calendar[] {x, y}) {
            c.set(Calendar.HOUR_OF_DAY, 12);
            c.set(Calendar.MINUTE, 0);
            c.set(Calendar.SECOND, 0);
            c.set(Calendar.MILLISECOND, 0);
        }
        return (int) Math.round((y.getTimeInMillis() - x.getTimeInMillis()) / 86_400_000.0);
    }

    /** "10:12" today, "Yest." for yesterday, "Mon" within the week, "3 Oct" before: the time on a chat's row. */
    static String when(long atSec, long nowMs, TimeZone tz) {
        String d = day(atSec, nowMs, tz);
        if ("Today".equals(d)) {
            Calendar a = Calendar.getInstance(tz);
            a.setTimeInMillis(atSec * 1000);
            return String.format(Locale.ROOT, "%02d:%02d", a.get(Calendar.HOUR_OF_DAY), a.get(Calendar.MINUTE));
        }
        if ("Yesterday".equals(d)) return "Yest.";
        if (d.indexOf(' ') < 0) return d.substring(0, 3);
        return d;
    }

    // ----------------------------------------------------------------------------------- slash commands
    /** The commands to list while you type "/…": those whose name starts with what's typed (without the slash), at
     *  most `max`; none once there's a space (you're past the command). Each is {name, help}. */
    static List<String[]> commands(List<String[]> all, String typed, int max) {
        List<String[]> out = new ArrayList<>();
        if (typed == null || !typed.startsWith("/") || typed.contains(" ") || typed.contains("\n")) return out;
        String q = typed.substring(1).toLowerCase(Locale.ROOT);
        for (String[] c : all) {
            String n = c[0].startsWith("/") ? c[0].substring(1) : c[0];
            if (n.toLowerCase(Locale.ROOT).startsWith(q)) out.add(new String[] {n, c.length > 1 ? c[1] : ""});
            if (out.size() >= max) break;
        }
        return out;
    }

    // ------------------------------------------------------------------------------------------ Markdown
    static final int PARA = 0, CODE = 1, BULLET = 2, NUMBER = 3, HEADING = 4, QUOTE = 5;

    /** A block of a message: a paragraph, a fenced code block, a list item (marker: "•" or "3."), a heading, a quote. */
    static final class Block {
        final int kind;
        final String text, marker;
        Block(int kind, String text, String marker) { this.kind = kind; this.text = text; this.marker = marker; }
    }

    private static final Pattern BULLET_RE = Pattern.compile("^\\s{0,6}[-*+]\\s+(.*)$");
    private static final Pattern NUMBER_RE = Pattern.compile("^\\s{0,6}(\\d{1,3})[.)]\\s+(.*)$");
    private static final Pattern HEADING_RE = Pattern.compile("^#{1,4}\\s+(.*)$");

    static List<Block> blocks(String text) {
        List<Block> out = new ArrayList<>();
        if (text == null) return out;
        String[] lines = text.replace("\r\n", "\n").split("\n", -1);
        StringBuilder para = new StringBuilder(), code = null;
        String lang = ""; // (0.10.3) a code block's language, from its fence (its marker): the app's artifact viewer
        for (String line : lines) {
            if (code != null) {
                if (line.trim().startsWith("```")) {
                    out.add(new Block(CODE, trimEnd(code.toString()), lang));
                    code = null;
                } else {
                    if (code.length() > 0) code.append('\n');
                    code.append(line);
                }
                continue;
            }
            if (line.trim().startsWith("```")) {
                flush(out, para);
                code = new StringBuilder();
                lang = line.trim().substring(3).trim().toLowerCase(java.util.Locale.ROOT).replaceAll("[^a-z0-9+#.-]", "");
                continue;
            }
            Matcher m;
            if ((m = BULLET_RE.matcher(line)).matches() && !line.trim().startsWith("**")) {
                flush(out, para);
                out.add(new Block(BULLET, m.group(1), "•"));
            } else if ((m = NUMBER_RE.matcher(line)).matches()) {
                flush(out, para);
                out.add(new Block(NUMBER, m.group(2), m.group(1) + "."));
            } else if ((m = HEADING_RE.matcher(line)).matches()) {
                flush(out, para);
                out.add(new Block(HEADING, m.group(1), ""));
            } else if (line.startsWith("> ") || line.equals(">")) {
                flush(out, para);
                out.add(new Block(QUOTE, line.length() > 2 ? line.substring(2) : "", ""));
            } else if (line.trim().isEmpty()) {
                flush(out, para);
            } else {
                if (para.length() > 0) para.append('\n');
                para.append(line);
            }
        }
        if (code != null) out.add(new Block(CODE, trimEnd(code.toString()), "")); // an unclosed fence: still code
        flush(out, para);
        return out;
    }

    private static void flush(List<Block> out, StringBuilder para) {
        if (para.length() == 0) return;
        out.add(new Block(PARA, para.toString(), ""));
        para.setLength(0);
    }

    private static String trimEnd(String s) {
        int e = s.length();
        while (e > 0 && Character.isWhitespace(s.charAt(e - 1))) e--;
        return s.substring(0, e);
    }

    static final int TEXT = 0, BOLD = 1, ITALIC = 2, MONO = 3, LINK = 4, BOLD_ITALIC = 5;

    /** A run of text with one style; a link has its address. */
    static final class Span {
        final int kind;
        final String text, url;
        Span(int kind, String text, String url) { this.kind = kind; this.text = text; this.url = url; }
    }

    private static final Pattern INLINE = Pattern.compile(
            "`([^`\\n]+)`" // 1 code
            + "|\\*\\*\\*([^*\\n]+?)\\*\\*\\*" // 2 bold italic
            + "|\\*\\*([^*\\n]+?)\\*\\*" // 3 bold
            + "|__([^_\\n]+?)__" // 4 bold
            + "|\\[([^\\]\\n]+)\\]\\((https?://[^)\\s]+)\\)" // 5, 6 a link
            + "|(?<![\\w*])\\*([^*\\s][^*\\n]*?)\\*(?![\\w*])" // 7 italic
            + "|(?<![\\w_])_([^_\\s][^_\\n]*?)_(?![\\w_])" // 8 italic
            + "|(https?://[^\\s<>\"]+[^\\s<>\".,;:!?)\\]])"); // 9 a bare address

    static List<Span> inline(String text) {
        List<Span> out = new ArrayList<>();
        if (text == null || text.isEmpty()) return out;
        Matcher m = INLINE.matcher(text);
        int at = 0;
        while (m.find()) {
            if (m.start() > at) out.add(new Span(TEXT, text.substring(at, m.start()), null));
            if (m.group(1) != null) out.add(new Span(MONO, m.group(1), null));
            else if (m.group(2) != null) out.add(new Span(BOLD_ITALIC, m.group(2), null));
            else if (m.group(3) != null) out.add(new Span(BOLD, m.group(3), null));
            else if (m.group(4) != null) out.add(new Span(BOLD, m.group(4), null));
            else if (m.group(5) != null) out.add(new Span(LINK, m.group(5), m.group(6)));
            else if (m.group(7) != null) out.add(new Span(ITALIC, m.group(7), null));
            else if (m.group(8) != null) out.add(new Span(ITALIC, m.group(8), null));
            else out.add(new Span(LINK, m.group(9), m.group(9)));
            at = m.end();
        }
        if (at < text.length()) out.add(new Span(TEXT, text.substring(at), null));
        return out;
    }

    /** The text without its Markdown marks (what Copy and Share give, and a chat's last line). */
    /** (0.16.1) A message's folded buttons in one line: the first two by name, then how many more. */
    static String folded(List<String> labels) {
        int n = labels.size();
        if (n == 0) return "";
        StringBuilder s = new StringBuilder(labels.get(0));
        if (n > 1) s.append(" · ").append(labels.get(1));
        if (n > 2) s.append(" · ").append(n - 2).append(" more");
        return s.toString();
    }

    static String plain(String text) {
        StringBuilder s = new StringBuilder();
        for (Block b : blocks(text)) {
            if (s.length() > 0) s.append('\n');
            if (b.kind == CODE) { s.append(b.text); continue; }
            if (b.kind == BULLET || b.kind == NUMBER) s.append(b.marker).append(' ');
            for (Span x : inline(b.text)) s.append(x.text);
        }
        return s.toString();
    }

    // ------------------------------------------------------------------------------------------ maths (0.10.2)
    private static final Map<String, String> TEX = new HashMap<>();
    private static final String SUP_FROM = "0123456789+-=()niax", SUP_TO = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵃˣ";
    private static final String SUB_FROM = "0123456789+-=()aeoxijkmnt", SUB_TO = "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓᵢⱼₖₘₙₜ";

    static {
        String[] g = {
            "alpha", "α", "beta", "β", "gamma", "γ", "delta", "δ", "epsilon", "ε", "varepsilon", "ε", "zeta", "ζ",
            "eta", "η", "theta", "θ", "vartheta", "ϑ", "iota", "ι", "kappa", "κ", "lambda", "λ", "mu", "μ", "nu", "ν",
            "xi", "ξ", "pi", "π", "rho", "ρ", "sigma", "σ", "tau", "τ", "upsilon", "υ", "phi", "φ", "varphi", "φ",
            "chi", "χ", "psi", "ψ", "omega", "ω", "Gamma", "Γ", "Delta", "Δ", "Theta", "Θ", "Lambda", "Λ", "Xi", "Ξ",
            "Pi", "Π", "Sigma", "Σ", "Phi", "Φ", "Psi", "Ψ", "Omega", "Ω",
            "cdot", "·", "times", "×", "div", "÷", "pm", "±", "mp", "∓", "leq", "≤", "le", "≤", "geq", "≥", "ge", "≥",
            "neq", "≠", "ne", "≠", "approx", "≈", "sim", "∼", "simeq", "≃", "equiv", "≡", "propto", "∝", "infty", "∞",
            "sum", "∑", "prod", "∏", "int", "∫", "oint", "∮", "partial", "∂", "nabla", "∇", "to", "→", "rightarrow", "→",
            "leftarrow", "←", "Rightarrow", "⇒", "Leftarrow", "⇐", "iff", "⇔", "Leftrightarrow", "⇔", "implies", "⇒",
            "mapsto", "↦", "in", "∈", "notin", "∉", "ni", "∋", "subset", "⊂", "subseteq", "⊆", "supset", "⊃",
            "supseteq", "⊇", "cup", "∪", "cap", "∩", "setminus", "∖", "forall", "∀", "exists", "∃", "neg", "¬",
            "land", "∧", "wedge", "∧", "lor", "∨", "vee", "∨", "emptyset", "∅", "varnothing", "∅", "ldots", "…",
            "cdots", "⋯", "dots", "…", "langle", "⟨", "rangle", "⟩", "circ", "∘", "otimes", "⊗", "oplus", "⊕",
            "perp", "⊥", "parallel", "∥", "angle", "∠", "degree", "°", "ell", "ℓ", "hbar", "ℏ", "Re", "ℜ", "Im", "ℑ",
            "quad", "  ", "qquad", "    ", ",", " ", ";", " ", "!", "", " ", " ", "{", "{", "}", "}", "%", "%",
            "lim", "lim", "sin", "sin", "cos", "cos", "tan", "tan", "log", "log", "ln", "ln", "exp", "exp", "max", "max",
            "min", "min", "det", "det", "sup", "sup", "inf", "inf", "arg", "arg", "dim", "dim", "ker", "ker",
            "left", "", "right", "", "big", "", "Big", "", "displaystyle", "", "limits", "",
        };
        for (int i = 0; i + 1 < g.length; i += 2) TEX.put(g[i], g[i + 1]);
    }

    private static final Map<Character, String> BB = new HashMap<>();
    static {
        BB.put('R', "ℝ"); BB.put('N', "ℕ"); BB.put('Z', "ℤ"); BB.put('Q', "ℚ"); BB.put('C', "ℂ"); BB.put('P', "ℙ"); BB.put('E', "𝔼");
    }

    /** Maths in a message, written in TeX between $…$, $$…$$, \(…\) or \[…\], shown with Unicode symbols: Greek
     *  letters, operators and arrows, x^2 as x², \frac{a}{b} as a/b, \sqrt{x} as √x, \mathbb{R} as ℝ; anything it
     *  doesn't know stays as written. A $ that reads as money (a space after the opening one, a digit after the closing
     *  one) is left alone, and so is text inside `code`. A cheap reading, not a typesetter. */
    static String tex(String text) {
        if (text == null || (text.indexOf('$') < 0 && text.indexOf('\\') < 0)) return text;
        StringBuilder out = new StringBuilder();
        String[] parts = text.split("`", -1);
        for (int k = 0; k < parts.length; k++) {
            if (k > 0) out.append('`');
            out.append(k % 2 == 1 ? parts[k] : texOutside(parts[k]));
        }
        return out.toString();
    }

    /** (0.10.3) Has the text maths in TeX ($…$, $$…$$, \(…\), \[…\]) outside `code`? Then the chat draws it with KaTeX. */
    static boolean hasMath(String text) {
        if (text == null || (text.indexOf('$') < 0 && text.indexOf('\\') < 0)) return false;
        String[] parts = text.split("`", -1);
        for (int k = 0; k < parts.length; k += 2) if (MATH.matcher(parts[k]).find()) return true;
        return false;
    }

    private static final Pattern MATH = Pattern.compile(
        "\\$\\$(.+?)\\$\\$|\\\\\\[(.+?)\\\\\\]|\\\\\\((.+?)\\\\\\)|\\$(?=\\S)([^$\\n]*?\\S)\\$(?!\\d)", Pattern.DOTALL);

    private static String texOutside(String s) {
        Matcher m = MATH.matcher(s);
        StringBuilder out = new StringBuilder();
        int at = 0;
        while (m.find()) {
            out.append(s, at, m.start());
            String body = m.group(1) != null ? m.group(1) : m.group(2) != null ? m.group(2) : m.group(3) != null ? m.group(3) : m.group(4);
            out.append(texBody(body.trim()));
            at = m.end();
        }
        out.append(s.substring(at));
        return out.toString();
    }

    /** One piece of maths (without its $ marks) in Unicode. */
    static String texBody(String t) {
        StringBuilder out = new StringBuilder();
        int i = 0, n = t.length();
        while (i < n) {
            char c = t.charAt(i);
            if (c == '\\' && i + 1 < n) {
                int j = i + 1;
                if (Character.isLetter(t.charAt(j))) { while (j < n && Character.isLetter(t.charAt(j))) j++; } else j++;
                String cmd = t.substring(i + 1, j);
                if (cmd.equals("frac") || cmd.equals("dfrac") || cmd.equals("tfrac")) {
                    String[] a = group(t, j);
                    String[] b = a == null ? null : group(t, Integer.parseInt(a[1]));
                    if (b != null) {
                        out.append(wrap(texBody(a[0]))).append('/').append(wrap(texBody(b[0])));
                        i = Integer.parseInt(b[1]);
                        continue;
                    }
                } else if (cmd.equals("sqrt")) {
                    String[] a = group(t, j);
                    if (a != null) { out.append('√').append(wrap(texBody(a[0]))); i = Integer.parseInt(a[1]); continue; }
                } else if (cmd.equals("mathbb")) {
                    String[] a = group(t, j);
                    if (a != null) {
                        for (char x : a[0].toCharArray()) out.append(BB.containsKey(x) ? BB.get(x) : String.valueOf(x));
                        i = Integer.parseInt(a[1]);
                        continue;
                    }
                } else if (cmd.matches("text|mathrm|mathbf|mathit|mathcal|operatorname|textbf|textit|mathsf|boldsymbol|hat|bar|vec|tilde|overline")) {
                    String[] a = group(t, j);
                    if (a != null) {
                        String inner = cmd.startsWith("text") ? a[0] : texBody(a[0]);
                        out.append(inner);
                        if (cmd.equals("hat")) out.append('̂');
                        else if (cmd.equals("bar") || cmd.equals("overline")) out.append('̄');
                        else if (cmd.equals("vec")) out.append('⃗');
                        else if (cmd.equals("tilde")) out.append('̃');
                        i = Integer.parseInt(a[1]);
                        continue;
                    }
                }
                String sym = TEX.get(cmd);
                out.append(sym != null ? sym : t.substring(i, j));
                i = j;
                continue;
            }
            if ((c == '^' || c == '_') && i + 1 < n) {
                String[] a = group(t, i + 1);
                String raw;
                int next;
                if (a != null) { raw = texBody(a[0]); next = Integer.parseInt(a[1]); }
                else if (t.charAt(i + 1) == '\\') { // x^\infty, x_\alpha: one command
                    int j = i + 2;
                    while (j < n && Character.isLetter(t.charAt(j))) j++;
                    raw = texBody(t.substring(i + 1, j));
                    next = j;
                } else { raw = String.valueOf(t.charAt(i + 1)); next = i + 2; }
                out.append(script(raw, c == '^'));
                i = next;
                continue;
            }
            if (c == '{' || c == '}') { i++; continue; } // a group's braces alone
            out.append(c);
            i++;
        }
        return out.toString();
    }

    /** "{…}" starting at `at` (spaces before it skipped): {its text, the index after it}, or null. */
    private static String[] group(String t, int at) {
        int i = at;
        while (i < t.length() && t.charAt(i) == ' ') i++;
        if (i >= t.length() || t.charAt(i) != '{') return null;
        int depth = 0;
        for (int j = i; j < t.length(); j++) {
            char c = t.charAt(j);
            if (c == '{') depth++;
            else if (c == '}' && --depth == 0) return new String[] {t.substring(i + 1, j), String.valueOf(j + 1)};
        }
        return null;
    }

    /** A fraction's or root's part: as it is when it's a number or one letter (π, x, 2.5), else in brackets. */
    private static String wrap(String s) {
        return s.matches("[\\p{N}.]+|\\p{L}[′]?") ? s : "(" + s + ")";
    }

    /** Raised or lowered: in Unicode's small digits and letters when every character has one, else ^(…) or _(…). */
    private static String script(String s, boolean up) {
        String from = up ? SUP_FROM : SUB_FROM, to = up ? SUP_TO : SUB_TO;
        StringBuilder out = new StringBuilder();
        for (char c : s.toCharArray()) {
            int k = from.indexOf(c);
            if (k < 0) {
                if (up && s.equals("∗")) return "*";
                if (up && (s.equals("′") || s.equals("'"))) return "′";
                return (up ? "^" : "_") + (s.length() == 1 ? s : "(" + s + ")");
            }
            out.append(to.charAt(k));
        }
        return out.toString();
    }
}
