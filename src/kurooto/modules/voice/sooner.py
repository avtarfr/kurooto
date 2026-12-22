"""Sooner (voice.listen.live_early, 0.15.0, off): your turn goes to Gemini Live while you're still saying it.

Before, the whole turn was sent once you had stopped, its words were written out and the gate had judged them. Google
then had to take all of it in before it could answer. Measured on 2026-12-23 with made-up lines of 2 to 5 seconds: its
first sound came 1.5 to 1.7 s after a turn sent whole, and 0.8 s after one it had been listening to.

How a stretch of speech goes:

    you start      its sound is kept here (memory). Nothing is sent
    a second in    Voice ID checks it (at your first pause for something shorter). Yours: Live gets it from the start,
                   and then each frame as you say it. Not clearly yours: nothing, and it's checked again a bit later
    you pause      after 0.2 s of quiet Live is told you've stopped, and begins its answer. You go on: it's told that
                   too, drops what it had begun, and all of it up to the end of what you say next is thrown away here
    you stopped    the listener is sure (0.35 to 0.7 s of quiet). Google's own writing-out came 0.1 s after the pause,
                   so the words are there already for the listener and the gate (fast.Early.heard); Whisper's stay the
                   second opinion before anything is judged not said to Kurooto (Voice._hear)
    the gate       said to Kurooto: the answer is played (Live.turn takes it). Not to it, or answered another way: the
                   answer is thrown away unheard, and that session is closed, so no later talk knows of it

Measured the same way (the pause sent as the end, 2026-12-23): Google's words 0.09 s and its first sound 0.13 to 0.4 s
after it, on gemini-4-live.

Only while it's likely meant for Kurooto: a conversation is open, or your face is looking at it and talking; never with
several people talking, never a voice that isn't yours, never the guest session. A tool Live asks for waits until the
gate said yes (Session.hold), so a turn that wasn't for Kurooto does nothing. Without live_everyone your face must be
looking, as for any Live turn.

The listener's thread calls begin, frame, pause, end and cancel; none of them waits."""

from __future__ import annotations

import array
import asyncio
import base64
import json
import queue
import threading
import time
from typing import TYPE_CHECKING

from kurooto.core import nearby

if TYPE_CHECKING:
    from kurooto.modules.voice.live import Live, Session

FRAME_S = 512 / 16000
CHECK_S = 0.9  # this much speech before the first look at whose voice it is
SHORT_S = 0.35  # at a pause, this much is enough
AGAIN_S = 0.8  # not sure: looked at again after this much more
TRIES = 4
GO_ON = 4  # frames of speech after a pause (0.13 s) before it counts as going on: a breath or a click doesn't
FIRST_S = 2.0  # no sound from Live this long after the gate said yes: the turn is sent whole after all
WAIT_S = 20.0  # an answer nobody took (its turn never got to the gate) is thrown away after this long


class Stretch:
    def __init__(self, pre: bytes):
        self.buf, self.flags = bytearray(pre), bytearray(len(pre) // 1024)
        self.speech = 0.0
        self.next, self.tries, self.checking = CHECK_S, 0, False
        self.gain = 1.0
        self.sess: Session | None = None  # set: it's being sent
        self.sent = 0  # bytes of buf handed to the sender
        self.mark: int | None = None  # at a pause: the bytes up to the last speech (fast.Early's own mark)
        self.told = False  # Live was told you stopped (at the pause); you may still go on
        self.more = 0  # frames of speech since then
        self.words: list[str] = []  # Google's own writing-out of it
        self.over = False  # all of it, up to the pause
        self.ended = self.gone = False
        self.at = time.monotonic()
        self.end_at = 0.0
        self.q: queue.Queue = queue.Queue()
        self.lock = threading.Lock()


class Sooner:
    def __init__(self, live: Live):
        self.live, self.v = live, live.v
        self.now: Stretch | None = None  # being said
        self.waits: Stretch | None = None  # said and sent; the gate hasn't decided
        self.used = self.dropped = 0

    def may(self) -> bool:
        """Could a turn starting now go early at all?"""
        v, live = self.v, self.live
        if not v.setting("listen.live_early") or not live.on() or not v.setting("speak.on") or v.portal_cut():
            return False
        if self.waits is not None or live.resting() or not v.voiceid.on() or v.voiceid.conversation() or v._once:
            return False
        return True

    def meant(self) -> bool:
        """Is it likely said to Kurooto: a conversation open, or your face looking at it and talking?"""
        looking, talking = nearby.owner_attending(self.live.app, (self.v._stretch_at or time.monotonic()) - 1.0)
        if looking and talking:
            return True
        return bool(self.v.portal.open and self.live.everyone())

    # ------------------------------------------------------------------------------- from the listener's thread
    def begin(self, pre: bytes) -> None:
        self.now = None
        try:
            if self.may():
                self.now = Stretch(pre)
        except Exception as e:
            self._failed(e)

    def frame(self, frame: bytes, speech: bool, quiet: bool = False) -> None:
        s = self.now
        if s is None:
            return
        with s.lock:
            s.buf += frame
            s.flags.append(1 if speech else 0)
            if speech:
                s.speech += FRAME_S
            if not quiet:
                s.mark = None
            if speech and s.told:
                s.more += 1
        if s.sess is not None:
            self._push(s)
        elif s.speech >= s.next:
            self._look(s)

    def pause(self, spoke: int) -> None:
        """A first short quiet after your last speech (at byte `spoke`): as good as the end, until you go on."""
        s = self.now
        if s is None:
            return
        with s.lock:
            s.mark, s.more = spoke, 0
        if s.sess is not None:
            self._push(s, last=True)
        elif s.speech >= SHORT_S:
            self._look(s)

    def known(self, spoke: int) -> None:
        """(after fast.Early began on that pause) Google's words may be in already."""
        s = self.now
        if s is not None and s.told and s.over:
            self.v.early.heard(spoke, _joined(s.words))

    def end(self) -> None:
        """The stretch is over (its sound goes to hear() next): Live may answer."""
        s, self.now = self.now, None
        if s is None:
            return
        with s.lock:
            s.ended = True
            if s.sess is None:
                return  # whose voice it was wasn't clear in time: the usual way
            self.waits, s.end_at = s, s.end_at or time.monotonic()
        self._push(s, last=True)

    def cancel(self) -> None:
        """The listener let the stretch go (Kurooto began to speak, it was stopped)."""
        s, self.now = self.now, None
        if s is not None:
            self._drop(s, "cut")

    # ------------------------------------------------------------------------------------------ whose voice
    def _look(self, s: Stretch) -> None:
        if s.checking or s.tries >= TRIES:
            return
        s.checking, s.tries, s.next = True, s.tries + 1, s.speech + AGAIN_S
        threading.Thread(target=self._check, args=(s,), name="voice-sooner", daemon=True).start()

    def _check(self, s: Stretch) -> None:
        try:
            with s.lock:
                pcm, flags, speech = bytes(s.buf), bytes(s.flags), s.speech
            gain = self.v._new_gain()
            if gain is not None:
                pcm = gain.level(pcm, flags)
            if self.v.blocked() or self.v.voiceid.check(pcm, speech, peek=True).decision != "owner" or not self.meant():
                return
            sess = self.live.early_session()
            if sess is None:
                return
            with s.lock:
                if s.ended or s.gone:
                    return  # too late: it goes the usual way, on that same session
                sess.hold = asyncio.Event()
                sess.q, sess.ended = s.q, False
                sess.heard = lambda text, over: self._heard(s, text, over)
                s.gain = gain.gain if gain is not None else 1.0
                s.sess = sess
            self._push(s, last=s.mark is not None)
        except Exception as e:
            self._failed(e)
        finally:
            s.checking = False

    def _heard(self, s: Stretch, text: str, over: bool) -> None:
        """(Live's reader) Google's words for it; over: all of them, up to where you stopped."""
        if text:
            s.words.append(text)
        with s.lock:
            s.over = s.over or (over and s.told)
            mark = s.mark if s.told and s.over else None
        if mark is not None and not s.gone:
            self.v.early.heard(mark, _joined(s.words))

    # ---------------------------------------------------------------------------------------------- sending
    def _push(self, s: Stretch, last: bool = False) -> None:
        with s.lock:
            sess = s.sess
            on = s.told and s.more >= GO_ON  # you went on after a pause it took for the end
            if sess is None or s.gone or (s.told and not on):
                return
            if on:
                s.over, s.more = False, 0
            data, first = bytes(s.buf[s.sent :]), s.sent == 0
            s.sent = len(s.buf)
            s.told = last
            out = []
            if on or (first and not sess.active):
                out.append({"activityStart": {}})
            data = _louder(data, s.gain)
            step = 16000 * 2 // 4  # what was said before it was clear whose voice it is goes in 250 ms pieces
            for i in range(0, len(data), step):
                b = base64.b64encode(data[i : i + step]).decode("ascii")
                out.append({"audio": {"data": b, "mimeType": "audio/pcm;rate=16000"}})
            if last:
                out.append({"activityEnd": {}})
                s.end_at = time.monotonic()
            sess.used_at = time.monotonic()
            # scheduled under the lock, so pieces go out in the order they were said
            asyncio.run_coroutine_threadsafe(self._send(s, sess, out, on, last), self.live._loop())

    async def _send(self, s: Stretch, sess: Session, out: list[dict], on: bool, last: bool) -> None:
        async with sess.order():
            if on:  # (this loop is the reader's too: nothing of the old answer slips in between)
                sess.part += 1
                sess.skip = "on"
                kept = []
                while not s.q.empty():
                    item = s.q.get_nowait()
                    if item[0] in ("in", "closed"):
                        kept.append(item)
                for item in kept:
                    s.q.put(item)
            try:
                for d in out:
                    await sess.ws.send(json.dumps({"realtimeInput": d}))
                sess.active = False
                if last and sess.skip:
                    sess.skip = "last"
            except Exception:
                sess.closed = True
                s.q.put(("closed",))

    # ------------------------------------------------------------------------------------------ the decision
    def take(self, pcm: bytes) -> Stretch | None:
        """(Live.turn) This turn was said to Kurooto: its answer, if it was sent while it was being said."""
        s = self.waits
        if s is None or len(s.buf) != len(pcm):
            return None
        self.waits = None
        if s.gone or s.sess is None or s.sess.closed or s.sess is not self.live.sess:
            self._drop(s, "lost")
            return None
        self.used += 1
        return s

    def go(self, s: Stretch) -> None:
        """Its tools may run now, and the talk's handle counts."""
        sess = s.sess
        if sess.kept_handle is not None:
            self.live._handle, sess.kept_handle = sess.kept_handle, None
        self.live._loop().call_soon_threadsafe(sess.hold.set)

    def over(self, n: int) -> None:
        """(hear) A stretch of n bytes is dealt with: an answer to it that nobody took is thrown away."""
        s = self.waits
        if s is not None and len(s.buf) == n:
            self.waits = None
            self._drop(s, "not for it")

    def tick(self) -> None:
        s = self.waits
        if s is not None and time.monotonic() - s.end_at > WAIT_S:
            self.waits = None
            self._drop(s, "nobody took it")

    def clear(self) -> None:
        self.cancel()
        s, self.waits = self.waits, None
        if s is not None:
            self._drop(s, "stopped")

    def _drop(self, s: Stretch, why: str) -> None:
        with s.lock:
            s.gone = True
            sess = s.sess
        if sess is None:
            return
        self.dropped += 1
        if self.live.sess is sess:
            self.live.sess = None
        self.live._end(sess)
        self.live._event("early dropped", why=why)

    def _failed(self, e: Exception) -> None:
        self.live.app.events.emit("voice_failed", part="live early", error=type(e).__name__[:100])


def _joined(words: list[str]) -> str:
    return " ".join(x.strip() for x in words).strip()


def _louder(pcm: bytes, g: float) -> bytes:
    if g <= 1.0:
        return pcm
    a = array.array("h")
    a.frombytes(pcm[: len(pcm) - len(pcm) % 2])
    return array.array("h", (max(-32768, min(32767, int(x * g))) for x in a)).tobytes()
