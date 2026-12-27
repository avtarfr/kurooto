"""Voice speed (0.8.16): how long a turn takes, and what makes the wait shorter or feel shorter.

- **Timing** (voice.listen.timing): each turn sent to the AI gets stamps, kept in memory as numbers only: your last
  word (the stretch's end), the words written out, the gate's decision with the face check, the request queued, the
  AI starting on it, its first words, the whole answer, the acknowledgement, the first sound made and the first sound
  playing (when an output, or this computer's player, is handed the sound). One
  voice_timing event per turn (milliseconds from your last word) and the medians in /voice and GET /api/voice.
- **Acknowledgement** (voice.speak.ack): the moment a turn goes to the AI, a short soft sound through the same output,
  unless the answer is already arriving: `tone` (made here, below) or `word` ("Hmm.", made once by the speech engine
  and kept in memory).
- **Streaming** (voice.speak.stream): Stream speaks the answer a sentence at a time as the AI writes it, when the AI
  can stream (providers/base.py: Task.on_text); the rest of the answer is spoken when it's done.
- **A faster brain for plain chat** (voice.listen.fast_brain): chat_only() says whether a turn needs nothing of yours
  and no tools; FastPick picks which AI answers those.

Nothing here keeps or sends words: the Stream holds the answer's text only while it speaks it."""

from __future__ import annotations

import collections
import math
import queue
import re
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from kurooto.modules.voice import shape as shape_mod

if TYPE_CHECKING:
    from kurooto.modules.voice import Speaker

# ---------------------------------------------------------------------------------------------------- timing
# (0.8.17) between "gate" and "sent": "taken" (handed to the routing), then App.handle's own steps (Incoming.mark):
# "mind" (Brain's hooks), "addon_intents" (an add-on's intent classifier), "intents" (Kurooto's own)
# (0.9.2) "live_open": Gemini Live's session ready for the turn (a prewarmed or reused one: at once)
STAMPS = ("text", "gate", "taken", "mind", "addon_intents", "intents", "live_open", "sent", "start", "first_text",
          "answer", "ack", "audio", "play")  # fmt: skip
SHOWN = (("text", "words"), ("gate", "decided"), ("taken", "handed on"), ("addon_intents", "add-on intents"),
         ("intents", "intents"), ("live_open", "Live ready"),
         ("sent", "sent"), ("start", "AI started"), ("first_text", "first words from the AI"),
         ("audio", "first sound made"), ("play", "playing"))  # fmt: skip
KEEP = 20  # turns the medians are taken over


def stamp(turn: dict | None, name: str, at: float | None = None) -> None:
    """The first time `name` happened in this turn (later ones don't move it)."""
    if turn is not None and name not in turn:
        turn[name] = time.monotonic() if at is None else at


def numbers(turn: dict) -> dict:
    """The turn as milliseconds from your last word (only what happened), plus the face check's own wait."""
    end = turn.get("end")
    out: dict = {}
    if end is None:
        return out
    for k in STAMPS:
        if k in turn:
            out[f"{k}_ms"] = max(0, round((turn[k] - end) * 1000))
    for k in ("face_ms", "streamed", "fast", "live", "live_warm", "live_early", "capped"):
        if k in turn:
            out[k] = turn[k]
    return out


def medians(rows) -> dict:
    """Each stamp's median over the kept turns (ms), and how many turns."""
    rows = list(rows)
    out: dict = {"turns": len(rows)}
    for k in (*STAMPS, "face"):
        xs = sorted(r[f"{k}_ms"] for r in rows if f"{k}_ms" in r)
        if xs:
            out[f"{k}_ms"] = xs[len(xs) // 2]
    return out


SPREAD = (("text", "words"), ("sent", "sent"), ("live_open", "Live ready"), ("audio", "first sound made"),
          ("play", "first sound"))  # fmt: skip


def spread(rows) -> dict:
    """(0.9.2, honest latency) p50 and p90 of the stamps that matter, ms from your last word: {key: [p50, p90]}."""
    from kurooto.modules.voice.trace import percentile

    rows = list(rows)
    out = {}
    for k, _label in SPREAD:
        xs = [r[f"{k}_ms"] for r in rows if f"{k}_ms" in r]
        if xs:
            out[k] = [percentile(xs, 0.5), percentile(xs, 0.9)]
    return out


def spread_line(sp: dict, n: int) -> str:
    """'p50 / p90 of 12 turns: words 0.4 / 1.1 s, first sound 1.6 / 3.2 s' or ''."""
    parts = [f"{label} {sp[k][0] / 1000:.1f} / {sp[k][1] / 1000:.1f} s" for k, label in SPREAD if k in sp]
    return f"p50 / p90 of {n} turn{'s' if n != 1 else ''}: " + ", ".join(parts) + "." if parts else ""


def line(med: dict) -> str:
    """'Speed (median of 5 turns, from your last word): words 0.7 s, decided 1.2 s, ...' or ''."""
    if not med.get("turns"):
        return ""
    parts = [f"{label} {med[f'{k}_ms'] / 1000:.1f} s" for k, label in SHOWN if f"{k}_ms" in med]
    n = med["turns"]
    return f"Speed (median of {n} turn{'s' if n != 1 else ''}, from your last word): " + ", ".join(parts) + "."


# ------------------------------------------------------------------------------------------- acknowledgement
ACK_RATE = 24000
ACK_WORD = "Hmm."
BARGE_ACK_WORD = "Yes?"  # (0.9.4, voice.listen.barge_owner_stops) stopped for your words it couldn't make out
ACK_WAIT_S = 0.25  # an answer that comes this soon (a plain-English request done here) needs no acknowledgement


def tone(sr: int = ACK_RATE) -> bytes:
    """A short soft sound: a G4 gliding up to about C5 over its first 40%, a quiet octave below it, a gentle rise and a
    long fall; 0.24 s, peaking about -20 dB. No click at either end (it starts and ends at zero)."""
    n = int(sr * 0.24)
    out = bytearray()
    phase = 0.0
    for i in range(n):
        t = i / n
        f = 392.0 * (1 + 0.33 * min(1.0, t * 2.5))  # glides up over the first 40%, then holds
        phase += 2 * math.pi * f / sr
        rise = min(1.0, t / 0.12)
        env = math.sin(rise * math.pi / 2) ** 2 * (1 - t) ** 1.6
        x = 0.1 * env * (math.sin(phase) + 0.25 * math.sin(phase / 2))
        out += struct.pack("<h", int(max(-1.0, min(1.0, x)) * 32767))
    return bytes(out)


# ------------------------------------------------------------------------------------------- early (0.8.17)
FRAME_BYTES = 1024  # one listener frame (512 samples, 16-bit)


class Early:
    """voice.listen.early: the words are written out at your first short pause (audio.EARLY_MS), while the listener
    still waits to see if you go on. When the stretch then ends with no more speech, hear() takes those words instead of
    writing the whole stretch out again; and a finished question (or a finished sentence of three words or more) ends
    the stretch sooner than the usual 0.7 s of quiet. More speech after the pause: it's thrown away and the stretch is
    written out as before. Only what would be written out anyway is: with Voice ID's gate, a voice that isn't yours,
    with no conversation open, isn't written out here (hear() then does as it always did). Memory only."""

    QUESTION_END_MS = 350
    SENTENCE_END_MS = 550
    UNFINISHED_MS = 1400  # (0.9.2, voice.listen.wait_unfinished) the words stop on "and", "so", a comma: wait longer
    WAIT_S = 3.0  # hear() waits this long for words still being written out (still sooner than starting again)

    def __init__(self, v):
        self.v = v
        self.lock = threading.Lock()
        self.got: dict | None = None  # {"n", "text", "end_ms", "done"}: the latest pause's
        self.taken: dict | None = None  # the one hear() took last
        self.jobs: queue.Queue = queue.Queue(maxsize=1)
        self.thread: threading.Thread | None = None

    def reset(self) -> None:
        """A new stretch began: the last one's pause, if any, is of no use now."""
        with self.lock:
            if self.got is not None:
                self.got["stale"] = True
            self.got = None

    def pause(self, pcm: bytes, flags: bytes) -> None:
        """(the listener's thread; never blocks) The stretch up to its last speech, at a first short pause."""
        job = {"n": len(pcm), "text": None, "end_ms": None, "done": threading.Event(), "stale": False}
        job["words"] = threading.Event()  # (0.15.0) its words are in (done: judged too)
        job["own"], job["own_in"] = None, threading.Event()  # those written out here (words may be Google's: heard())
        with self.lock:
            if self.got is not None:
                self.got["stale"] = True  # spoke again since: that pause's words are of no use
            self.got = job
            if self.thread is None:
                self.thread = threading.Thread(target=self._loop, name="voice-early", daemon=True)
                self.thread.start()
        try:
            self.jobs.put_nowait((job, pcm, flags))
        except queue.Full:  # an older pause still waiting: this one replaces it
            try:
                _over(self.jobs.get_nowait()[0])
            except queue.Empty:
                pass
            try:
                self.jobs.put_nowait((job, pcm, flags))
            except queue.Full:
                _over(job)

    def heard(self, n: int, text: str) -> None:
        """(0.15.0, sooner.py; never blocks) Google's words for the stretch up to byte n, sooner than those written out
        here: they're used, and the others stay for a second opinion (own())."""
        with self.lock:
            j = self.got
        if j is None or j["n"] != n or j["words"].is_set() or not text:
            return
        j["text"], j["by"] = text, "live"
        self._finished(j, text)
        j["words"].set()

    def own(self, pcm: bytes | None) -> str | None:
        """(hear) The words written out here for the stretch just taken, when it took Google's; None otherwise."""
        j = self.taken
        if j is None or j.get("by") != "live":
            return None
        j["own_in"].wait(self.WAIT_S)
        if j["own"] is None and pcm is not None:  # not written out at the pause: Google's were in already
            j["own"] = self.v._write_out(pcm)
        return j["own"] or None

    def _finished(self, job: dict, text: str | None) -> None:
        t = (text or "").strip()
        if t.endswith("?"):
            job["end_ms"] = self.QUESTION_END_MS
        elif t.endswith((".", "!")) and len(t.split()) >= 3:
            job["end_ms"] = self.SENTENCE_END_MS
        elif t and self._wait_unfinished() and unfinished(t):
            job["end_ms"] = self.UNFINISHED_MS

    def end_ms(self, spoke: int) -> float | None:
        """(the listener's thread) A sooner end, when the words up to `spoke` bytes are in and sound finished; (0.9.2,
        wait_unfinished) a later one while they're still being written out, or when they stop unfinished."""
        with self.lock:
            j = self.got
        if j is None or j["n"] != spoke:
            return None
        if not j["words"].is_set():
            return self.UNFINISHED_MS if self._wait_unfinished() else None
        return j["end_ms"]

    def _wait_unfinished(self) -> bool:
        try:
            return bool(self.v.setting("listen.wait_unfinished"))
        except Exception:
            return False

    def peek(self, pcm: bytes, flags: bytes) -> dict | None:
        """(0.9.2, fast_live) The pause's job when the stretch is what was paused on plus quiet (waited for, as take()
        does), without taking it; None otherwise. (0.15.0, a fix) Only its words are waited for, not the local model's
        judgement of them: a slow one held a turn up for WAIT_S twice."""
        with self.lock:
            j = self.got
        if j is None or len(pcm) < j["n"] or any(flags[j["n"] // FRAME_BYTES :]):
            return None
        j["words"].wait(self.WAIT_S)
        return j if j["words"].is_set() else None

    def take(self, pcm: bytes, flags: bytes) -> str | None:
        """(hear) The words written out early, when the stretch is what was paused on plus quiet; else None."""
        with self.lock:
            j, self.got = self.got, None
        self.taken = None
        if j is None or len(pcm) < j["n"]:
            return None
        if any(flags[j["n"] // FRAME_BYTES :]):  # spoke again after the pause
            return None
        j["words"].wait(self.WAIT_S)
        self.taken = j
        return j["text"] or None

    def _loop(self) -> None:
        while True:
            job, pcm, flags = self.jobs.get()
            try:
                if not job["stale"]:
                    look = getattr(self.v, "_fast_look", None)
                    if look is not None:  # (0.15.0) before the words, which take a while
                        look(job)
                    self.v._early_who, self.v._early_job = None, job
                    text = self.v._early_text(pcm, flags)
                    job["own"] = text
                    job["who"], self.v._early_who = getattr(self.v, "_early_who", None), None
                    if not job["words"].is_set():
                        job["text"] = text
                        self._finished(job, text)
                    job["own_in"].set()
                    job["words"].set()
                    fast_pause = getattr(self.v, "_fast_pause", None)
                    if fast_pause is not None and job.get("by") != "live":  # (0.9.2, voice.listen.fast_live)
                        fast_pause(job, pcm, text)
            except Exception as e:
                self.v.app.events.emit("voice_failed", part="early", error=f"{type(e).__name__}"[:100])
            finally:
                _over(job)
                del pcm


def _over(job: dict) -> None:
    job["own_in"].set()
    job["words"].set()
    job["done"].set()


UNFINISHED = re.compile(
    r"(?:,|\b(?:and|so|but|or|because|then|like|um+|uh+|the|a|an|to|of|with|if|when|that|which|for|my|is))\s*$", re.I
)


def unfinished(text: str) -> bool:
    """(0.9.2, voice.listen.wait_unfinished) Words that stop mid-thought: a trailing comma, or a joining word last."""
    return bool(UNFINISHED.search((text or "").strip()))


# ---------------------------------------------------------------------------------------------- streaming
BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n+")
CLAUSE = re.compile(r"(?<=[,;:])\s+")  # (0.8.17) before anything is said, a clause this far in may go first
CLAUSE_MIN = 20  # characters
REST = "The rest is on screen."


class Stream:
    """Speaks an answer while the AI writes it. feed(key, text so far) from the request's thread: every finished
    sentence is queued at once; finish(answer) from Voice when the answer is in: what wasn't spoken yet is queued and
    it waits until all of it has played. The speaking runs on a thread of its own holding the Speaker's lock (nothing
    else is said in between), a piece made while the one before plays, the first piece alone or joined up to 120
    characters, later ones up to 200 (voice.speak.join_sentences). While it waits for more words it isn't "speaking"
    (the microphone is held for the request as before, not opened for cutting in)."""

    def __init__(self, speaker: Speaker, turn: dict | None = None, wait_s: float = 600):
        self.sp, self.turn, self.wait_s = speaker, turn, wait_s
        v = speaker.v
        self.numbers = bool(v.setting("speak.numbers_as_words"))
        self.join = bool(v.setting("speak.join_sentences"))
        self.limit = int(v.setting("speak.max_chars") or 800)
        self.cond = threading.Condition()
        self.pieces: list[str] = []
        self.key = None
        self.text = ""
        self.used = 0  # characters of the current message already queued
        self.raw: list[str] = []  # what was queued, as written (to find what's left of the answer)
        self.chars = 0
        self.over = False
        self.closed = False
        self.cut = False  # stopped (/voice stop, mute, cutting in): nothing more is said
        self.thread: threading.Thread | None = None
        self.spoke = 0  # pieces played

    # ------------------------------------------------------------------------------------- the words in
    def feed(self, key, text: str) -> None:
        with self.cond:
            if self.cut or self.closed or self.over:
                return
            if key != self.key:  # a new message (the words before a tool call were one; the answer is the last)
                self.key, self.text, self.used = key, "", 0
            if not text.startswith(self.text[: self.used]):  # rewritten: wait for the answer
                return
            self.text = text
            done, rest = text[: self.used], text[self.used :]
            ends = [m.end() for m in BOUNDARY.finditer(rest)]
            if not self.raw and not ends:  # nothing said yet: the first clause goes as soon as it's written (0.8.17)
                ends = [m.end() for m in CLAUSE.finditer(rest) if m.start() >= CLAUSE_MIN][:1]
            for end in reversed(ends):
                if (done + rest[:end]).count("```") % 2 == 0:  # never inside a code block: up to before it
                    self.used += end
                    self._queue(rest[:end])
                    return

    def _queue(self, raw: str) -> None:
        """Under the lock: a finished stretch of text, as the pieces it's spoken in."""
        if not raw.strip():
            return
        stamp(self.turn, "first_text")
        self.raw.append(raw)
        for p in shape_mod.sentences(raw, numbers=self.numbers):
            if self.chars + len(p) > self.limit and self.chars:
                self.pieces.append(REST)
                self.over = True
                break
            self.pieces.append(p)
            self.chars += len(p)
        self.cond.notify_all()
        if self.pieces and self.thread is None:
            self.thread = threading.Thread(target=self._run, name="voice-stream", daemon=True)
            self.thread.start()

    def left(self, answer: str) -> str:
        """What of the whole answer hasn't been queued: the rest after the streamed part when the answer is the message
        streamed last; else its sentences that weren't said (another AI answered, or the text changed)."""
        final = (answer or "").strip()
        said = (self.text[: self.used] if self.key is not None else "").strip()
        if not said:
            return final if not self.raw or not final else self._unsaid(final)
        if final.startswith(said):
            return final[len(said) :]
        return self._unsaid(final)

    def _unsaid(self, final: str) -> str:
        done = {s.strip() for r in self.raw for s in BOUNDARY.split(r) if s.strip()}
        return " ".join(s for s in BOUNDARY.split(final) if s.strip() and s.strip() not in done)

    def finish(self, answer: str) -> None:
        """The whole answer: what's left of it is queued, then this waits until it's all been played (or stopped)."""
        with self.cond:
            if not self.cut and not self.over:
                rest = self.left(answer)
                if rest.strip():
                    self._queue(rest)
            self.closed = True
            self.cond.notify_all()
            t = self.thread
        if t is not None:
            t.join(self.wait_s)

    def cancel(self) -> None:
        with self.cond:
            self.cut = self.closed = True
            self.pieces.clear()
            self.cond.notify_all()

    # -------------------------------------------------------------------------------------- the sound out
    def _next(self, first: bool, block: bool) -> str | None:
        with self.cond:
            end = time.monotonic() + self.wait_s
            while block and not self.pieces and not self.closed and not self.sp._cancel.is_set():
                if time.monotonic() > end:
                    break
                if self.spoke:  # waiting for more words: not speaking now (the microphone stays held for the request)
                    self.sp.drain()  # (0.16.1) what was handed over plays out first
                    self.sp.busy = False
                    self.sp.until = time.monotonic() + 0.4
                self.cond.wait(0.1)
            if not self.pieces or self.sp._cancel.is_set():
                return None
            self.sp.busy = True
            piece = self.pieces.pop(0)
            most = 120 if first else 200
            while self.join and self.pieces and len(piece) + 1 + len(self.pieces[0]) <= most:
                prev = piece if piece[-1] in ".!?;:," else piece + "."
                piece = f"{prev} {self.pieces.pop(0)}"
            return piece

    def _run(self) -> None:
        from kurooto.modules.voice import pause_after

        sp = self.sp
        tts, _why = sp.v.tts()
        if tts is None:
            with self.cond:
                self.cut = True
            return
        with sp.lock:
            sp.busy = True
            sp._cancel.clear()
            sp._held.clear()
            sp._turn = self.turn
            pool = ThreadPoolExecutor(1, thread_name_prefix="voice-tts")
            try:
                piece = self._next(first=True, block=True)
                make = getattr(tts, "start", tts.synth)  # (0.16.9, live_voice) a line as it's made
                before = ""
                fut = pool.submit(make, piece) if piece else None
                while fut is not None:
                    pcm, sr = fut.result()
                    stamp(self.turn, "audio")
                    nxt = self._next(first=False, block=False)
                    rest = pause_after(tts, piece, sr)
                    fut = pool.submit(make, nxt) if nxt else None
                    if rest and (nxt or not self.closed):  # more may come: the breath after it, as between pieces
                        pcm = pcm + rest
                    if sp._cancel.is_set():
                        break
                    try:
                        sp.v.barge.speaking([piece])
                    except Exception:
                        pass
                    if not sp.say_made(pcm, sr, piece, before):  # cut in on: said again from its start, unless stopped
                        break
                    before = f"{before} {piece}".strip()
                    self.spoke += 1
                    if fut is None:
                        piece = self._next(first=False, block=True)
                        fut = pool.submit(make, piece) if piece else None
                    else:
                        piece = nxt
            except Exception as e:
                sp.v.app.events.emit("voice_failed", part="speaking", error=f"{type(e).__name__}: {e}"[:300])
            finally:
                if sp._cancel.is_set():
                    with self.cond:
                        self.cut = True
                        self.pieces.clear()
                getattr(tts, "stop", lambda: None)()
                pool.shutdown(wait=False, cancel_futures=True)
                sp.drain()
                sp.v.captions.end()
                sp._turn = None
                sp.busy = False
                sp.until = time.monotonic() + 0.4


# ------------------------------------------------------------------------------------- a faster brain for chat
# words that mean the turn needs something of yours (notes, files, the calendar, what's due), the time now, the web,
# or an action: those go to your main AI with its tools, whatever voice.listen.fast_brain says
NEEDS = re.compile(
    r"\b(my|mine|our|i|i'm|im|i've|i'll|i'd|we|we're|us|remind\w*|remember\w*|forget|schedul\w*|notes?|files?|"
    r"folders?|documents?|pdfs?|deadlines?|due|calendar|class(es)?|lectures?|labs?|exams?|quiz\w*|assignments?|"
    r"homework|tasks?|to-?dos?|projects?|papers?|e-?mails?|mail|messages?|texts?|call\w*|alarms?|timers?|today|"
    r"tonight|tomorrow|yesterday|week\w*|month|now|latest|current\w*|news|weather|prices?|search\w*|look\s+up|find|"
    r"open|read|write|save|add|create|delete|update|change|set|send|move|plan|book|status|kurooto)\b",
    re.I,
)
CHAT_MAX = 240  # longer than this isn't small talk


def chat_only(app, text: str) -> bool:
    """Plain chat that needs nothing of yours and no tools: not a command, not something Kurooto's own requests would
    take (core/guest.py's check), and none of NEEDS' words. Careful by design: when unsure, the main AI answers."""
    t = (text or "").strip()
    if not t or len(t) > CHAT_MAX or t.startswith("/") or NEEDS.search(t):
        return False
    try:
        from kurooto.core import guest

        return guest.kind(app, t) == ""
    except Exception:
        return False


class FastPick:
    """voice.listen.fast_brain "fastest": which configured AI answers plain chat first, by how long its first words
    took in recent voice turns (memory only). One not tried yet is tried in the order below before the times decide:
    the main AI when it's an API, a Gemini key, the model on this computer, then the main AI held to text (an agent
    program with no tools and no MCP servers starts faster)."""

    def __init__(self):
        self.times: dict[str, collections.deque] = {}

    def note(self, key: str, seconds: float) -> None:
        self.times.setdefault(key, collections.deque(maxlen=5)).append(float(seconds))

    def median(self, key: str) -> float | None:
        xs = sorted(self.times.get(key) or [])
        return xs[len(xs) // 2] if xs else None

    @staticmethod
    def candidates(app) -> list[tuple[str, dict]]:
        """(key, turn options) for each AI that could answer plain chat here."""
        from kurooto import providers

        out: list[tuple[str, dict]] = []
        main_id = str(app.settings.get("brain.main") or "")
        try:
            main = providers.build(app, main_id) if main_id else None
        except Exception:
            main = None
        if main is not None and getattr(main, "kind", "") == "api" and main.available()[0]:
            out.append((main_id, {"brain": main_id, "text_only": True, "effort": "low"}))
        if main_id != "gemini":
            try:
                g = providers.fallback.ready(app, "gemini")
            except Exception:
                g = None
            if g is not None:
                out.append(("gemini", {"brain": "gemini", "text_only": True, "effort": "low"}))
        try:
            local = providers.local(app)
        except Exception:
            local = None
        if local is not None and local.id not in {k for k, _ in out}:
            out.append((local.id, {"brain": local.id, "text_only": True, "effort": "low"}))
        if main is not None and getattr(main, "kind", "") == "cli":
            out.append(("main", {"text_only": True, "effort": "low"}))
        return out

    def pick(self, app) -> tuple[str, dict] | None:
        cands = self.candidates(app)
        if not cands:
            return None
        for key, opts in cands:
            if self.median(key) is None:
                return key, opts
        return min(cands, key=lambda c: self.median(c[0]) or 0.0)
