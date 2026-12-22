"""(0.10.8) Without Telegram the call line is the only way from Kurooto to your phone, so when it's down, it says so:
one desktop notice and a banner on the dashboard after calls.line_warn_min minutes, one line when it's back with how
many messages that waited went out, and an alarm or a call that can't go through the line also pops up and rings on
this computer (calls.line_down_ring). Nothing here leaves the computer."""

from __future__ import annotations

import os
import struct
import sys
import threading
import time
from math import pi, sin

# the connector looks about every minute while the line is down; a longer gap means it was stopped (paused)
STALE_S = 180
RING_S = 20  # how long this computer rings
WHY = "calls.line_down"


class Outage:
    def __init__(self, calls):
        self.calls, self.app = calls, calls.app
        self.since: tuple[float, float] | None = None  # down since: (monotonic, so sleep doesn't count; the clock)
        self.seen = 0.0  # the watch's last look (monotonic)
        self.told = False
        self._ringing = threading.Lock()

    def watch(self) -> None:
        """After each try to reach the line (connector.py, at most about a minute apart): how long it's been down,
        and the one notice when that's long enough."""
        minutes = float(self.calls.setting("line_warn_min") or 0)
        if not self.calls.worker_url() or self.calls.connector.ws is not None:
            if not self.told:  # once told, back() ends it: it counts what goes out
                self.since = None
            return
        if minutes <= 0 or self.app.power.current == "paused" or self.app.restart_requested:
            if not self.told:
                self.since = None
            return
        t = time.monotonic()
        if self.since is None or (not self.told and t - self.seen > STALE_S):
            self.since = (t, time.time())
        self.seen = t
        if not self.told and t - self.since[0] >= minutes * 60:
            self.told = True
            self.app.events.emit("line_down", minutes=round((t - self.since[0]) / 60))
            self.app.notify(self.notice(), kind="info", title="Phone line down", local=True, urgent=True, why=WHY)

    def notice(self) -> str | None:
        """The banner's words while you've been told it's down, else None."""
        if not self.told or self.since is None:
            return None
        at = time.strftime("%H:%M", time.localtime(self.since[1]))
        return (
            f"Your phone can't be reached: the call line is down since {at}. Messages wait and go out when it's back."
        )

    def back(self, sent: int) -> None:
        """The line is connected again and `sent` waiting messages just went to it (calls state_message)."""
        told, self.told, self.since = self.told, False, None
        if not told:
            return
        line = "Your phone can be reached again."
        if sent:
            line += f" {sent} message{'s' if sent != 1 else ''} that waited went out."
        self.app.events.emit("line_back", sent=sent)
        self.app.notify(line, kind="info", title="Phone line back", local=True, urgent=True, why=WHY)

    def ring_here(self, reason: str, alarm: bool) -> None:
        """An alarm or a call while the line is down: a pop-up and a ring on this computer too."""
        if not self.calls.setting("line_down_ring"):
            return
        self.app.notify(
            f"{reason}\nThe call line is down, so your phone may not get this.",
            kind="call",
            title="Wake-up call" if alarm else "Call",
            local=True,
            urgent=True,
            why=WHY,
        )
        if self._ringing.acquire(blocking=False):  # one ring at a time
            threading.Thread(target=self._sound, args=(play,), name="ring-here", daemon=True).start()

    def _sound(self, ring) -> None:
        try:
            ring(self.app)
        finally:
            self._ringing.release()


def tone(sr: int = 16000) -> bytes:
    """Two beeps and a pause (16-bit mono), about 1.2 s."""
    out = bytearray()
    for on, secs in ((True, 0.3), (False, 0.1), (True, 0.3), (False, 0.5)):
        n = int(sr * secs)
        for i in range(n):
            fade = min(1.0, i / (0.01 * sr), (n - i) / (0.01 * sr))  # no click at either end
            out += struct.pack("<h", int(0.5 * fade * sin(2 * pi * 880 * i / sr) * 32767) if on else 0)
    return bytes(out)


def play(app) -> None:
    """Ring on this computer's speakers for RING_S. Silent when there's nothing to play with."""
    if os.environ.get("KUROOTO_NO_DESKTOP"):  # a developer's scratch run
        return
    try:
        from kurooto.modules.voice.audio import Player

        player = Player(str(app.settings.get("voice.audio.backend") or "auto"))
        if not player.how:
            app.events.emit("line_ring_failed", error="nothing to play sound with")
            return
        pcm, end = tone(), time.monotonic() + RING_S
        while time.monotonic() < end:
            player.play(pcm, 16000)
    except Exception as e:  # the pop-up still shows
        app.events.emit("line_ring_failed", error=f"{type(e).__name__} on {sys.platform}"[:100])
