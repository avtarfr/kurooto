"""Gemini Live's voice for everything it says (voice.speak.live_voice, 0.16.9, off).

Answers from Gemini Live come in Live's voice (calls.voice); a greeting, "Yes?", a reminder and an answer from the usual
AI were said by the voice made on this computer, so Kurooto's voice changed in the middle of a talk. On, those words go
to a Live session of their own that only reads them out, and the sound comes back as from any speech engine: Voice.tts()
hands out LiveVoice, which has the engine on this computer (`here`) behind it.

The reading session has no tools and knows nothing of yours: only the line to read is sent. What Live says it said is
compared with the line; if it answered instead of reading, it's tried once on a new session. Anything that fails (no
key, no connection, too slow) is said by the voice here, and Live is left alone for REST_S so that the voice doesn't go
back and forth. Lines of at most KEEP_CHARS are kept in memory. The waveform's outline and the warm-up use `here`: they
send nothing."""

from __future__ import annotations

import asyncio
import base64
import difflib
import threading
import time
from collections import OrderedDict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.modules.voice.live import Live

RATE = 24000
IDLE_S = 90.0  # a reading session unused this long is opened afresh (Google closes a silent one at 120 s)
LINES_MAX = 20  # and after this many lines: it's to read, not to follow a talk
WAIT_S = 8.0  # a line's sound is waited for this long, and longer for a long line
PER_CHAR_S = 0.05
REST_S = 60.0  # after a failure the voice here speaks for this long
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


class LiveVoice:
    """A speech engine (synth, rate, name), as Kokoro and Piper are."""

    def __init__(self, reader: Reader, here):
        self.reader, self.here = reader, here
        self.name = "live"  # whose sound the last piece was: pauses and the next rung go by it

    @property
    def rate(self):
        return getattr(self.here, "rate", None)

    @rate.setter
    def rate(self, value) -> None:
        self.here.rate = value

    def synth(self, text: str) -> tuple[bytes, int]:
        pcm = self.reader.read(text)
        if pcm:
            self.name = "live"
            return pcm, RATE
        self.name = getattr(self.here, "name", "")
        return self.here.synth(text)


class Reader:
    def __init__(self, live: Live):
        self.live, self.v = live, live.v
        self.lock = threading.Lock()
        self.ws = None
        self.used_at = 0.0
        self.lines = 0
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

    def read(self, text: str) -> bytes | None:
        """The line's sound, or None: the voice here says it."""
        line = " ".join((text or "").split())
        if not line or not self.on():
            return None
        with self.lock:
            k = (*self.key(), line)
            if k in self.kept:
                self.kept.move_to_end(k)
                return self.kept[k]
            pcm = None
            try:
                try:
                    pcm = self._line(line)
                except Misread:
                    self.close()
                    pcm = self._line(line)
            except Exception as e:
                self.close()
                self.rest_until = time.monotonic() + REST_S
                self.live._event("reading", fallback=True, code=type(e).__name__)
                return None
            if len(line) <= KEEP_CHARS:
                self.kept[k] = pcm
                while len(self.kept) > KEEP:
                    self.kept.popitem(last=False)
            return pcm

    def _line(self, line: str) -> bytes:
        wait = WAIT_S + PER_CHAR_S * len(line)
        for fresh in (False, True):  # a session kept from before may have gone: once more on a new one
            kept = self._open()
            try:
                pcm, said = self.live._call(_read(self.ws, line, wait), wait + 1)
                break
            except Exception:
                self.close()
                if fresh or not kept:
                    raise
        self.used_at = time.monotonic()
        self.lines += 1
        if not pcm:
            raise ValueError("no sound")
        if not alike(line, said):
            raise Misread
        return pcm

    def _open(self) -> bool:
        """A session to read on. True: one kept from before."""
        if self.ws is not None and self.lines < LINES_MAX and time.monotonic() - self.used_at < IDLE_S:
            return True
        self.close()
        from kurooto.modules.voice.live import KEY, Failed

        calls = self.live.app.modules.get("calls")
        key = self.live.app.secrets.get(KEY)
        err: Exception = Failed("connect")
        for model in self.live.models(calls):
            ws, bad = self.live._try(key, self.setup(calls, model))
            if bad is None:
                self.ws, self.lines, self.used_at = ws, 0, time.monotonic()
                return False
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
        from kurooto.modules.voice.live import _close

        ws, self.ws = self.ws, None
        loop = self.live.loop
        if ws is not None and loop is not None and not loop.is_closed():
            asyncio.run_coroutine_threadsafe(_close(ws), loop)


async def _read(ws, line: str, wait: float) -> tuple[bytes, str]:
    from kurooto.modules.voice.live import _note, _parse

    out, said = bytearray(), []
    async with asyncio.timeout(wait):
        await _note(ws, line)
        while True:
            sc = _parse(await ws.recv()).get("serverContent")
            if not isinstance(sc, dict):
                continue
            for p in (sc.get("modelTurn") or {}).get("parts") or []:
                data = (p.get("inlineData") or {}).get("data") if isinstance(p, dict) else None
                if data:
                    out += base64.b64decode(data)
            t = (sc.get("outputTranscription") or {}).get("text")
            if t:
                said.append(str(t))
            if sc.get("interrupted"):
                raise ValueError("interrupted")
            if sc.get("turnComplete"):
                return bytes(out), "".join(said)
