"""When may Kurooto interrupt you? Quiet hours you set ("no calls till 6"), focus time (do-not-disturb, or a calendar
event marked #focus), the night, and blockers that modules add (a class you attend, a calendar event, or only events
marked #nocall if you prefer).

The night: with the wake-up alarm set, it runs from your bedtime to the alarm (so once you're up, calls can come);
otherwise it's the fixed night hours, or nothing at all with availability.night.alarm_only on (only a night with an
alarm set holds calls: for people who set the alarm every night they want quiet).

    call_block(t)   -> (reason, until) or (None, None)
    next_callable(t)-> the earliest time a call is allowed

(0.9.0) Holds that only calls Kurooto places by itself wait for (a call you asked for, the alarm and a deadline less
than 12 hours away go on): Brain asleep (checkins.asleep_follows_brain, also part of night() for check-ins and the
rest), the phone's Do Not Disturb (notify.respect_phone_dnd), the phone moving (calls.hold_moving) and the phone in
another call (calls.phone_busy). The phone's own earlier alarm can end the night early (availability.night.phone_alarm).
Each is off by default except the phone alarm, which needs the phone's alarm sense (off by default) to do anything.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from pathlib import Path

from kurooto.core.clock import now
from kurooto.core.config import Settings, register_defaults
from kurooto.core.state import jload, jsave

register_defaults(
    "availability",
    {
        # no calls overnight unless it's an alarm; alarm_only: only from bedtime to the alarm, none without one
        # phone_alarm (0.9.0): the phone's own alarm (its alarm sense, Brain) ends the night earlier, never later
        "night": {"enabled": True, "from": "23:30", "to": "07:00", "alarm_only": False, "phone_alarm": True},
        "nocall_keyword": "#nocall",  # in a calendar event's title or description: no calls during it
        "nocall_calendar": "no call",  # every event in a calendar whose name contains this holds calls
        "focus_keyword": "#focus",  # in a calendar event: focus time (calls held, messages wait) while it runs
    },
)

ON_CALL = "you're on a call"  # the reason call_block() gives while a call is live (updates wait for it too)
NIGHT_HOURS = "it's night"  # (0.10.7) night()'s reason for the fixed night hours (not one that says you're asleep)
BRAIN_ASLEEP = "you're asleep (Brain)"  # (0.9.0) night()'s reason when Brain's sleep says so
PHONE_CALL = "you're on a phone call"  # (0.9.0) the phone app said it's in another call (calls.phone_busy)
OWN_WHY = ("calls.own", "alarm.ring", "reminders.own")  # calls you asked for: the soft holds don't apply

# a blocker returns (reason, until) for time t, or None
Blocker = Callable[[dt.datetime], "tuple[str, dt.datetime] | None"]
# the nights the wake-up alarm covers: [(bedtime, alarm), ...] as naive local times
SleepWindows = Callable[[], "list[tuple[dt.datetime, dt.datetime]]"]


class Availability:
    def __init__(self, state_dir: Path, settings: Settings):
        self.dir = Path(state_dir)
        self.settings = settings
        self.blockers: dict[str, Blocker] = {}
        self.sleep: SleepWindows | None = None  # set by the alarm while it's on
        self.app = None  # (0.9.0) set by the App: Brain's sleep and the phone's senses, for the soft holds

    # quiet: "no calls until X" (messages still come)
    def quiet_until(self, t: dt.datetime | None = None) -> dt.datetime | None:
        return self._until("quiet.json", t)

    def set_quiet(self, until: dt.datetime | None, reason: str = "you asked") -> None:
        self._set("quiet.json", until, reason=reason)

    # focus: do-not-disturb; non-urgent messages wait in a queue until it ends
    def focus_until(self, t: dt.datetime | None = None) -> dt.datetime | None:
        ends = [u for u in [self._until("focus.json", t)] if u]
        for name, b in self.blockers.items():
            if name.startswith("focus:"):
                r = b(t or now())
                if r:
                    ends.append(r[1])
        return max(ends) if ends else None

    def set_focus(self, until: dt.datetime | None) -> None:
        self._set("focus.json", until)

    # on a call: Phone calls keeps this a minute or two ahead while a call is live, so nothing else rings meanwhile
    def on_call_until(self, t: dt.datetime | None = None) -> dt.datetime | None:
        return self._until("oncall.json", t)

    def set_on_call(self, until: dt.datetime | None) -> None:
        self._set("oncall.json", until)

    # (0.9.0) the phone app is in another call (a WhatsApp or Meet call): kept apart from Kurooto's own calls, so only
    # what's switched on (calls.phone_busy, voice.listen.phone_call) waits for it
    def phone_busy_until(self, t: dt.datetime | None = None) -> dt.datetime | None:
        return self._until("phone-busy.json", t)

    def set_phone_busy(self, until: dt.datetime | None) -> None:
        self._set("phone-busy.json", until)

    def night(self, t: dt.datetime, brain: bool = True) -> tuple[str, dt.datetime] | None:
        n = self.settings.get("availability.night") or {}
        if not n.get("enabled"):
            return None
        b = self._brain_asleep(t) if brain else None
        if b:
            return b
        windows = self._sleep_windows()
        for bed, alarm in windows:
            if bed <= t < alarm:
                early = self._phone_end(bed, alarm, t)
                if early is False:
                    return None  # the phone's own alarm has rung: you're up
                return "you're asleep (alarm set)", early or alarm
        if n.get("alarm_only"):
            return None  # no alarm set for this time: no night hours either
        start, end = dt.time.fromisoformat(n["from"]), dt.time.fromisoformat(n["to"])
        tt = t.time()
        inside = (start <= tt or tt < end) if start > end else (start <= tt < end)
        if not inside:
            return None
        day = t.date() if tt < end else t.date() + dt.timedelta(days=1)
        until = dt.datetime.combine(day, end)
        began = dt.datetime.combine(day - dt.timedelta(days=1) if start > end else day, start)
        if any(bed < until and began < alarm for bed, alarm in windows):
            return None  # the alarm sets this night's hours instead: from bedtime until it rings
        early = self._phone_end(began, until, t)
        if early is False:
            return None  # the phone's own alarm has rung: the night is over
        return NIGHT_HOURS, early or until

    def _phone_end(self, began: dt.datetime, until: dt.datetime, t: dt.datetime):
        """(0.9.0, availability.night.phone_alarm) The phone's own alarm inside this night: when it ends instead (only
        ever earlier); False once it has rung; None when there's none or the switch is off."""
        if self.app is None or not (self.settings.get("availability.night") or {}).get("phone_alarm"):
            return None
        try:
            from kurooto.mind.senses import phone

            at = phone.next_alarm(self.app)
        except Exception:
            return None
        if at is None:
            return None
        a = dt.datetime.fromtimestamp(at).replace(microsecond=0)
        if not began < a < until:
            return None
        return False if t >= a else a

    def _brain_asleep(self, t: dt.datetime) -> tuple[str, dt.datetime] | None:
        """(0.9.0, checkins.asleep_follows_brain) Brain says you're asleep (its sleep, which follows the phone, Face
        presence and the bedside): until its window ends."""
        if self.app is None or not self.settings.get("checkins.asleep_follows_brain"):
            return None
        try:
            from kurooto.mind import sleep

            if sleep.state(self.app, t) != "asleep":
                return None
            w = sleep.window(self.app, t)
        except Exception:
            return None
        return (BRAIN_ASLEEP, w[1]) if w and w[1] > t else None

    def soft_block(self, t: dt.datetime) -> tuple[str, dt.datetime] | None:
        """(0.9.0) What holds only a call Kurooto places by itself: the phone's Do Not Disturb, the phone moving, the
        phone in another call. Rechecked every 10 minutes while it lasts."""
        s, app = self.settings, self.app
        busy = self.phone_busy_until(t) if s.get("calls.phone_busy") else None
        if busy:
            return PHONE_CALL, busy
        if app is None:
            return None
        try:
            from kurooto.mind.senses import phone

            again = t + dt.timedelta(minutes=10)
            if s.get("notify.respect_phone_dnd") and phone.dnd_on(app):
                return "your phone is on Do Not Disturb", again
            if s.get("calls.hold_moving") and phone.moving(app):
                return f"you're on the move ({phone.moving(app)})", again
        except Exception:
            return None
        return None

    @staticmethod
    def own_call(why: str | None, due: str | None = None) -> bool:
        """A call the soft holds let through: one you asked for, the alarm, or a deadline less than 12 hours away."""
        if why in OWN_WHY:
            return True
        try:
            d = dt.datetime.fromisoformat(str(due)).replace(tzinfo=None) if due else None
        except ValueError:
            return False
        return d is not None and d - now() < dt.timedelta(hours=12)

    def _sleep_windows(self) -> list[tuple[dt.datetime, dt.datetime]]:
        if self.sleep is None:
            return []
        try:
            return [(a, b) for a, b in self.sleep() or [] if a < b]
        except Exception:
            return []

    def call_block(
        self, t: dt.datetime | None = None, why: str | None = None, due: str | None = None, ignore: tuple = ()
    ) -> tuple[str | None, dt.datetime | None]:
        """why/due (0.9.0): the call's reason and a deadline's due time; a call you asked for (own_call) isn't held by
        the soft holds (Brain asleep, the phone's Do Not Disturb, moving or in another call). ignore: night reasons to
        look past (NIGHT_HOURS, for a check-in you set inside the night hours); everything else still holds."""
        t = t or now()
        own = self.own_call(why, due)
        c = self.on_call_until(t)
        if c:
            return ON_CALL, c
        q = self.quiet_until(t)
        if q:
            return "you asked for no calls", q
        f = self.focus_until(t)
        if f:
            return "focus", f
        n = self.night(t, brain=not own)
        if n and n[0] not in ignore:
            return n
        for name, b in sorted(self.blockers.items()):
            if name.startswith("focus:"):
                continue
            r = b(t)
            if r:
                return r
        soft = None if own else self.soft_block(t)
        if soft:
            return soft
        return None, None

    def next_callable(
        self,
        t: dt.datetime | None = None,
        limit: int = 24,
        why: str | None = None,
        due: str | None = None,
        ignore: tuple = (),
    ) -> tuple[dt.datetime, str | None]:
        """The earliest time at or after t when a call is allowed (follows chained blocks)."""
        t = t or now()
        for _ in range(limit):
            reason, until = self.call_block(t, why=why, due=due, ignore=ignore)
            if not reason:
                return t, None
            t = until + dt.timedelta(minutes=1)
        return t, "too many blocks in a row"

    # gates for the scheduler: when to postpone a job to
    def quiet_gate(self, at_utc: dt.datetime) -> dt.datetime | None:
        """respect="quiet": a message job (a check-in, a quiz, the morning list) waits out focus time, like the
        messages focus holds; "no calls until X" (quiet_until) lets messages through, so it doesn't hold them."""
        t = at_utc.astimezone().replace(tzinfo=None)
        f = self.focus_until(t)
        return f.astimezone() if f else None

    def call_gate(self, at_utc: dt.datetime) -> dt.datetime | None:
        t = at_utc.astimezone().replace(tzinfo=None)
        when, _ = self.next_callable(t)
        return None if when <= t else when.astimezone()

    def _until(self, name: str, t: dt.datetime | None) -> dt.datetime | None:
        t = t or now()
        try:
            u = dt.datetime.fromisoformat((jload(self.dir / name, {}) or {})["until"])
        except (KeyError, ValueError, TypeError):
            return None
        return u if u > t else None

    def _set(self, name: str, until: dt.datetime | None, **extra) -> None:
        if until is None:
            (self.dir / name).unlink(missing_ok=True)
        else:
            jsave(self.dir / name, {"until": until.replace(microsecond=0).isoformat(), **extra})
