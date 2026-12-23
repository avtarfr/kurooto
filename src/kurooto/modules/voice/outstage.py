"""One output stage for every sound Kurooto plays (0.9.2, a fix): the voice made here (Kokoro or Piper), the "heard
you" sound, Gemini Live's answers, on this computer's speakers or an add-on's output (the Body phone). Speaker._play
runs each piece through process() before anything hears it, so the echo the barge-in expects is the sound as played.

1. Levelling: a piece's loudness (RMS over its sounding samples) is moved half way towards LEVEL_DB, at most
   STEP_DB either way (a move under CLOSE_DB isn't made), so Kokoro, Piper and Live stand at about the same level. A
   piece quieter than FLOOR_DB (a soft cue such as the tone, or a quiet tail) is left as it is. (0.16.3) Over the answer
   so far, and moving slowly from piece to piece (Stage): one Stage an answer.
2. The room's gain: night mode's voice.room_modes.night_db (room.py); 0 otherwise.
3. A limiter at CEILING_DB (-3 dBFS): blocks of BLOCK samples, the gain each block needs taken one block early (so it
   is down before the peak), let back up over RELEASE_S, followed sample by sample; then a hard stop at the ceiling,
   so nothing it plays clips.

16-bit mono PCM in and out, the same length. NumPy when it's there (Voice's parts bring it), else plain Python."""

from __future__ import annotations

import array
import math
import sys

LEVEL_DB = -20.0  # the level speech is moved towards (RMS, dBFS)
FLOOR_DB = -28.0  # quieter than this: left as it is
STEP_DB = 6.0  # at most this much up or down
CLOSE_DB = 0.5  # a move smaller than this isn't made (the piece is left as it is)
CEILING_DB = -3.0  # the limiter's ceiling (peak, dBFS)
SOUNDING = 64  # a sample this far from zero counts as sounding (for the RMS)
BLOCK = 64  # the limiter's block (samples)
RELEASE_S = 0.08  # the limiter lets go over this long
SLEW_DB = 6.0  # (0.16.3) within an answer the gain moves at most this much a second
FULL = 32768.0
CEIL = FULL * 10 ** (CEILING_DB / 20)


def _np():
    try:
        import numpy

        return numpy
    except ImportError:
        return None


def level_db(rms: float) -> float:
    return 20 * math.log10(max(rms, 1e-9) / FULL)


def levelling_db(rms: float) -> float:
    """The levelling's gain (dB) for a piece of this loudness: 0 for one under FLOOR_DB."""
    if rms <= 0:
        return 0.0
    now = level_db(rms)
    if now < FLOOR_DB:
        return 0.0
    db = max(-STEP_DB, min(STEP_DB, (LEVEL_DB - now) / 2))
    return 0.0 if abs(db) < CLOSE_DB else db


def _release(g: list[float], sr: int, cur: float = 1.0) -> list[float]:
    """Instant down, back up by at most `step` a block (RELEASE_S from the deepest cut to none), from `cur`."""
    step = BLOCK / max(1.0, RELEASE_S * sr)
    out = []
    for v in g:
        cur = v if v < cur else min(v, cur + step)
        out.append(cur)
    return out


def process(pcm: bytes, sr: int, gain_db: float = 0.0) -> bytes:
    """One piece by itself through the stage. Odd lengths keep their last byte; empty stays empty."""
    return Stage().process(pcm, sr, gain_db)


class Stage:
    """(0.16.3, a fix) The stage for one answer, a piece at a time. Each piece was levelled by itself: with Gemini
    Live's pieces of 0.3 s that was a jump of up to 6 dB at every joint, heard as crackling. The loudness is now the
    answer's so far, the gain moves from where the last piece left it by at most SLEW_DB a second, and the limiter lets
    go across the joint. The first piece comes out as process() makes it."""

    def __init__(self):
        self._sum, self._n = 0.0, 0  # the answer's sounding samples so far: their squares, how many
        self._db: float | None = None  # the gain the last piece ended with
        self._held: float | None = None  # and what the limiter let through then

    def process(self, pcm: bytes, sr: int, gain_db: float = 0.0) -> bytes:
        if len(pcm) < 2:
            return pcm
        tail = pcm[-1:] if len(pcm) % 2 else b""
        body = pcm[: len(pcm) - len(tail)]
        np = _np()
        out = self._with_numpy(np, body, sr, gain_db) if np is not None else self._plain(body, sr, gain_db)
        return out + tail

    def _gain(self, squares: float, count: int, n: int, sr: int, gain_db: float) -> tuple[float, float, int]:
        """(the gain this piece starts with, the one it ends with, over how many samples it gets there)."""
        self._sum += squares
        self._n += count
        want = levelling_db(math.sqrt(self._sum / self._n) if self._n else 0.0) + gain_db
        was = want if self._db is None else self._db
        most = SLEW_DB * n / max(1, sr)
        end = max(was - most, min(was + most, want))
        self._db = end
        return was, end, max(1, min(n, math.ceil(abs(end - was) / SLEW_DB * sr)))

    def _with_numpy(self, np, body: bytes, sr: int, gain_db: float) -> bytes:
        x = np.frombuffer(body, dtype="<i2").astype(np.float64)
        loud = np.abs(x) >= SOUNDING
        n = x.size
        a, b, over = self._gain(float(np.sum(x[loud] ** 2)), int(loud.sum()), n, sr, gain_db)
        peak = float(np.max(np.abs(x))) if n else 0.0
        if a == b == 0.0 and peak <= CEIL and self._held in (None, 1.0):
            self._held = 1.0
            return body  # nothing to do: the very same bytes
        x *= 10 ** (b / 20) if a == b else 10 ** (np.interp(np.arange(n), (0, over), (a, b)) / 20)
        nb = (n + BLOCK - 1) // BLOCK
        padded = np.zeros(nb * BLOCK)
        padded[:n] = np.abs(x)
        peaks = padded.reshape(nb, BLOCK).max(axis=1)
        need = np.minimum(1.0, CEIL / np.maximum(peaks, 1e-9))
        early = np.minimum(need, np.append(need[1:], 1.0))  # down one block before the peak
        g = _release(early.tolist(), sr, 1.0 if self._held is None else self._held)
        at = np.arange(nb) * BLOCK + BLOCK / 2
        if self._held is not None:  # from where the last piece ended
            at, g = np.append(-BLOCK / 2, at), [self._held, *g]
        self._held = float(g[-1])
        gains = np.interp(np.arange(n), at, np.asarray(g))
        y = np.clip(x * np.minimum(gains, early.repeat(BLOCK)[:n]), -CEIL, CEIL)
        return np.round(y).astype("<i2").tobytes()

    def _plain(self, body: bytes, sr: int, gain_db: float) -> bytes:
        a = array.array("h")
        a.frombytes(body)
        if sys.byteorder != "little":
            a.byteswap()
        n = len(a)
        tot, cnt, peak = 0.0, 0, 0
        for s in a:
            m = -s if s < 0 else s
            if m > peak:
                peak = m
            if m >= SOUNDING:
                tot += s * s
                cnt += 1
        start, end, over = self._gain(tot, cnt, n, sr, gain_db)
        if start == end == 0.0 and peak <= CEIL and self._held in (None, 1.0):
            self._held = 1.0
            return body
        k = [10 ** (end / 20)] if start == end else [
            10 ** ((start + (end - start) * min(1.0, i / over)) / 20) for i in range(n)
        ]  # fmt: skip
        x = [s * k[0] for s in a] if len(k) == 1 else [s * k[i] for i, s in enumerate(a)]
        nb = (n + BLOCK - 1) // BLOCK
        need = []
        for b in range(nb):
            p = max((abs(v) for v in x[b * BLOCK : (b + 1) * BLOCK]), default=0)
            need.append(min(1.0, CEIL / p) if p > 0 else 1.0)
        early = [min(need[b], need[b + 1] if b + 1 < nb else 1.0) for b in range(nb)]
        held, g = self._held, _release(early, sr, 1.0 if self._held is None else self._held)
        self._held = g[-1]
        out = array.array("h", bytes(2 * n))
        for i in range(n):
            pos = (i - BLOCK / 2) / BLOCK  # between the centres of blocks j and j + 1
            j = math.floor(pos)
            if j < 0:
                gi = g[0] if held is None else held + (g[0] - held) * (pos + 1)
            elif j >= nb - 1:
                gi = g[nb - 1]
            else:
                gi = g[j] + (g[j + 1] - g[j]) * (pos - j)
            y = x[i] * min(gi, early[i // BLOCK])
            out[i] = int(round(CEIL if y > CEIL else (-CEIL if y < -CEIL else y)))
        if sys.byteorder != "little":
            out.byteswap()
        return out.tobytes()
