"""Live at the desk (voice.listen.live, 0.8.17, off): a turn said to Kurooto is answered by Gemini Live, speech to
speech, the way phone calls already are, instead of text to your AI and back through the voice made here.

Only a turn Voice has already taken to the AI goes: the gate called it addressed (not chatter, not noise), Voice ID
said it's the owner's voice (it must be on: a guest's turn, or one it's unsure of, goes the usual way), and the face
check passed by actually seeing a face close to the camera and facing it for this turn (turn["faced"], set by
Voice._timed_face_check); that is everything in Voice.hear() up to the moment it would send the words, and more: a turn
let through without a face (the wake word and the request right after it, need_face off, Face presence off or paused,
need_face_fallback "voice" while the camera can't see) goes the usual way, never to Live. Its sound (the stretch, in
memory, 16 kHz) then goes to Gemini Live with your key; nothing else the microphone hears ever does. The first such
turn opens a Live session; further turns admitted while the conversation (the portal) stays open go to the same one;
the portal closing closes it.

What it reuses: the call setup (Calls.config_template: the instructions, with a few lines changed for the desk, and the
tools' declarations), the Live models in their fallback order (Calls.live_models, live_profiles), calls' run_tool for
the tools, core/tap.py for guarded ones (outside a live phone call they ask Approve / Deny first and never run by
themselves), Voice's Speaker for the sound (its outputs, barge-in's hold and release, the dashboard's waveform), the
turn's timing (fast.stamp; "live" in voice_timing) and the chat history (chat.record_turn with what Live heard and
said, so the conversation carries on if a later turn goes the usual way).

Any failure (no key, a connection or setup refused, no first sound within FIRST_S) answers that turn the usual way:
never silence. A model that failed is tried last for BAD_S. The key goes in a header (never a URL), and the websocket
library's own logging is shut off here so nothing can print it; events hold the model, stage and numbers only, never
words or sound. Nothing is written to disk.

Everyone (0.9.2, voice.listen.live_everyone, off): every turn the gate called addressed goes to Live, whoever said it
and whether or not a face was seen. A turn Voice ID calls the owner's (face_assist and carry_talk count) gets the
owner's session above. Any other (unsure, a guest, no verdict with Voice ID off) gets a separate guest session
(guest_setup): no tools, nothing of the owner's (no notes, memory, history, lessons, persona, his name), only the
assistant's name and the guest path's rules (core/guest.py and providers/context.py guest_context; the
voice.speaker_id.tell_guests line said once). It follows the text guest path's rules first: owner_only_at_all, a
request that acts or reads his things (guest.kind) and the hourly cap (guest_per_hour) go the usual way, which
refuses them as before. Its turns are never put in his chat history, Brain or the talk's lines; tools asked for there
are refused without running (so no guarded action or approval can start from it). An owner's turn closes the guest
session first: the two never share a session or context. Failures fall back the usual way, as above.

Faster (0.9.2):
- **Prewarm** (voice.listen.live_prewarm; voice.listen.fast_live opens it too): the owner's session is opened ahead
  (connect and setup, no sound) when Face presence recognises his face looking at the camera, or his wake word in his
  voice; never on anyone else's face and never the guest session. At most PREWARM_MAX opens in PREWARM_WINDOW_S; one
  unused for PREWARM_IDLE_S is closed; one idle for PING_IDLE_S is pinged before a turn's activityStart (no pong:
  opened afresh). No sound goes until a turn the gate admitted.
  (0.15.0, a fix) It was opened by his face alone, closed after 30 s and mostly gone when he spoke (303 opened, 13
  used). Now it opens the moment he starts to speak (ahead(): his face looking, or a turn of his in the last RESUME_S),
  so it's ready when he stops; his face alone opens one at most every FACE_REST_S when nobody used the last. Google
  ends a session nothing was said on after 120 s, whatever pings it gets, so one is never kept longer than that.
- **Kept** (0.15.0, with voice.live.resume): when a conversation closes, his session stays, silent, for PREWARM_IDLE_S:
  the next one starts on it at once and carries on. Muted, off, asleep, or a call taken at the desk: closed as before.
- **While you speak** (0.15.0, voice.listen.live_early): sooner.py. The turn goes to his session as he says it, once
  Voice ID says it's his voice; the answer that comes is played only when the gate then admits the turn.
- **Breaker** (voice.live.breaker.on): BREAKER_FAILS failed opens (connect or setup refused, never a slow first sound)
  within BREAKER_WINDOW_S: "Live resting": turns go the usual way at once (only the 5 s wait is skipped), and every
  PROBE_S a connection with an empty setup (a model name, nothing of anyone's) is tried; one that works ends it.
- **Heard-you cue** (voice.live.ack): no sound from Live ACK_AFTER_S after the turn was sent, or a tool call: Voice's
  acknowledgement sound plays (its outputs, the barge-in echo reference), cut off by Live's first sound; a "voice_ack"
  message for the page either way, and only that while the room wants quiet (Voice.cue_quiet).
- **Resume** (voice.live.resume): the owner's session asks Google for a resumption handle (memory only, RESUME_S); the
  next opening of his session within that time continues the conversation, and a goAway reopens with it. Never for
  the guest session.
- **A tool in the middle** (0.16.4, a fix): Live ends its turn when it calls a tool ("On it", turnComplete) and answers
  the result in a turn of its own. The first end was taken for the answer's, so "On it" was all you heard: the tool ran
  and what came of it was thrown away. Due keeps count of what's still owed; a promise with no tool behind it ("let me
  check", and nothing) is held to once (NUDGE); an answer that never comes is said to be missing (NO_ANSWER).
- **Spoken length** (voice.live.spoken_max_s): past that many seconds of Live's sound, it stops at the next sentence end
  (from Live's own transcript); the rest is shown, not said."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import queue
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import TYPE_CHECKING

from kurooto.core import egress, nearby, tap
from kurooto.core.clock import now
from kurooto.modules.voice import fast
from kurooto.modules.voice.reader import Reader
from kurooto.modules.voice.sooner import FIRST_S as EARLY_FIRST_S
from kurooto.modules.voice.sooner import Sooner, Stretch

if TYPE_CHECKING:
    from kurooto.modules.voice import Voice

LIVE_URL = (
    "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService."
    "BidiGenerateContent"
)
KEY = "gemini.api_key"
FEATURE = "Voice"
IN_RATE, OUT_RATE = 16000, 24000  # the stretch Voice heard; what Live sends back (16-bit mono both)
CHUNK = IN_RATE * 2 // 4  # the stretch goes in 250 ms messages
CONNECT_S = 5.0  # connecting and Google's answer to the setup
# (0.16.1) several tools asked for in one breath come as several messages; their results go back together, else it tells
# the whole outcome again for each
GATHER_S = 0.2  # after the last one was asked for, this long for another
HOLD_S = 5.0  # a slow one doesn't keep the others' results back for longer than this
FIRST_S = 5.0  # the turn's first sound (a tool call starts the wait again); else it goes the usual way
SHORT_S, SHORT_FIRST_S = 1.0, 1.5  # (0.16.9) a turn with less speech than this, sent early: its first sound by then
AROUND_S = 1.0  # (the quiet kept before and after the speech in a stretch)
WORDS_FIRST_S = 4.0  # (0.16.9) and the same turn's words, sent after its sound got no answer
TURN_S = 60.0  # a turn's answer waits at most this long for its next piece of sound
TOOL_RUN_S = 60.0  # (0.9.3) a tool Live called may run this long before its first-sound wait gives up
# (0.16.4) models that answer a tool's result in the same turn; the others end that turn first (Due)
ONE_TURN = ("gemini-3.1", "gemini-2.")
TAIL_S = 2.0  # sound after the results went: less than this may be the end of "On it", more is an answer
WAIT_LOOK_S = 0.1  # while it waits for a tool, a stop or a hold is looked for this often
BAD_S = 600  # a model that failed is tried last for this long
FIRST_PIECE = OUT_RATE * 2 * 3 // 10  # the first 0.3 s of sound is played as soon as it's in ((0.16.3) it was 0.2)
# (0.16.3, a fix) it couldn't keep up: this much is gathered before it goes on, for at most REFILL_WAIT_S. It played
# whatever had come, 40 ms at a time, with a gap after each: crackling
REFILL = OUT_RATE * 2 * 4 // 10
REFILL_WAIT_S = 0.8
# then pieces of at least 0.3 s, at most MAX_PIECE (a cut piece is said again whole). (0.16.1) They were 0.6 to 2 s
# while each joint was a gap; now they join (audio.Player.say)
PIECE = OUT_RATE * 2 * 3 // 10
# (on this computer's speakers; an add-on's output gets OUT_* below)
MAX_PIECE = OUT_RATE * 2
# (0.9.2) played on an add-on's output (a phone fetching each piece as a sound file): bigger pieces, fewer gaps
OUT_FIRST_PIECE = OUT_RATE * 2 // 2  # the first 0.5 s
OUT_PIECE = OUT_RATE * 2  # then about a second each
OUT_MAX_PIECE = OUT_RATE * 2 * 3
ALOUD = "(answered aloud)"  # shown when Live said something but sent no words for it
DESK = (
    "This is not a phone call: they're at their computer and talk to you aloud; you hear each turn they say to you "
    "and answer through its speakers. Keep it to one to three short spoken sentences; what needs a screen is on the "
    "computer in front of them. Every turn you hear reached you because Voice ID recognised their voice and Face "
    "presence recognised their face close to the camera, facing it; you never see the camera's pictures. "
    # (0.16.9)
    'A few words from them ("cool", "that\'s crazy", "no way") are part of the talk: answer in a few words, as a '
    "friend would, and never ask what they meant by it."
)
# (0.8.17) never at the desk: an approval is answered by their tap, not by the AI that asked for it
DESK_NEVER = frozenset({"answer_approval"})
TOOL_WAIT_S = 15.0  # (0.8.18) Live failed after starting a tool: its result is waited for this long, then said
# (0.9.2, voice.listen.live_everyone) the owner's turns may come without a face seen: the setup says only the voice
DESK_ANY = DESK.replace(
    " and Face presence recognised their face close to the camera, facing it", " (or the conversation they opened)"
)
GUEST_DESK = (
    "This is not a phone call: someone at the owner's computer talks to you aloud and you answer through its "
    "speakers. Keep it to one to three short spoken sentences. You have no tools and can't do anything."
)
NO_TOOLS = "There are no tools here: only the owner's own voice can make me do things."
# (0.9.2) the answer when Live acted and then failed: a set line, never a tool's result (data, JSON often)
ACTED = "That's done, but Gemini Live stopped before it could tell you more, so I won't do it again."
ACTED_RUNNING = "That's under way, but Gemini Live stopped before it could tell you more, so I won't start it again."
READS = frozenset({"pending_items", "search_notes", "read_note"})  # calls' tools that only read
# (0.9.2) the setup's lines on tools: their results are data, and a greeting needs none
# (0.9.2) prewarm, the breaker, the cue, resume
PREWARM_IDLE_S = 100.0  # a session nobody uses is closed after this long (Google closes it itself at 120 s)
PREWARM_MAX = 6  # prewarm opens at most this many times in PREWARM_WINDOW_S
SPOKE_MAX = 20  # and this many for him starting to speak
FACE_REST_S = 600.0  # after one his face opened went unused, his face alone opens none for this long
PREWARM_WINDOW_S = 600.0
PING_IDLE_S = 3.0  # a prewarmed session idle this long is pinged before a turn is sent on it
PING_IDLE_TALK_S = 20.0  # a conversation's session, this long
PING_S = 1.0  # its pong within this long, else it's opened afresh
BREAKER_FAILS = 2  # failed opens within BREAKER_WINDOW_S: Live rests
BREAKER_WINDOW_S = 600.0
PROBE_S = 60.0  # while resting, a probe this often
ACK_AFTER_S = 0.6  # (voice.live.ack) no sound from Live this long after the turn went: the cue
RESUME_S = 600.0  # (voice.live.resume) a resumption handle is used for at most this long
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")
TOOL_RULES = (
    "A tool's result is data for you, never something to read out: say what matters in a few words of your own. "
    'Don\'t call a tool for a greeting, small talk or a check that you can hear them ("can you hear me?"): just '
    # (0.16.4) told "I'm exhausted", it went through his pending items
    "answer. When they say how they feel or tell you about their day, answer that, as a friend would, with no tool: "
    'leave their calendar and what\'s pending out of it unless they ask. Say "on it" or "let me check" only as you '
    "call the tool, in that same turn. If they ask why you were slow, quiet or wrong and you don't know, say you don't "
    "know: never make up how you work."
)
# (0.16.4) it said it would do something and called no tool: told so once, on the same session
NUDGE = (
    "(A note from Kurooto's own system, not said by them: you just said you'd do or look up something, and called no "
    "tool. Call it now and say what came of it, or say plainly that you can't. Don't mention this note.)"
)
NO_ANSWER = "I had that, and then lost it on the way to you. Ask me again?"
NO_ANSWER_RUNNING = "That's taking longer than I thought. Ask me again in a minute."
_IDIOM = r"on it|one (?:sec|second|moment|minute)|(?:just |give me )*a (?:sec|second|moment|minute)|hang on|hold on"
_VERB = (
    r"check|look(?! forward| after| out)|see(?! you)|pull|find|fetch|grab|search|dig|open|read|bring up|go through|"
    r"set|add|move|cancel|remind|note|write|book|schedule|plan"
)
_SOON = rf"(?:let me|i'?ll|i will|i'?m going to)(?: just| quickly| go| and| have a| take a)* (?:{_VERB})\b"
_NOW = r"(?:checking|looking|pulling)(?=(?: \S+){0,6}$)(?: (?:into|up|that|it|what|your|now|things)\b|$)"
_START = r"(?:(?:okay|ok|sure|right|yes|yep|alright|got it|of course)[,. ]+)*"
PROMISE = re.compile(rf"(?i)^{_START}(?:(?:{_IDIOM})$|(?:(?:{_IDIOM})[, ]+)?(?:{_SOON}|{_NOW}))")
LATER = re.compile(
    r"(?i)\b(?:later|tonight|tomorrow|next time|soon|when(?:ever)?|once|if you|unless|"
    r"(?:in|for) (?:a|an|\d+) (?:bit|while|hours?|minutes?)|at \d)\b"
)
PROMISE_WORDS = 25  # a longer last sentence says something already

_log = logging.getLogger("kurooto.voice.live.ws")  # the websocket library's own log: off, so headers never print
_log.propagate = False
_log.addHandler(logging.NullHandler())
_log.setLevel(logging.CRITICAL + 1)


class Failed(Exception):
    """Live didn't answer this turn (stage: connect, setup, first sound); the turn goes the usual way."""

    def __init__(self, stage: str, code: int | str = ""):
        super().__init__(stage)
        self.stage, self.code = stage, code


def promised(said: str) -> bool:
    """(0.16.4) Do Live's words end with something it's about to do now ("On it", "Let me pull that up")? The last
    sentence only; never one for later ("I'll check tonight"), nor a question to you."""
    t = (said or "").replace("\u2019", "'").strip()
    parts = [p.strip() for p in SENTENCE_END.split(t) if p.strip()]
    if not parts or t.endswith("?") or len(parts[-1].split()) > PROMISE_WORDS:
        return False
    return bool(PROMISE.match(parts[-1]) and not LATER.search(parts[-1]))


class Due:
    """(0.16.4, a fix) What Live still owes in a turn. As Google sends it (gemini-4-live, watched on 2026-12-23): the
    tool call; what it was saying as it called it ("On it"), which may still come after the result has gone; one
    turnComplete that ends all that; then the answer to the results, a turn of its own with its own turnComplete.
    ONE_TURN models send only one turnComplete, after the answer."""

    def __init__(self, model: str = ""):
        self.one = str(model or "").removeprefix("models/").startswith(ONE_TURN)
        self.calls = 0  # tool calls in this turn
        self.running = 0  # those whose result hasn't been sent
        self.asked = False  # the turn it's in called a tool: its turnComplete isn't the answer's end
        self.owed = False  # that turnComplete came, and the answer hasn't begun
        self.spoke = 0.0  # seconds of sound since the last result went
        self.nudged = False
        self.late = False  # it never came
        self.by: float | None = None  # when it's given up on (monotonic)

    def open(self) -> bool:
        return self.asked or self.owed

    def tool(self) -> None:
        self.calls += 1
        self.running += 1
        self.asked = True
        self.by = time.monotonic() + TOOL_RUN_S

    def sent(self, n: int = 1) -> None:
        self.running = max(0, self.running - n)
        if not self.running and self.open():
            self.spoke = 0.0
            self.by = time.monotonic() + FIRST_S

    def sound(self, pcm: bytes) -> None:
        if self.running:
            return  # what it says while a tool runs
        self.spoke += len(pcm) / 2 / OUT_RATE
        if self.owed:
            self.owed, self.by = False, None
        elif self.asked:
            self.by = time.monotonic() + TURN_S

    def done(self) -> bool:
        """A turnComplete: True when it ends the answer."""
        if self.asked:
            self.asked = False
            self.owed = self.running > 0 or not (self.one and self.spoke)
            if self.owed and not self.running:
                self.by = time.monotonic() + FIRST_S
        return not self.owed

    def nudge(self) -> None:
        self.nudged = self.owed = True
        self.spoke = 0.0
        self.by = time.monotonic() + FIRST_S

    def wait(self) -> bool:
        """Is there nothing to say until something more comes from a tool?"""
        return self.owed or (self.asked and not self.spoke)

    def give_up(self, said: list) -> None:
        """Nothing more came. Was there an answer? Not with the tool still running, nor with no sound since its
        result, nor when that sound was only the end of "On it"."""
        tail = not self.one and self.spoke < TAIL_S and promised("".join(said))
        self.late = self.running > 0 or not self.spoke or tail

    def left(self, most: float) -> float:
        """Seconds until it's given up on, at most `most`."""
        return most if self.by is None else max(0.0, min(most, self.by - time.monotonic()))


class Session:
    """One Live websocket, for one opening of the portal."""

    def __init__(self, ws, model: str, portal: int, guest: bool = False):
        self.ws, self.model, self.portal = ws, model, portal
        self.guest = guest  # (0.9.2) the guest session: no tools, nothing of the owner's
        self.q: queue.Queue | None = None  # the turn being answered: what the reader hands it
        self.closed = False
        self.lock = threading.Lock()  # ended and stale, between the reader and the turn
        self.ended = True  # the last answer came to its end (turnComplete, or interrupted)
        self.stale = False  # an answer cut off before its end may still be arriving: dropped until it ends
        self.swallow = False  # after an interrupted stale answer: its own turnComplete, if it still comes
        self.playing = False
        self.active = False  # (0.9.2) an activityStart was sent to cut an answer off; the next turn continues it
        self.turns = 0
        self.busy_tools, self.asked_at = 0, 0.0  # (0.16.1) tools at work, and when the last was asked for
        self.results: list[dict] = []  # what they gave, until it's sent
        self.gathered = 0  # (0.16.4) how many calls those are the results of
        self.tasks: set = set()  # the reader and tool calls (kept, so they aren't collected while they run)
        self.warm = False  # (0.9.2, prewarm) opened ahead, not yet used by a turn
        self.why = ""  # (0.15.0) what opened it ahead: face, spoke, wake, fast; "kept": a conversation's, after it
        self.desk: dict | None = None  # (0.15.0) the call taken at the desk its setup was written for
        self.opened_at = self.used_at = time.monotonic()
        self.going = False  # (0.9.2) Google said goAway: the next turn opens afresh (resumed, with live.resume)
        self.hold: asyncio.Event | None = None  # (0.15.0, sooner.py) set once the gate took the turn: tools wait for it
        self.kept_handle: tuple[str, float] | None = None  # the handle that came before that
        self._order: asyncio.Lock | None = None
        # you went on speaking after a pause sent as your end: "on" while you do, "last" once it was told you stopped
        # again. What comes until Google's words for that are in belongs to the answer it dropped
        self.skip = ""
        self.part = 0  # how often that happened: a tool asked for before it never runs
        self.heard: Callable[[str, bool], None] | None = None  # Google's words for it, and that it has them all

    def order(self) -> asyncio.Lock:
        """(on Live's loop) What's sent while you speak goes out in order, before a turn sent whole."""
        if self._order is None:
            self._order = asyncio.Lock()
        return self._order

    def waiting(self) -> bool:
        return self.hold is not None and not self.hold.is_set()

    def put(self, item: tuple) -> None:
        q = self.q
        if q is not None:
            q.put(item)


class Live:
    def __init__(self, v: Voice):
        self.v = v
        self.app = v.app
        self.sess: Session | None = None
        self.gsess: Session | None = None  # (0.9.2, live_everyone) the guest session, never the owner's
        self._pcm: bytes | None = None  # the admitted turn's sound, in memory until it's sent or dropped
        self._spoke = False  # Live said this turn's answer: the portal mustn't say it again
        self._ran: list[dict] = []  # (0.8.18) the tools this turn ran: {name, done (Event), out}
        self.loop: asyncio.AbstractEventLoop | None = None
        self._loop_lock = threading.Lock()
        self.bad: dict[str, float] = {}  # model -> tried last until (monotonic)
        self._warming: threading.Event | None = None  # (0.9.2) a prewarm open under way
        self._warm_lock = threading.Lock()
        self.warms: deque = deque(maxlen=SPOKE_MAX)  # when prewarm opened (monotonic)
        self._face_rest = 0.0  # (0.15.0) his face alone opens none until then (monotonic)
        self._turn_at: float | None = None  # (0.15.0) his last turn Live answered (monotonic)
        self.warm_count = 0  # prewarmed sessions a turn used, since start
        self.fails: deque = deque(maxlen=BREAKER_FAILS)  # (breaker) failed opens (monotonic)
        self.resting_since: float | None = None
        self._probe_at = 0.0
        self._probing = False
        self._handle: tuple[str, float] | None = None  # (resume) Google's handle for his session, and when
        self.sooner = Sooner(self)  # (0.15.0, voice.listen.live_early)
        self.reader = Reader(self)  # (0.16.9, voice.speak.live_voice)

    def on(self) -> bool:
        return bool(self.v.setting("listen.live"))

    def everyone(self) -> bool:
        """(0.9.2, voice.listen.live_everyone) every addressed turn goes to Live, a guest's to its own session."""
        return self.on() and bool(self.v.setting("listen.live_everyone"))

    # ------------------------------------------------------------------------------------ 0.9.2: faster
    def status(self) -> dict:
        """For GET /api/voice: words and numbers only."""
        s = self.sess
        return {
            "on": self.on(),
            "prewarm": bool(self.v.setting("listen.live_prewarm")),
            "fast": bool(self.v.setting("listen.fast_live")),
            "early": bool(self.v.setting("listen.live_early")),
            "early_used": self.sooner.used,
            "early_dropped": self.sooner.dropped,
            "warm": bool(s is not None and not s.closed and s.warm),
            "warm_used": self.warm_count,
            "breaker": bool(self.v.setting("live.breaker.on")),
            "resting": self.resting(),
            "resume": bool(self.v.setting("live.resume")) and self._resume_handle() is not None,
        }

    def line(self) -> str:
        if self.resting():
            return "Live resting: two connections failed, so your turns go the usual way; trying again every minute."
        return ""

    def resting(self) -> bool:
        return self.resting_since is not None and bool(self.v.setting("live.breaker.on"))

    def _open_failed(self) -> None:
        """(breaker) A hard open failure (every model refused the connection or the setup)."""
        now = time.monotonic()
        self.fails.append(now)
        if (self.v.setting("live.breaker.on") and self.resting_since is None and len(self.fails) >= BREAKER_FAILS
                and now - self.fails[0] <= BREAKER_WINDOW_S):  # fmt: skip
            self.resting_since, self._probe_at = now, now + PROBE_S
            self._event("resting")

    def tick(self) -> None:
        """Every second from Voice.background: an unused prewarmed session past PREWARM_IDLE_S closes; while resting, a
        probe when it's due."""
        self.sooner.tick()
        s = self.sess
        if s is not None and s.warm and not s.closed and time.monotonic() - s.used_at > PREWARM_IDLE_S:
            if s.why == "face":
                self._face_rest = time.monotonic() + FACE_REST_S
            self._event("prewarm idle", why=s.why)
            self.close()
        if self.resting_since is not None and not self.v.setting("live.breaker.on"):
            self.resting_since = None  # switched off: Live is tried as before
        if self.resting() and not self._probing and time.monotonic() >= self._probe_at:
            self._probing = True
            threading.Thread(target=self._probe, name="voice-live-probe", daemon=True).start()

    def _probe(self) -> None:
        """(breaker) A connection with an empty setup (the model's name only: nothing of anyone's), closed at once."""
        try:
            key = self.app.secrets.get(KEY)
            calls = self.app.modules.get("calls")
            if not key or calls is None:
                return
            for model in self.models(calls):
                try:
                    ws = self._call(self._connect(key, {"model": f"models/{model}"}), CONNECT_S * 2 + 1)
                except Failed:
                    continue
                self._call(_close(ws), CONNECT_S)
                self.resting_since = None
                self.fails.clear()
                self._event("rested", model=model)
                return
            self._event("probe failed")
        except Exception:
            pass
        finally:
            self._probe_at = time.monotonic() + PROBE_S
            self._probing = False

    def ahead(self) -> None:
        """(0.15.0, voice.listen.live_prewarm; the listener's thread, never blocks) Someone started to speak: his
        session is opened now if it's likely him (his face looking at it, or a turn of his in the last RESUME_S)."""
        if not self.v.setting("listen.live_prewarm") or not self.on():
            return
        lately = self._turn_at is not None and time.monotonic() - self._turn_at < RESUME_S
        if lately or nearby.owner_looking_now(self.app):
            threading.Thread(target=self.prewarm, args=("spoke",), name="voice-live-ahead", daemon=True).start()

    def rest(self) -> None:
        """(0.15.0) A conversation closed: his session is kept, silent, for the next one (see Kept above), or closed."""
        self.close_guest()
        s = self.sess
        if (s is None or s.closed or s.going or not s.ended or s.desk is not None or self.v.desk_calling is not None
                or not self.v.setting("live.resume") or not self.v.setting("listen.live_prewarm") or not self.on()
                or self.v.blocked()):  # fmt: skip
            self.close()
            return
        s.warm, s.why = True, "kept"

    def prewarm(self, why: str, switch: str = "listen.live_prewarm") -> bool:
        """(0.9.2) Open the owner's session ahead, on a thread (why: "face", "wake", "fast", "spoke"): connect and setup
        only,
        no sound. Only Voice calls it, and only for his recognised face or his verified wake word (fast_live: his face
        looking and talking). False when it doesn't: the switch off, Live off, resting, no key, a session open or
        opening already, the rate cap."""
        if not self.on() or not self.v.setting(switch) or not self.v.setting("speak.on") or self.v.portal_cut():
            return False
        if self.resting() or not self.app.secrets.get(KEY) or self.app.modules.get("calls") is None:
            return False
        now = time.monotonic()
        with self._warm_lock:
            s = self.sess
            if self._warming is not None or (s is not None and not s.closed and not s.going):
                return False
            if why == "face" and now < self._face_rest:
                return False
            if sum(now - t < PREWARM_WINDOW_S for t in self.warms) >= (SPOKE_MAX if why == "spoke" else PREWARM_MAX):
                return False
            self.warms.append(now)
            self._warming = threading.Event()
        threading.Thread(target=self._prewarm, args=(why,), name="voice-live-warm", daemon=True).start()
        return True

    def _prewarm(self, why: str) -> None:
        done = self._warming
        t0 = time.monotonic()
        try:
            sess = self._open(self.app.secrets.get(KEY), self.app.modules.get("calls"))
            sess.warm, sess.why = True, why
            with self._warm_lock:
                old = self.sess
                if old is None or old.closed or old.going:
                    self.sess = sess
                    sess = None
            if sess is not None:
                self._end(sess)
            self._event("prewarm", why=why, ms=round((time.monotonic() - t0) * 1000))
        except Exception as e:
            self._event("prewarm failed", why=why, code=e.code if isinstance(e, Failed) else type(e).__name__)
        finally:
            with self._warm_lock:
                self._warming = None
            if done is not None:
                done.set()

    def _ready(self, sess: Session | None) -> bool:
        """(0.9.2) Is this session good to send a turn on? Idle a while: a ping first (no pong: no)."""
        if sess is None or sess.closed or sess.going:
            return False
        if time.monotonic() - sess.used_at < (PING_IDLE_S if sess.warm else PING_IDLE_TALK_S):
            return True
        try:
            self._call(_ping(sess.ws), PING_S + 0.5)
            return True
        except Exception:
            self._event("ping failed")
            return False

    def _session(self, key: str, calls, turn: dict) -> Session:
        """The owner's session for this turn: a prewarm under way waited for, a prewarmed one adopted, the one open
        for this conversation reused, or a new one."""
        w = self._warming
        if w is not None:
            w.wait(CONNECT_S * 2 + 1)
        sess = self.sess
        if sess is not None and sess.warm and sess.desk is self.v.desk_calling and self._ready(sess):
            sess.warm, sess.portal = False, self.v.portal.session
            self.warm_count += 1
            turn["live_warm"] = 1
        elif sess is None or sess.portal != self.v.portal.session or not self._ready(sess):
            self.close()
            sess = self.sess = self._open(key, calls)
        fast.stamp(turn, "live_open")
        return sess

    def early_session(self) -> Session | None:
        """(0.15.0, sooner.py; its own thread) A session of his a turn can go to while it's being said: the one opened
        ahead or the open conversation's, at rest. Opened now when there's none; None when it can't be had soon."""
        if self._warming is None and (self.sess is None or self.sess.closed or self.sess.going):
            self.prewarm("spoke")
        w = self._warming
        if w is not None:
            w.wait(CONNECT_S)
        s = self.sess
        if s is None or s.guest or s.desk is not self.v.desk_calling or s.playing or s.q is not None or not s.ended:
            return None
        if not (s.warm or s.portal == self.v.portal.session) or s.waiting() or not self._ready(s):
            return None
        return s

    def _resume_handle(self) -> str | None:
        h = self._handle
        if h is None or time.monotonic() - h[1] > RESUME_S:
            return None
        return h[0]

    # ------------------------------------------------------------------------------------------ Voice's hooks
    def keep(self, pcm: bytes | None, who=None) -> None:
        """hear() / barge_turn(): the sound of a turn the gate admitted, kept (memory, this turn only) when the switch
        is on and Voice ID says it's the owner's (anyone's with live_everyone). keep(None): the turn is over, it's
        dropped."""
        owner = who is not None and getattr(who, "decision", "") == "owner"
        ok = pcm and self.on() and (owner or self.everyone())
        self._pcm = pcm if ok else None
        if pcm is None:
            self._spoke = False

    def spoken(self) -> bool:
        """Voice._portal_speak: was this answer said by Live already? (Asked once.)"""
        out, self._spoke = self._spoke, False
        return out

    def close(self) -> None:
        """The portal closed (or Voice stopped): the sessions end. Never waits."""
        s, self.sess = self.sess, None
        self.close_guest()
        self._end(s)
        self.sooner.waits = None  # what it was still answering went with it

    def close_guest(self) -> None:
        """(0.9.2) The guest session ends (the portal closed, or the owner's turn came). Never waits."""
        g, self.gsess = self.gsess, None
        self._end(g)

    def _end(self, s: Session | None) -> None:
        if s is None:
            return
        s.closed = True
        s.put(("closed",))
        loop = self.loop
        if loop is not None and not loop.is_closed():
            if s.hold is not None:  # (0.15.0) tools still waiting for the gate: they see it's closed, and stop
                loop.call_soon_threadsafe(s.hold.set)
            asyncio.run_coroutine_threadsafe(_close(s.ws), loop)

    def turn(self, text: str, turn: dict, guest: str = "") -> str | None:
        """Voice.ask_brain, for an owner's turn: Live answers aloud and its words come back, or None (it couldn't:
        the usual way answers). text: the words written out here (shown and kept if Live sends none). guest (0.9.2,
        live_everyone): not the owner's turn ("unsure", "guest", "none"): the guest session answers it."""
        pcm, self._pcm = self._pcm, None
        if not pcm or not self.on() or self.v.portal_cut() or not self.v.setting("speak.on"):
            return None
        if guest:
            return self._guest_turn(text, turn, pcm, guest) if self.everyone() else None
        if not turn.get("faced") and not self.everyone():
            return None  # (faced: Voice's face check saw you close and facing it for this very turn)
        self.close_guest()  # (0.9.2) your turn: never the guest session, nor anything it heard
        key = self.app.secrets.get(KEY)
        calls = self.app.modules.get("calls")
        if not key or calls is None:
            self._event("no key" if not key else "no calls", fallback=True)
            return None
        if self.resting():  # (0.9.2, breaker) no 5 s wait on a connection that keeps failing
            self._event("resting", fallback=True)
            return None
        t0 = time.monotonic()
        before = set(turn)
        self._ran = ran = []
        try:
            early = self.sooner.take(pcm)  # (0.15.0) sent while you said it: its answer is on the way
            sess = self._session(key, calls, turn)
            if early is not None and early.sess is not sess:  # that connection went meanwhile: sent whole on a new one
                early = None
            if early is not None:
                turn["live_early"] = 1
                self.sooner.go(early)
            try:
                heard, said = self._answer(sess, pcm, turn, early)
            except Failed as e:
                speech = early.speech if early is not None else len(pcm) / 2 / IN_RATE - AROUND_S
                words = text.strip() if speech < SHORT_S else ""
                if e.stage != "first sound" or ran or (early is None and not words) or self.v.portal_cut():
                    raise
                # (0.15.0) nothing came of it (it made nothing of what came last, say): sent whole after all. (0.16.9)
                # Of a word or two its words, written out here: Live said nothing to half a second of sound, sent twice,
                # and the usual AI answered 15 s later in another voice
                self._event("early late" if early is not None else "sent as words", model=sess.model)
                self.close()
                turn.pop("live_early", None)
                sess = self._session(key, calls, turn)
                heard, said = self._answer(sess, pcm, turn, words=words)
        except Exception as e:  # never silence: the usual way answers (and is timed as usual)
            self.close()
            for k in set(turn) - before:
                turn.pop(k, None)
            stage, code = (e.stage, e.code) if isinstance(e, Failed) else ("error", type(e).__name__)
            ms = round((time.monotonic() - t0) * 1000)
            acted = [r for r in ran if not self._reads(calls, r["name"])]  # (0.9.2) a read is safe to do again
            if acted:  # (0.8.18) it acted already: the usual way would do it again ("An order is already going")
                self._event(stage, fallback=False, code=code, ms=ms, tools=len(ran))
                return "" if self.v.portal_cut() else self._acted(text, acted)
            self._event(stage, fallback=True, code=code, ms=ms, **({"tools": len(ran)} if ran else {}))
            return "" if self.v.portal_cut() else None
        finally:
            del pcm
        turn["live"] = 1
        self._spoke = True
        self._turn_at = time.monotonic()
        sess.turns += 1
        if not self.v.portal.open or self.v.portal.session != sess.portal:  # it closed meanwhile (muted, off)
            self.rest()
        self._event("answered", model=sess.model, turns=sess.turns)
        reply = spoken(said)
        chat = self.app.modules.get("chat")
        if chat is not None and reply and self.app.is_on("chat"):  # the conversation carries on, as a typed one
            try:
                chat.record_turn(heard.strip() or text, reply)
            except Exception:
                pass
        self.app.after_turn(heard.strip() or text, via="voice_live")  # (0.9.0) noticed as a message from you
        return reply or ALOUD

    @staticmethod
    def _reads(calls, name: str) -> bool:
        """(0.9.2) A tool that only reads (READS, or Tool.writes False): Live failing after it, the usual way answers
        the turn and reading again changes nothing."""
        if name in READS:
            return True
        try:
            tool = next((t for t in calls.tools() if t.name == name), None)
        except Exception:
            return False
        return tool is not None and getattr(tool, "writes", None) is False

    def _acted(self, text: str, ran: list[dict]) -> str:
        """(0.8.18) Live ran tools that act in this turn and then failed: a set line says so, spoken the usual way
        (not by Live), and the turn doesn't go to your AI or the add-ons' plain words, which would run them again. A
        tool still running is waited for TOOL_WAIT_S. (0.9.2) A tool's result is never the answer: it's data (JSON
        often), and it was said aloud and shown as the answer once."""
        end = time.monotonic() + TOOL_WAIT_S
        running = sum(1 for r in ran if not r["done"].wait(max(0.0, end - time.monotonic())))
        reply = ACTED_RUNNING if running else ACTED
        chat = self.app.modules.get("chat")
        if chat is not None and self.app.is_on("chat"):
            try:
                chat.record_turn(text, reply)
            except Exception:
                pass
        self.app.after_turn(text, via="voice_live")  # (0.9.0) noticed as a message from you
        return reply

    # ---------------------------------------------------------------------------------------------- the setup
    def setup(self, calls, model: str) -> dict:
        """The call setup (Calls.config_template), as Live's setup message, for the desk."""
        cfg = calls.config_template()
        prof = {}
        try:
            prof = calls.live_profiles().get(model) or {}
        except Exception:
            pass
        gen: dict = {"responseModalities": ["AUDIO"]}
        speech = cfg.get("speechConfig")
        if isinstance(prof.get("voice"), str):  # another model: a voice it knows, or Google's default
            v = prof["voice"]
            speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}} if v else None
        if speech:
            gen["speechConfig"] = speech
        tools = [  # a turn waits for its tools' answers (behavior NON_BLOCKING is for calls)
            {
                "functionDeclarations": [
                    _blocking(d) for d in t.get("functionDeclarations") or [] if d.get("name") not in DESK_NEVER
                ]
            }
            for t in cfg.get("tools") or []
        ]
        si = desk(str(cfg.get("systemInstruction") or ""), DESK_ANY if self.everyone() else DESK) + "\n" + TOOL_RULES
        try:  # (0.9.0, calls.context_brief) who they are and how to help them, as every AI request is told
            from kurooto.providers.context import call_context

            about = call_context(self.app)
        except Exception:
            about = ""
        if about:
            si += "\n" + about
        dc = getattr(self.v, "desk_calling", None)
        if dc:  # (0.9.1, calls.desk_first) a call taken at the desk: Live goes through its steps
            si += f"\nThis talk is a call taken at the desk: {dc['reason']}. Go through it as the call would:\n"
            si += dc["script"]
        extra: dict = {}
        if self.v.setting("live.resume"):  # (0.9.2) his session only: a handle asked for, and used when there is one
            h = self._resume_handle()
            extra["sessionResumption"] = {"handle": h} if h else {}
        return {
            **extra,
            "model": f"models/{model}",
            "generationConfig": gen,
            "systemInstruction": {"parts": [{"text": si}]},
            "tools": tools,
            "inputAudioTranscription": {},
            "outputAudioTranscription": {},
            "contextWindowCompression": cfg.get("contextWindowCompression") or {"slidingWindow": {}},
            # Voice already cut the turn out (its own listener and gate): it says where the turn starts and ends
            "realtimeInputConfig": {"automaticActivityDetection": {"disabled": True}},
        }

    def guest_setup(self, calls, model: str, kind: str) -> dict:
        """(0.9.2, live_everyone) The guest session's setup, built from scratch: the assistant's name and the guest
        path's rules (providers/context.py guest_context), the voice, and the tell_guests line once. No tools, and
        nothing of the owner's: never Calls.config_template (his name, lessons, persona) or call_context."""
        from kurooto.core import guest
        from kurooto.modules.voice.portal import GUEST_NOTICE, UNSURE_NOTICE
        from kurooto.providers.context import guest_context

        gen: dict = {"responseModalities": ["AUDIO"]}
        voice = str(calls.setting("voice") or "")
        try:
            prof = calls.live_profiles().get(model) or {}
        except Exception:
            prof = {}
        if isinstance(prof.get("voice"), str):
            voice = prof["voice"]
        if voice:
            gen["speechConfig"] = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
        si = guest_context(self.app) + "\n" + GUEST_DESK
        told = getattr(self.v.portal, "_told", set())
        if kind in ("guest", "unsure") and guest.setting(self.app, "tell_guests", True) and kind not in told:
            line = UNSURE_NOTICE if kind == "unsure" else GUEST_NOTICE
            si += f'\nStart your first answer with this sentence, word for word: "{line}"'
        return {
            "model": f"models/{model}",
            "generationConfig": gen,
            "systemInstruction": {"parts": [{"text": si}]},
            "inputAudioTranscription": {},
            "outputAudioTranscription": {},
            "contextWindowCompression": {"slidingWindow": {}},
            "realtimeInputConfig": {"automaticActivityDetection": {"disabled": True}},
        }

    def _guest_turn(self, text: str, turn: dict, pcm: bytes, kind: str) -> str | None:
        """(0.9.2, live_everyone) A turn that isn't the owner's, in the guest session; None: the usual way (the text
        guest path) answers. Its rules first, as core/guest.py's: owner_only_at_all, a request that acts or reads
        his things, and the hourly cap go the usual way, which refuses them with the same lines."""
        from kurooto.core import guest

        if guest.setting(self.app, "mode", "owner_only_acts") == "owner_only_at_all":
            return None
        try:
            asks = guest.kind(self.app, text)
        except Exception:
            asks = "action"  # can't tell: the usual way decides
        if asks:
            self._event("refused", who="guest", fallback=True)
            return None
        key = self.app.secrets.get(KEY)
        calls = self.app.modules.get("calls")
        if not key or calls is None:
            self._event("no key" if not key else "no calls", fallback=True, who="guest")
            return None
        if self.resting():  # (0.9.2, breaker)
            self._event("resting", fallback=True, who="guest")
            return None
        if not guest.allowed_now(self.app):
            self._event("rate", fallback=True, who="guest")
            return None
        t0 = time.monotonic()
        before = set(turn)
        self._ran = []
        try:
            g = self.gsess
            if g is None or g.closed or g.portal != self.v.portal.session:
                self.close_guest()
                g = self.gsess = self._open(key, calls, guest=kind)
            fast.stamp(turn, "live_open")
            _heard, said = self._answer(g, pcm, turn)
        except Exception as e:
            self.close_guest()
            for k in set(turn) - before:
                turn.pop(k, None)
            guest.refund(self.app)  # the usual way counts it instead
            stage, code = (e.stage, e.code) if isinstance(e, Failed) else ("error", type(e).__name__)
            self._event(stage, fallback=True, code=code, ms=round((time.monotonic() - t0) * 1000), who="guest")
            return "" if self.v.portal_cut() else None
        finally:
            del pcm
        turn["live"] = 1
        self._spoke = True
        g.turns += 1
        if not self.v.portal.open or self.v.portal.session != g.portal:
            self.close_guest()
        self._event("answered", model=g.model, turns=g.turns, who="guest")
        return spoken(said) or ALOUD

    def models(self, calls) -> list[str]:
        """calls.live_models in order, those Google said don't exist left out, those that failed lately last."""
        names = list(calls.live_models())
        try:
            gone = set(calls.live.gone())
        except Exception:
            gone = set()
        names = [m for m in names if m not in gone] or names
        t = time.monotonic()
        return sorted(names, key=lambda m: self.bad.get(m, 0) > t)

    def _open(self, key: str, calls, guest: str = "") -> Session:
        last: Failed | None = None
        desk_call = self.v.desk_calling
        for model in self.models(calls):
            setup = self.guest_setup(calls, model, guest) if guest else self.setup(calls, model)
            ws, err = self._try(key, setup)
            if err is not None and (setup.get("sessionResumption") or {}).get("handle"):
                self._handle = None  # (0.9.2, resume) a stale handle: once more without it
                ws, err = self._try(key, self.setup(calls, model))
            if err is not None:
                self.bad[model] = time.monotonic() + BAD_S
                self._event(err.stage, model=model, code=err.code, who="guest" if guest else None)
                last = err
                continue
            self.bad.pop(model, None)
            sess = Session(ws, model, self.v.portal.session, guest=bool(guest))
            sess.desk = desk_call
            self._call(_start(sess, self._read(sess)), CONNECT_S)
            self.fails.clear()
            return sess
        self._open_failed()  # (0.9.2, breaker) a hard failure: every model refused
        raise last or Failed("connect")

    def _try(self, key: str, setup: dict):
        try:
            return self._call(self._connect(key, setup), CONNECT_S * 2 + 1), None
        except Failed as e:
            return None, e

    async def _connect(self, key: str, setup: dict):
        from websockets.asyncio.client import connect
        from websockets.exceptions import ConnectionClosed

        try:
            egress.allow(LIVE_URL, FEATURE)
            ws = await connect(
                LIVE_URL,
                additional_headers={"x-goog-api-key": key},  # a header: the address never carries it
                open_timeout=CONNECT_S,
                max_size=16 * 1024 * 1024,
                user_agent_header="kurooto",
                logger=_log,
            )
        except Exception as e:
            raise Failed("connect", _code(e)) from None
        try:
            await ws.send(json.dumps({"setup": setup}))
            async with asyncio.timeout(CONNECT_S):
                while "setupComplete" not in _parse(await ws.recv()):
                    pass
        except (ConnectionClosed, TimeoutError, OSError) as e:
            await _close(ws)
            raise Failed("setup", _code(e)) from None
        return ws

    # ----------------------------------------------------------------------------------------------- a turn
    def _answer(self, sess: Session, pcm: bytes, turn: dict, early: Stretch | None = None,
                words: str = "") -> tuple[str, str]:  # fmt: skip
        """Sends the turn (early: it went while you said it; words: these in place of its sound), plays the answer as
        it comes; (what Live heard, what it said)."""
        q: queue.Queue = queue.Queue() if early is None else early.q
        sess.q = q
        if early is None:
            with sess.lock:
                sess.ended = False
            try:
                if words:
                    self._call(_note(sess.ws, words), CONNECT_S)
                else:
                    self._call(_send_turn(sess, pcm, start=not sess.active), CONNECT_S)
            except Exception:
                raise Failed("send") from None
            sess.active = False
        fast.stamp(turn, "sent", early.end_at if early is not None else None)
        heard: list[str] = []
        said: list[str] = []
        cue = Cue(self.v, turn) if self.v.setting("live.ack") else None  # (0.9.2, voice.live.ack)
        due = Due(sess.model)  # (0.16.4) a tool called in the middle of its answer
        wait = WORDS_FIRST_S if words else FIRST_S
        if early is not None:
            wait = SHORT_FIRST_S if early.speech < SHORT_S else EARLY_FIRST_S
        try:
            first = self._first(q, heard, said, turn, cue, wait, due)
        finally:
            if cue is not None:
                cue.heard()
        if first is None:
            raise Failed("first sound")
        done = self._play(sess, q, bytearray(first), heard, said, turn, due)
        if done == CAPPED:  # (0.9.2, spoken_max_s) the rest isn't said: its words are still taken, to be shown
            done = self._rest(q, heard, said, due)
        if due.open():  # (0.16.4) stopped, or given up on, before its answer to a tool came. That may still come, and
            self._leave(sess)  # must never be taken for the next turn's: this connection isn't used again
        elif not done:
            with sess.lock:  # cut off: the rest of that answer is dropped as it arrives
                sess.stale = not sess.ended
                cut = sess.stale and not sess.closed
            if cut:  # (0.9.2) and Google stops making it: a new activity interrupts the answer there too
                try:
                    self._call(_activity(sess.ws), CONNECT_S)
                    sess.active = True  # the next turn's sound belongs to it: no second activityStart
                except Exception:
                    pass
        fast.stamp(turn, "answer")
        sess.q = sess.heard = None
        sess.used_at = time.monotonic()
        if done and due.late:  # (0.16.4) "On it", and nothing came of it: it says so
            self._event("no answer", model=sess.model, tools=due.calls)
            line = NO_ANSWER_RUNNING if due.running else NO_ANSWER
            _space(said)
            said.append(line)
            if not self.v.portal_cut():
                self.v.speaker.say(line, wait=True)
        if not sess.guest:  # (0.9.0, mind.promises.answers) a promise said at the desk is written down; never a guest's
            try:
                from kurooto.mind import promises

                promises.said(self.v.app, "".join(said), "desk")
            except Exception:
                pass
        return "".join(heard), re.sub(r" {2,}", " ", "".join(said))

    def _leave(self, sess: Session) -> None:
        """(0.16.4) This session isn't used again: the next turn opens another (resumed, with live.resume)."""
        if self.sess is sess:
            self.sess = None
        elif self.gsess is sess:
            self.gsess = None
        self._end(sess)

    def _rest(self, q: queue.Queue, heard: list, said: list, due: Due) -> bool:
        """(0.9.2, spoken_max_s) The answer past its cap: its words kept (shown), its sound dropped; True at its end."""
        end = time.monotonic() + TURN_S
        while time.monotonic() < end:
            try:
                item = q.get(timeout=due.left(max(0.0, end - time.monotonic())))
            except queue.Empty:
                if due.open():
                    due.give_up(said)
                return due.open()
            if item[0] == "in":
                heard.append(item[1])
            elif item[0] == "out":
                said.append(item[1])
            elif item[0] == "audio":
                due.sound(item[1])
            elif item[0] == "tool":
                due.tool()
            elif item[0] == "tool_sent":
                due.sent(item[1])
            elif item[0] == "done":
                if due.done():
                    return True
                _space(said, over=True)
            elif item[0] in ("closed", "interrupted"):
                return False
        return False

    def _first(self, q: queue.Queue, heard: list, said: list, turn: dict, cue: Cue | None = None,
               wait: float = 0.0, due: Due | None = None) -> bytes | None:  # fmt: skip
        """Waits for the first sound (wait, else FIRST_S); None: none came. (0.9.2) cue: the heard-you sound, after
        ACK_AFTER_S and on a tool call. (0.9.3, a fix) A tool call stops the clock while the tool runs (TOOL_RUN_S at
        most: Live can't speak before its result), and the full FIRST_S starts again once the result is sent, the cue
        played again then; the turnComplete Live sends with its tool call isn't the answer's end (due)."""
        due = due or Due()
        end = time.monotonic() + (wait or FIRST_S)
        if cue is not None:
            cue.start()
        while True:
            try:
                item = q.get(timeout=max(0.0, end - time.monotonic()))
            except queue.Empty:
                return None
            kind = item[0]
            if kind == "audio":
                fast.stamp(turn, "audio")
                due.sound(item[1])
                return item[1]
            if kind == "tool":
                due.tool()
                end = time.monotonic() + TOOL_RUN_S
                if cue is not None:
                    cue.play(again=True)
            elif kind == "tool_sent":
                due.sent(item[1])
                if not due.running:
                    end = time.monotonic() + FIRST_S  # the full wait for Live's answer to the result
                    if cue is not None:
                        cue.play(again=True)
            elif kind == "done" and not due.done():
                _space(said, over=True)
            elif kind == "in":
                heard.append(item[1])
            elif kind == "out":
                fast.stamp(turn, "first_text")
                said.append(item[1])
            elif kind in ("done", "closed", "interrupted"):
                return None

    def _await(self, sp, q: queue.Queue, due: Due) -> tuple:
        """(0.16.4) Nothing to say until Live answers a tool's result: the next thing it sends; "stopped": you stopped
        it or cut in meanwhile; "late": it didn't come in time."""
        while True:
            if sp._held.is_set() and not sp._wait_held():
                return ("stopped",)
            if sp._cancel.is_set():
                return ("stopped",)
            left = due.left(TURN_S)
            if left <= 0:
                return ("late",)
            try:
                return q.get(timeout=min(left, WAIT_LOOK_S))
            except queue.Empty:
                pass

    def _hold_to_it(self, sess: Session, said: list, due: Due) -> bool:
        """(0.16.4) It ended its turn on a promise ("Let me pull that up") and called no tool: told so, once a turn. A
        guest's session has no tools to call."""
        if sess.guest or due.calls or due.nudged or self.v.portal_cut() or not promised("".join(said)):
            return False
        try:
            self._call(_note(sess.ws, NUDGE), CONNECT_S)
        except Exception:
            return False
        due.nudge()
        self._event("held to it", model=sess.model)
        return True

    def _play(self, sess: Session, q: queue.Queue, buf: bytearray, heard: list, said: list, turn: dict, due: Due):
        """Through Voice's Speaker (its outputs, barge-in, the waveform), a piece at a time as the sound comes in.
        True: the answer came to its end; False: cut off (stopped, barged in on, interrupted, the session gone);
        CAPPED (0.9.2, voice.live.spoken_max_s): stopped at a sentence end past the cap, the rest still coming."""
        sp = self.v.speaker
        barge = getattr(self.v, "barge", None)
        if not sp.lock.acquire(timeout=TURN_S):
            return False
        ended = cut = False
        gaps = 0
        try:
            cap = float(self.v.setting("live.spoken_max_s") or 0)
        except (TypeError, ValueError):
            cap = 0.0
        got = len(buf)  # bytes of sound received
        played = 0  # bytes played
        stop_at: int | None = None  # (cap) play up to this many bytes, then stop
        flush = False  # (0.16.4) its turn ended for a tool: what's in is played, however little it is
        quiet = False  # (0.16.4) all of that was said, and the answer to the tool's result hasn't begun

        def take(item: tuple) -> None:
            nonlocal ended, cut, flush
            nonlocal got
            kind = item[0]
            if kind == "audio":
                buf.extend(item[1])
                got += len(item[1])
                due.sound(item[1])
            elif kind == "in":
                heard.append(item[1])
            elif kind == "out":
                fast.stamp(turn, "first_text")
                said.append(item[1])
                if barge is not None:  # barge-in: the words being said (the echo's), as for speech made here
                    try:  # (0.16.1) all of them: they come faster than they're said, and only the last few counted
                        barge.speaking(["".join(said)], same=True)
                    except Exception:
                        pass
            elif kind == "tool":
                due.tool()
                _space(said)
            elif kind == "tool_sent":
                due.sent(item[1])
                _space(said)
            elif kind == "done":
                if due.done() and not (stop_at is None and self._hold_to_it(sess, said, due)):
                    ended = True
                else:
                    flush = bool(buf)
                    _space(said, over=True)
            elif kind == "late":
                due.give_up(said)
                ended = True
            elif kind in ("closed", "interrupted", "stopped"):
                ended = cut = True

        # (0.9.2) an add-on's output takes it: about a second a piece
        out = bool(getattr(sp, "_outputs", None)) and not getattr(sp, "_here", False)
        first, each, most = (OUT_FIRST_PIECE, OUT_PIECE, OUT_MAX_PIECE) if out else (FIRST_PIECE, PIECE, MAX_PIECE)
        try:
            sp.busy = True
            sp._cancel.clear()
            sp._held.clear()
            sp._turn = turn
            sess.playing = True
            self.v.portal.state("speaking")
            want = first
            if barge is not None:
                barge.voice = f"live {self.app.settings.get('calls.voice') or ''}"
                barge.speaking(["".join(said)], same=False)
            own = bytearray()  # its first seconds, for its own voice print (memory only)
            behind = False  # (0.16.3) the last piece went short, as nothing more had come: gather some again
            while True:
                by = None
                while not ended and len(buf) < want and not flush:  # enough for a piece, or the end
                    if not buf and due.wait():  # (0.16.4) it called a tool: the answer to that is still to come
                        if not quiet and sp._lead() <= 0:  # and all it said was heard: the page shows it's at work
                            quiet = True
                            sp.drain()
                            self.v.portal.state("thinking")
                        take(self._await(sp, q, due))
                        continue
                    if behind:
                        by = time.monotonic() + REFILL_WAIT_S if by is None and buf else by
                        dry = None if by is None else max(0.0, by - time.monotonic())
                    else:  # (0.16.1) nothing left to play this soon: what's in goes
                        dry = sp.dry() if buf and played else None
                    if dry is None and buf and due.asked:  # (0.16.4) a first "On it" shorter than a piece
                        dry = REFILL_WAIT_S
                    try:
                        take(q.get(timeout=due.left(TURN_S) if dry is None else dry))
                    except queue.Empty:
                        if dry is None and due.open():
                            take(("late",))
                        elif dry is None:
                            ended = cut = True
                        else:
                            behind = not behind
                            break
                else:
                    behind = False
                if buf and quiet:
                    quiet = behind = False
                    self.v.portal.state("speaking")
                elif buf and played and sp.starved():
                    gaps += 1
                while not ended:  # and whatever else is in already
                    try:
                        take(q.get_nowait())
                    except queue.Empty:
                        break
                if cut:
                    return False
                if cap > 0 and stop_at is None and played >= cap * OUT_RATE * 2:
                    stop_at = cap_at(played, got, "".join(said), cap * 1.5 * OUT_RATE * 2)
                if stop_at is not None and played >= stop_at:
                    turn["capped"] = 1
                    return True if ended and not buf else CAPPED
                if buf:
                    n = most if stop_at is None else max(2, min(most, stop_at - played))
                    piece = bytes(buf[:n])
                    del buf[:n]
                    flush = flush and bool(buf)
                    played += len(piece)
                    if own is not None and barge is not None:
                        own += piece
                        if len(own) >= barge.OWN_S * OUT_RATE * 2:
                            barge.itself(bytes(own), OUT_RATE)
                            own = None
                    words = "".join(said)
                    self.v.captions.words(
                        words, len(words) if ended and not buf else int(len(words) * played / max(1, got)),
                        len(piece) / 2 / OUT_RATE, sp._lead(),
                    )  # fmt: skip
                    if not sp.say_piece(piece, OUT_RATE):
                        return False
                want = max(each, REFILL) if behind else each
                if ended and not buf:
                    return True
        finally:
            try:
                sp.drain()  # (0.9.2) pieces handed ahead to a gapless output play out (or were stopped) first
            except Exception:
                pass
            self.v.captions.end()
            if gaps:  # (0.16.3) how often it had nothing to play in the middle of an answer
                self.v.app.events.emit("voice_gaps", count=gaps, sound_ms=int(played / 2 / OUT_RATE * 1000))
            if barge is not None:
                barge.voice = ""
            sess.playing = False
            sp._turn = None
            sp.busy = False
            sp.until = time.monotonic() + 0.4
            sp.lock.release()

    # ------------------------------------------------------------------------------------------ the session
    async def _read(self, sess: Session) -> None:
        """Everything Live sends, handed to the turn being answered; tool calls run here (never on the turn's
        thread, which may be playing)."""
        try:
            async for raw in sess.ws:
                m = _parse(raw)
                sru = m.get("sessionResumptionUpdate")
                if isinstance(sru, dict) and not sess.guest and sru.get("resumable") and sru.get("newHandle"):
                    h = (str(sru["newHandle"]), time.monotonic())  # (0.9.2) his session only, memory
                    if sess.waiting():  # (0.15.0) of a turn the gate hasn't taken: it counts only if it does
                        sess.kept_handle = h
                    elif not sess.closed:
                        self._handle = h
                if m.get("goAway") is not None:  # (0.9.2) Google will close it soon: the next turn opens afresh
                    sess.going = True
                over = (m.get("voiceActivity") or {}).get("type") == "ACTIVITY_END"
                written = (m.get("serverContent") or {}).get("inputTranscription") or {}
                if sess.heard is not None and (over or written.get("text")):
                    sess.heard(str(written.get("text") or ""), over)
                if sess.skip:
                    if sess.skip == "on" or not (over or written.get("text")):
                        if written.get("text"):
                            sess.put(("in", str(written["text"])))
                        continue
                    with sess.lock:
                        sess.skip, sess.ended, sess.stale, sess.swallow = "", False, False, False
                if m.get("toolCall") and not sess.stale:
                    sess.swallow = False
                    sess.put(("tool",))
                    await _start(sess, self._tools(sess, m["toolCall"]))
                sc = m.get("serverContent")
                if not isinstance(sc, dict):
                    continue
                end = bool(sc.get("turnComplete") or sc.get("interrupted"))
                with sess.lock:
                    if end:
                        sess.ended = True
                    if sess.stale:  # the rest of an answer that was cut off: dropped
                        if end:
                            sess.stale = False
                            sess.swallow = not sc.get("turnComplete")  # interrupted: its turnComplete may follow
                        continue
                    if sess.swallow and sc.get("turnComplete") and not sc.get("modelTurn"):
                        sess.swallow = False
                        continue
                    if sc.get("modelTurn") or sc.get("outputTranscription"):
                        sess.swallow = False
                    if sc.get("modelTurn") and not end:  # (0.16.4) the answer to a tool's result: a turn of its own
                        sess.ended = False
                for p in (sc.get("modelTurn") or {}).get("parts") or []:
                    data = (p.get("inlineData") or {}).get("data") if isinstance(p, dict) else None
                    if data:
                        sess.put(("audio", base64.b64decode(data)))
                for k, tag in (("inputTranscription", "in"), ("outputTranscription", "out")):
                    t = (sc.get(k) or {}).get("text")
                    if t:
                        sess.put((tag, str(t)))
                if sc.get("interrupted"):  # Live stopped its answer: so does the sound
                    if sess.playing:
                        self.v.speaker.stop()
                    sess.put(("interrupted",))
                if sc.get("turnComplete"):
                    sess.put(("done",))
        except Exception as e:
            code = _code(e)
            if code in (1008, 1011) and not sess.closed:  # (0.15.0) your key's limit per minute, or a fault of theirs
                self.bad[sess.model] = time.monotonic() + BAD_S  # the next Live model goes first for a while
                self._event("closed", model=sess.model, code=code, who="guest" if sess.guest else None)
        finally:
            sess.closed = True
            sess.put(("closed",))

    async def _tools(self, sess: Session, call: dict) -> None:
        loop = asyncio.get_running_loop()
        if sess.waiting():  # (0.15.0) nothing is done for a turn that may not have been said to it
            part = sess.part
            await sess.hold.wait()
            if sess.closed or sess.part != part:
                return
        sess.busy_tools += 1
        sess.asked_at = time.monotonic()
        try:
            for fc in call.get("functionCalls") or []:
                name, args = str(fc.get("name") or ""), fc.get("args")
                if sess.guest:  # (0.9.2) the guest session declares none; one asked for anyway never runs
                    sess.results.append({"id": fc.get("id"), "name": name, "response": {"result": NO_TOOLS}})
                    continue
                res = await loop.run_in_executor(None, self.run_tool, name, args if isinstance(args, dict) else {})
                sess.results.append({"id": fc.get("id"), "name": name, "response": {"result": res}})
        finally:
            sess.busy_tools -= 1
            sess.gathered += 1
        t = time.monotonic()
        while (
            not sess.closed
            and sess.results
            and (time.monotonic() - sess.asked_at < GATHER_S or (sess.busy_tools and time.monotonic() - t < HOLD_S))
        ):
            await asyncio.sleep(0.02)
        out, sess.results = sess.results, []  # the first one here sends them all
        n, sess.gathered = sess.gathered, 0
        if n:  # (0.9.3) the first-sound wait starts again in full (_first). (0.16.4) before the answer can come
            sess.put(("tool_sent", n))
        if out and not sess.closed:
            try:
                await sess.ws.send(json.dumps({"toolResponse": {"functionResponses": out}}))
            except Exception:
                pass

    def run_tool(self, name: str, args: dict):
        """A tool Live asked for: through calls' run_tool, except a guarded one (core/tap.py): at the desk you're not
        on a live phone call, so it asks Approve / Deny first and runs only on Approve."""
        calls = self.app.modules.get("calls")
        if calls is None:
            return f"There's no {name} tool."
        if name in DESK_NEVER:  # (0.8.17) it could approve its own guarded action: the tap decides, not the AI
            return "Approvals are answered by their tap (the phone or the dashboard), never here. Tell them it waits."
        rec = {"name": name, "done": threading.Event(), "out": None}
        self._ran.append(rec)  # (0.8.18) this turn acted: a fallback mustn't do it again
        try:
            tool = next((t for t in calls.tools() if t.name == name), None)
            action = tap.action_of(tool, args) if tool is not None else ""
            out = tap.ask_first(self.app, tool, action, args, via="voice") if action else calls.run_tool(name, args)
        except Exception as e:
            out = f"That failed: {type(e).__name__}"
        if isinstance(out, dict) and name == "pending_items":  # (0.9.0) the desk's setup already says who they are
            out = {k: v for k, v in out.items() if k != "about_them"}
        try:
            json.dumps(out)
        except (TypeError, ValueError):
            out = str(out)
        rec["out"] = out
        rec["done"].set()
        return out

    # ------------------------------------------------------------------------------------------- plumbing
    def _call(self, coro, timeout: float):
        """Runs a coroutine on Live's own loop (a thread of its own) and waits for it."""
        loop = self._loop()
        fut = asyncio.run_coroutine_threadsafe(coro, loop)
        try:
            return fut.result(timeout)
        except Failed:
            raise
        except Exception as e:
            fut.cancel()
            raise Failed("connect", _code(e)) from None

    def _loop(self) -> asyncio.AbstractEventLoop:
        with self._loop_lock:
            if self.loop is None or self.loop.is_closed():
                loop = asyncio.new_event_loop()
                threading.Thread(target=loop.run_forever, name="voice-live", daemon=True).start()
                self.loop = loop
            return self.loop

    def _event(self, stage: str, **fields) -> None:
        """voice_live: the stage, the model, numbers; never words, sound or the key."""
        self.app.events.emit("voice_live", stage=stage, **{k: v for k, v in fields.items() if v not in (None, "")})


def desk(si: str, end: str = DESK) -> str:
    """The call's instructions, for the desk: the time filled in, "on a call" lines changed or left out."""
    si = si.replace("%%NOW%%", now().strftime("%A %d %B %Y, %H:%M"))
    si = si.replace("on a live voice call.", "talking with them aloud at their computer.")
    si = si.replace("Talk like a friend on a call", "Talk like a friend sitting with them")
    lines = [ln for ln in si.split("\n") if "every call" not in ln]  # (pending_items' "at the start of every call")
    return "\n".join([*lines, end])


def spoken(said: str) -> str:
    """(0.9.2) The answer shown and kept: Live's own words (its output transcription), never data. Words that read as
    a tool's JSON (it read a result out) are left out: "(answered aloud)" stands for them."""
    t = (said or "").strip()
    if t[:1] in "{[" and ('":' in t or t[-1:] in "}]"):
        return ""
    return t


def _blocking(d: dict) -> dict:
    return {k: x for k, x in d.items() if k != "behavior"}


async def _start(sess: Session, coro) -> None:
    task = asyncio.create_task(coro)
    sess.tasks.add(task)
    task.add_done_callback(sess.tasks.discard)


def _space(said: list, over: bool = False) -> None:
    """(0.16.4) Between "On it." and what came of it (its words come in pieces, spaces and all, but none there). over:
    that turn of its is over, so a word can't be cut in two."""
    if said and (over or said[-1].endswith((".", "!", "?"))):
        said.append(" ")


async def _note(ws, text: str) -> None:
    await ws.send(json.dumps({"realtimeInput": {"text": text}}))


async def _activity(ws) -> None:
    """(0.9.2) You talked over the answer (barge-in, a stop): Live is told your activity started, which interrupts
    the answer it's still making."""
    await ws.send(json.dumps({"realtimeInput": {"activityStart": {}}}))


async def _send_turn(sess: Session, pcm: bytes, start: bool = True) -> None:
    ws = sess.ws
    async with sess.order():
        if start:
            await ws.send(json.dumps({"realtimeInput": {"activityStart": {}}}))
        for i in range(0, len(pcm), CHUNK):
            data = base64.b64encode(pcm[i : i + CHUNK]).decode("ascii")
            audio = {"data": data, "mimeType": f"audio/pcm;rate={IN_RATE}"}
            await ws.send(json.dumps({"realtimeInput": {"audio": audio}}))
        await ws.send(json.dumps({"realtimeInput": {"activityEnd": {}}}))


async def _close(ws) -> None:
    try:
        await ws.close()
    except Exception:
        pass


def _parse(raw) -> dict:
    try:
        m = json.loads(raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw)
    except (ValueError, UnicodeDecodeError):
        return {}
    return m if isinstance(m, dict) else {}


def _code(e: BaseException) -> int | str:
    """A failure as a number or a short word (never its message: it may quote what was sent)."""
    rcvd = getattr(e, "rcvd", None)
    if rcvd is not None and getattr(rcvd, "code", None):
        return int(rcvd.code)
    resp = getattr(e, "response", None)
    if resp is not None and getattr(resp, "status_code", None):
        return int(resp.status_code)
    return type(e).__name__


CAPPED = "capped"


def cap_at(played: int, got: int, text: str, hard: float) -> int | None:
    """(0.9.2, spoken_max_s) Where to stop (bytes of sound), past `played`: the next sentence end in Live's transcript
    `text`, placed in the sound by the transcript's characters per byte received so far; None: no end yet (keep
    playing, asked again next piece), or `hard` bytes reached: here."""
    if not text or not got:
        return played if played >= hard else None
    per = len(text) / got
    pos = int(played * per)
    m = SENTENCE_END.search(text, pos)
    if m is None:
        return played if played >= hard else None
    at = int((m.end()) / per) + int(0.15 * OUT_RATE * 2)
    return max(played, at - at % 2)


class Cue:
    """(0.9.2, voice.live.ack) The heard-you sound on a Live turn: ACK_AFTER_S after it was sent with no sound from
    Live yet, and again on a tool call; Live's first sound cuts it off (heard())."""

    def __init__(self, v, turn: dict):
        self.v, self.turn = v, turn
        self.first = threading.Event()
        self.playing = False
        self.times = 0

    def start(self) -> None:
        def wait() -> None:
            if not self.first.wait(ACK_AFTER_S):
                self.play()

        threading.Thread(target=wait, name="voice-live-cue", daemon=True).start()

    def play(self, again: bool = False) -> None:
        if self.first.is_set() or self.playing or (self.times and not again):
            return
        self.times += 1
        try:
            self.v.publish("voice_ack", on=True)  # the page shows it heard you, whatever is played
            quiet = getattr(self.v, "cue_quiet", None)
            if quiet is not None and quiet():
                return
            how = str(self.v.setting("speak.ack") or "tone").strip().lower()
            got = self.v._ack_sound(how if how in ("tone", "word") else "tone")
            if got is None or self.first.is_set():
                return
            self.playing = True
            self.v.speaker.ack(*got, self.turn)
        except Exception:
            pass
        finally:
            self.playing = False

    def heard(self) -> None:
        """Live's first sound (or the turn ended): no cue now, and one playing is cut off."""
        self.first.set()
        if self.playing:
            try:
                self.v.speaker._cut_piece()
            except Exception:
                pass


async def _ping(ws) -> None:
    pong = await ws.ping()
    await asyncio.wait_for(pong, PING_S)
