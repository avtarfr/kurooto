"""What Kurooto says aloud, on screen while it's said (voice.captions.on, 0.16.1): two lines that fill word by word.

Whoever speaks hands over each piece of sound with where its words end (Speaker.say_piece for a voice made here, where
the words are known; Live._play for Gemini Live, whose transcript is laid over the sound received so far). A clock here
walks through them as they play and publishes a change at most every TICK_S:

    {"t": "voice", "kind": "voice_caption", "on": true, "lines": ["the line before", "the one being"]}

and {"on": false, "lines": []} a moment after the end. The dashboard (every page) and the terminal draw it. With
voice.captions.desktop it's also one notification on this computer's desktop, replaced as it speaks and never kept.

Only what is said aloud here, and only on this computer's own screens: nothing is stored, logged or sent."""

from __future__ import annotations

import collections
import threading
import time
from typing import TYPE_CHECKING

from kurooto.core import desktop

if TYPE_CHECKING:
    from kurooto.modules.voice import Voice

WIDTH = 46  # characters in a line, at most
TICK_S = 0.1
LINGER_S = 1.8  # the last words stay this long
DESKTOP_S = 0.3  # the notification changes at most this often


def lines(text: str, upto: int, width: int = WIDTH) -> list[str]:
    """The last two lines of what's been said up to character `upto` (the word there is whole). The breaks are counted
    from the start of the answer, so a word never jumps to another line once it's shown."""
    out, cur, at = [], "", 0
    for word in text.split():
        at = text.index(word, at)
        if at >= upto:
            break
        at += len(word)
        if cur and len(cur) + 1 + len(word) > width:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        out.append(cur)
    return out[-2:]


class Captions:
    def __init__(self, v: Voice, clock=time.monotonic):
        self.v, self.clock = v, clock
        self.lock = threading.Lock()
        self.text = ""
        self._spans: collections.deque[tuple[float, float, int, int]] = collections.deque()  # from, to, chars
        self._at = 0  # characters said
        self._piece_at = 0  # where the last piece's words begin (a piece said again starts there)
        self._over = True
        self._shown: list[str] = []
        self._thread: threading.Thread | None = None
        self._note = ""  # the desktop notification's id, to replace it
        self._note_at, self._note_text = 0.0, ""

    def on(self) -> bool:
        return bool(self.v.setting("captions.on"))

    # ------------------------------------------------------------------------------------ whoever speaks
    def piece(self, text: str, secs: float, lead: float = 0.0, again: bool = False) -> None:
        """These words sound for `secs`, in `lead` seconds. again: the piece that was cut, from its start."""
        if not self.on() or not text.strip():
            return
        with self.lock:
            self._begin()
            if again:
                self.text = self.text[: self._piece_at]
                self._at = min(self._at, len(self.text))
            else:
                self._piece_at = len(self.text)
            self.text += (" " if self.text else "") + " ".join(text.split())
            self._span(len(self.text), secs, lead)

    def words(self, text: str, upto: int, secs: float, lead: float = 0.0) -> None:
        """(Gemini Live) The transcript so far, and how far into it the sound handed over now gets."""
        if not self.on() or not text.strip():
            return
        with self.lock:
            self._begin()
            self.text = text
            self._span(upto, secs, lead)

    def cut(self) -> None:
        """Quiet now: what wasn't said isn't shown."""
        with self.lock:
            now = self.clock()
            self._at = self._where(now)
            self._spans.clear()

    def end(self) -> None:
        """The answer is over."""
        with self.lock:
            self._over = True

    # ------------------------------------------------------------------------------------------ the clock
    def _begin(self) -> None:
        if self._over:
            self.text, self._at, self._piece_at, self._over = "", 0, 0, False
            self._spans.clear()
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, name="voice-captions", daemon=True)
            self._thread.start()

    def _span(self, upto: int, secs: float, lead: float) -> None:
        a = self._spans[-1][3] if self._spans else self._at
        t = self.clock() + max(0.0, lead)
        self._spans.append((t, t + max(0.01, secs), a, max(a, min(upto, len(self.text)))))

    def _where(self, now: float) -> int:
        while self._spans:
            t0, t1, a, b = self._spans[0]
            if now < t1:
                return max(self._at, a + int((b - a) * (now - t0) / (t1 - t0))) if now > t0 else self._at
            self._at = max(self._at, b)
            self._spans.popleft()
        return self._at

    def step(self) -> bool:
        """One look at the clock: publishes what changed. False once the answer is over and said."""
        with self.lock:
            now = self.clock()
            at, text, over = self._where(now), self.text, self._over and not self._spans
        got = lines(text, at)
        if got and got != self._shown:
            self._shown = got
            self.v.publish("voice_caption", on=True, lines=got)
        if got:
            self._desktop(got, now, over)
        return not over

    def _run(self) -> None:
        gone = 0.0
        while True:
            going = self.step()
            if going:
                gone = 0.0
            elif not gone:
                gone = self.clock() + LINGER_S
            elif self.clock() >= gone:
                with self.lock:
                    if not self._over:
                        continue  # it began to speak again just now
                    self._shown, self._thread = [], None
                self.v.publish("voice_caption", on=False, lines=[])
                return
            time.sleep(TICK_S)

    # ------------------------------------------------------------------------- the desktop's notification
    def _desktop(self, got: list[str], now: float, last: bool) -> None:
        text = "\n".join(got)
        if text == self._note_text or (now - self._note_at < DESKTOP_S and not last):
            return
        if self.v.setting("captions.desktop"):
            self._note_at, self._note_text = now, text
            self._note = desktop.caption(self.v.app.name, text, self._note)
