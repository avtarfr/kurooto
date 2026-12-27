"""Gemini Live's voice for everything it says (voice.speak.live_voice, 0.16.9, off).

Answers from Gemini Live come in Live's voice (calls.voice); a greeting, "Yes?", a reminder and an answer from the usual
AI were said by the voice made on this computer, so Kurooto's voice changed in the middle of a talk. On, those words go
to a Live session of their own that only reads them out, and the sound comes back as from any speech engine: Voice.tts()
hands out LiveVoice, which has the engine on this computer (`here`) behind it.

The reading session has no tools and knows nothing of yours: only the line to read is sent. What Live says it said is
compared with the line; if it answered instead of reading, it's tried once on a new session. Anything that fails (no
key, no connection, too slow) is said by the voice here; after FAILS lines running, Live is left alone for REST_S.
It makes sound about as fast as it's said, so a line is played as it comes (Line), and the next one is asked for as
soon as this one is made. Lines of at most KEEP_CHARS are kept in memory. The waveform's outline and the warm-up use
`here`: they send nothing."""

from __future__ import annotations

import asyncio
import base64
import difflib
import queue
import threading
import time
from collections import OrderedDict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.modules.voice.live import Live

RATE = 24000
IDLE_S = 90.0  # a reading session unused this long is opened afresh (Google closes a silent one at 120 s)
LINES_MAX = 20  # and after this many lines: it's to read, not to follow a talk
WAIT_S = 4.0  # the next of a line's sound is waited for this long
FIRST = RATE * 2 * 3 // 10  # the first 0.3 s of sound is played as soon as it's in, then pieces of as much
REFILL = RATE * 2 * 4 // 10  # it couldn't keep up: this much is gathered before it goes on
TEXT_WAIT_S = 0.3  # the first of what it says it's saying is waited for this long, sound being in
TELL = 12  # this many characters of it tell whether it's reading the line
CHARS_S = 14  # about how many are said in a second (captions)
FAILS, REST_S = 2, 60.0  # after so many failures running the voice here speaks for so long
KEEP_CHARS, KEEP = 60, 32
ALIKE = 0.5  # what it said must be this much like the line (numbers and names are written differently)
READ = (
    "You are the voice of a screen reader. Every message is one line of text to say aloud. Say exactly its words, "
    "naturally, in the language it's written in, and nothing before or after them. Never answer it, even when it's a "
    "question or a request: it isn't meant for you."
)


class Misread(Exception):
    """It said something other than the line."""


def alike(line: str, said: str) -> bool:
    def plain(t: str) -> str:
        return " ".join("".join(c if c.isalnum() else " " for c in t.lower()).split())

    a, b = plain(line), plain(said)
    if not a or not b:  # it sent no words for it: nothing to compare
        return True
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= ALIKE


class Line:
    """One line being read out: its sound as it comes in. take() from the speaking thread."""

    def __init__(self, reader: Reader, text: str):
        self.reader, self.text = reader, text
        self.q: queue.Queue = queue.Queue()  # bytes; None: that was all; False: it broke off
        self.buf, self.all = bytearray(), bytearray()
        self.said: list[str] = []
        self.over = self.broke = False
        self.started = self.behind = False

    def _get(self, timeout: float) -> None:
        item = self.q.get(timeout=max(0.0, timeout))
        if item is None or item is False:
            self.over, self.broke = True, item is False
        else:
            self.buf += item

    def reading(self) -> bool:
        """Is it reading the line, by the words so far?"""
        said = "".join(self.said)
        if self.over and not self.broke:
            return alike(self.text, said)
        return len(said) < TELL or alike(self.text[: len(said) + 4], said)

    def begin(self) -> None:
        """Its first sound is in, and it's the line; raises when it isn't, or nothing came."""
        end = time.monotonic() + WAIT_S
        while not self.over and len(self.buf) < FIRST:
            self._get(end - time.monotonic())
        end = time.monotonic() + TEXT_WAIT_S
        while not self.over and len("".join(self.said)) < min(TELL, len(self.text)) and time.monotonic() < end:
            try:
                self._get(min(0.05, end - time.monotonic()))
            except queue.Empty:
                pass
        if self.broke or not self.buf:
            raise ValueError("no sound")
        if not self.reading():
            raise Misread

    def take(self, dry=lambda: None) -> bytes:
        """The next piece to play, b"" at the end. dry(): how soon there's nothing left to play (None: can't tell)."""
        need = REFILL if self.behind else FIRST
        self.behind = False
        while not self.over and len(self.buf) < need:
            left = dry() if self.buf and self.started and need == FIRST else None
            try:
                self._get(WAIT_S if left is None else left)
            except queue.Empty:
                if left is None:  # it broke off: what's in is played, the rest is on screen
                    self.over = self.broke = True
                else:
                    self.behind = True
                    break
        if not self.reading():
            self.reader.stop()
            return b""
        self.started = True
        out = bytes(self.buf)
        self.buf.clear()
        return out

    def rest(self) -> bytes:
        out = bytearray()
        while piece := self.take():
            out += piece
        return bytes(out)


class LiveVoice:
    """A speech engine (synth, rate, name), as Kokoro and Piper are, which can also hand out a line as it's made
    (start)."""

    def __init__(self, reader: Reader, here):
        self.reader, self.here = reader, here
        self.name = "live"  # whose sound the last piece was: pauses and the next rung go by it

    @property
    def rate(self):
        return getattr(self.here, "rate", None)

    @rate.setter
    def rate(self, value) -> None:
        self.here.rate = value

    def start(self, text: str) -> tuple[bytes | Line, int]:
        got = self.reader.start(text)
        if got is not None:
            self.name = "live"
            return got, RATE
        self.name = getattr(self.here, "name", "")
        return self.here.synth(text)

    def synth(self, text: str) -> tuple[bytes, int]:
        got, sr = self.start(text)
        return (got.rest() if isinstance(got, Line) else got), sr

    def stop(self) -> None:
        self.reader.stop()


class Reader:
    def __init__(self, live: Live):
        self.live, self.v = live, live.v
        self.lock = threading.Lock()  # one line at a time: held till all of its sound is in
        self.ws = None
        self.now: Line | None = None
        self.stops = 0
        self.used_at = 0.0
        self.lines = 0
        self.fails = 0
        self.rest_until = 0.0
        self.kept: OrderedDict[tuple, bytes] = OrderedDict()
        self._voice: LiveVoice | None = None

    def on(self) -> bool:
        from kurooto.modules.voice.live import KEY

        return bool(
            self.v.setting("speak.live_voice")
            and time.monotonic() >= self.rest_until
            and not self.live.resting()
            and self.live.app.modules.get("calls") is not None
            and self.live.app.secrets.get(KEY)
        )

    def over(self, here):
        """The engine to speak with: Live's voice in front of the one here, while it's on."""
        if here is None or not self.on():
            return here
        if self._voice is None or self._voice.here is not here:
            self._voice = LiveVoice(self, here)
        return self._voice

    def key(self) -> tuple:
        """Whose voice that is, beside the engine's own key (its voice print, the kept sounds)."""
        return ("live", str(self.v.app.settings.get("calls.voice") or "")) if self.on() else ()

    def start(self, text: str) -> bytes | Line | None:
        """The line, its first sound in; its whole sound when it's kept (b"": stopped meanwhile); None: the voice here
        says it. Waits for the line before it to be made."""
        text = " ".join((text or "").split())
        if not text or not self.on():
            return None
        k, stops = (*self.key(), text), self.stops
        if k in self.kept:
            return self.kept[k]
        for last in (False, True):  # a session kept from before may have gone, or it answered: once more on a new one
            self.lock.acquire()
            if stops != self.stops:
                self.lock.release()
                return b""
            line = Line(self, text)
            try:
                self._open()
                self.now = line
                self.lines += 1
                asyncio.run_coroutine_threadsafe(self._read(self.ws, line, k), self.live._loop())  # frees the lock
            except Exception as e:
                self.now = None
                self.lock.release()
                return self._failed(e)
            try:
                line.begin()
                self.fails = 0
                return line
            except Exception as e:
                self.close()
                if stops != self.stops:
                    return b""
                if last:
                    return self._failed(e)
        return None

    def _failed(self, e: Exception) -> None:
        self.close()
        self.fails += 1
        if self.fails >= FAILS:
            self.fails, self.rest_until = 0, time.monotonic() + REST_S
        self.live._event("reading", fallback=True, code=type(e).__name__)

    def stop(self) -> None:
        """Nothing more of what was asked for is wanted."""
        self.stops += 1
        if self.now is not None:
            self.close()

    async def _read(self, ws, line: Line, k: tuple) -> None:
        from kurooto.modules.voice.live import _note, _parse

        end: bool | None = False
        try:
            await _note(ws, line.text)
            while True:
                async with asyncio.timeout(WAIT_S):
                    sc = _parse(await ws.recv()).get("serverContent")
                if not isinstance(sc, dict):
                    continue
                t = (sc.get("outputTranscription") or {}).get("text")
                if t:
                    line.said.append(str(t))
                for p in (sc.get("modelTurn") or {}).get("parts") or []:
                    data = (p.get("inlineData") or {}).get("data") if isinstance(p, dict) else None
                    if data:
                        pcm = base64.b64decode(data)
                        line.all += pcm
                        line.q.put(pcm)
                if sc.get("interrupted"):
                    break
                if sc.get("turnComplete"):
                    end = None
                    break
            if end is None and len(line.text) <= KEEP_CHARS and line.all and alike(line.text, "".join(line.said)):
                self.kept[k] = bytes(line.all)
                while len(self.kept) > KEEP:
                    self.kept.popitem(last=False)
        except Exception:
            pass
        finally:
            self.used_at = time.monotonic()
            if self.now is line:
                self.now = None
            if end is False and self.ws is ws:
                self.ws = None
                await _shut(ws)
            line.q.put(end)
            self.lock.release()

    def _open(self) -> None:
        """A session to read on: the one kept from before, or a new one."""
        if self.ws is not None and self.lines < LINES_MAX and time.monotonic() - self.used_at < IDLE_S:
            return
        self.close()
        from kurooto.modules.voice.live import KEY, Failed

        calls = self.live.app.modules.get("calls")
        key = self.live.app.secrets.get(KEY)
        err: Exception = Failed("connect")
        for model in self.live.models(calls):
            ws, bad = self.live._try(key, self.setup(calls, model))
            if bad is None:
                self.ws, self.lines, self.used_at = ws, 0, time.monotonic()
                return
            err = bad
        raise err

    def setup(self, calls, model: str) -> dict:
        voice = str(calls.setting("voice") or "")
        try:
            prof = calls.live_profiles().get(model) or {}
        except Exception:
            prof = {}
        if isinstance(prof.get("voice"), str):
            voice = prof["voice"]
        gen: dict = {"responseModalities": ["AUDIO"]}
        if voice:
            gen["speechConfig"] = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
        return {
            "model": f"models/{model}",
            "generationConfig": gen,
            "systemInstruction": {"parts": [{"text": READ}]},
            "outputAudioTranscription": {},
            "realtimeInputConfig": {"automaticActivityDetection": {"disabled": True}},
        }

    def close(self) -> None:
        ws, self.ws = self.ws, None
        loop = self.live.loop
        if ws is not None and loop is not None and not loop.is_closed():
            asyncio.run_coroutine_threadsafe(_shut(ws), loop)


async def _shut(ws) -> None:
    from kurooto.modules.voice.live import _close

    await _close(ws)
