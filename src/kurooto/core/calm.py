"""Calm by default: every message Kurooto sends you on its own says why it came, and there's a daily limit.

Each such message carries a reason (which feature sent it and what for), the setting that controls it, and what it's
about (the deadline, class or project). On Telegram it gets two buttons:
    Why?          which feature, which setting (and its value now), and what it was about, from what was recorded
                  when it was sent; "No reason recorded" when whatever sent it didn't say (an add-on, a script)
    Less of this  Stop / Fewer / Another time, each changing one setting (the feature's own where it has one), with
                  Undo. Another time means: these wait for the evening bundle.
The phone app, the desktop and calls get the plain message, as before.

The daily limit (notify.calm.messages, 6): past it, messages wait for one evening bundle (notify.calm.evening_at,
20:00). After that time, messages come as they are. Never held, never stoppable: the alarm, approvals, your own
reminders, a deadline less than 12 hours away, and anything urgent (Kurooto can't work until you act). Answers to what
you asked or did aren't counted at all, and neither are update notices (updates.done): several in a day fold into one
(on Telegram the first is changed in place to the newest, "and 2 earlier today"; where it can't be changed, the newest
comes with that line).

Calls Kurooto places by itself (0.10.7): no number limit by default (notify.calm.calls: null; a number limits, 0 is
none). With a number, only calls you answered use it up, and the day runs from checkins.day_starts (05:00), so a
check-in after midnight belongs to the evening before; a call past it isn't placed and waits in the evening bundle as a
line with a call link. One you decline settles that matter: it doesn't ring again until the next day starts
(notify.calm.decline_settles). Every self-started call that didn't ring is kept with its reason for the day (held_calls:
/calls, the dashboard). The alarm, calls you asked for and a deadline under 12 hours away always ring.

The first time a day the limit holds a message, one line says so at once (exempt, uncounted), with three buttons:
Send them as they come today (the limit is off for the rest of the day, and what it held goes out now, in order),
Raise to 12 (notify.calm.messages doubled, with Undo; held ones go out up to the new limit) and Fine. Only the daily
limit's holds bring it; exam season, a quiet week and the per-kind rules below have their own reasons. The evening
bundle's first line says how many waited and why ("held by the daily limit of 6"); /calm shows today's count, the
limit and how many wait.

Two more per-kind rules, which Dreaming tunes by itself (core/policy.py, Dream RSI part two), each with Undo:
notify.calm.habituate (kind -> N: after N in a row you left unanswered, these wait for the evening bundle until you
answer one: getting used to things) and notify.calm.windows (kind -> "10:00-18:00": outside those hours they wait).

During exam season (modules/exam_season.py, its "budget" part), only deadlines, quizzes, the alarm and exam season
itself come during the day; the rest waits for the evening. On a lighter day after an exam or a heavy one
(core/rhythm.py, notify.calm.lighter_after) the daily limit is half; in a quiet week you asked for, whatever can wait
waits for each evening's bundle.

Once a month, from the same records: "you answered 1 of 19 after-class questions: turn them off?" (Apply / No), only
for kinds of questions you're meant to answer.

notify.calm.on = false restores the old behaviour exactly: nothing held, no buttons, nothing recorded.
What's recorded (state/calm.db, kept 45 days): when, the reason, the setting, what it was about, the first 300
characters (only privacy.keep_days, core/retention.py), and whether you tapped or answered it; a waiting message in
full until its evening.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import re
import sqlite3
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from kurooto.core import limits
from kurooto.core.clock import now
from kurooto.core.config import register_defaults
from kurooto.core.state import jload, jsave, owner_only

if TYPE_CHECKING:
    from kurooto.app import App
    from kurooto.core.notify import Message

register_defaults(
    "notify",
    {
        "calm": {
            "on": True,  # reasons, Why? and Less of this, the daily limit; off: everything comes as it always did
            "messages": 6,  # messages a day that come by themselves; more wait for the evening bundle
            # (0.10.7) calls a day that come by themselves; null: no limit. Only ones you answer use a number up (the
            # alarm and calls you asked for never count)
            "calls": None,
            # (0.10.7) a call of Kurooto's own that you decline: that matter doesn't ring again until the next day
            # starts (checkins.day_starts); other matters still ring
            "decline_settles": True,
            "evening_at": "20:00",  # the evening bundle: what waited today
            "bundle_one": False,  # (0.8.17) the bundle as one message; off: a short header, then each one by itself
            "monthly": True,  # once a month: a kind of question you rarely answer, and whether to turn it off
            "stopped": [],  # kinds stopped with Less of this (when their feature has no setting of its own)
            "evening": [],  # kinds that always wait for the evening bundle (Less of this → Another time)
            "fewer": {},  # kind -> at most this many a day; more wait for the evening (Less of this → Fewer)
            "habituate": {},  # kind -> after this many in a row unanswered, they wait for the evening until you answer
            "windows": {},  # kind -> "10:00-18:00": outside these hours they wait for the evening bundle
            # (0.9.0) "stop" said over what Kurooto said aloud by itself is noted for that kind; after a few, one
            # message offers to stop that kind (applied only on your tap, with Undo)
            "voice_stops": True,
            # 0.9.0: a held message is checked again when it's let out (the evening bundle, the end of focus, the
            # morning, the network back, Brain's door): "rewrite" adds what changed meanwhile ("done 14:10", "moved
            # to Fri 17:00", "class skipped", "quiz over") and still sends it; "drop" leaves such a one out; false
            # sends it as it was
            "recheck": "rewrite",
            # 0.9.0: say it in plain words, on a call or at the desk: "why did you send that?", "less of this",
            # "stop the after-class questions", "send me what's waiting", "how many today?" (each change has Undo)
            "talk": True,
            # (0.9.1) bedside mode open on your phone at the evening bundle's time (you're in bed): the bundle waits
            # until bedside mode closes, then comes
            "night_bedside": False,
        }
    },
)

ASKED = "asked"  # an answer to something you asked or did: never held, never counted, no buttons
KEEP_DAYS = 45
SUGGEST_EVERY_DAYS = 30
SUGGEST_MIN = 8  # at least this many questions of a kind in 30 days before it's suggested
SUGGEST_RATIO = 0.2  # ...and you answered at most this share of them
SUGGEST_AGAIN_DAYS = 90  # "No" keeps that kind out of the suggestion this long
DEADLINE_H = 12  # a deadline closer than this always comes
BUNDLE_CHARS = 3800  # one Telegram message
STOPS_PROPOSE = 3  # (voice_stops) told to stop this many times over one kind of spoken line ...
STOPS_DAYS = 14  # ... within this many days: the offer to stop that kind (at most once in this many days)
IGNORED_H = 3  # a message you could answer counts as ignored once it's this many hours old and still unanswered

EXEMPT = {
    "alarm": "it's about your alarm",
    "approval": "it asks for your OK",
    "own": "it's a reminder you set yourself",
    "deadline": f"a deadline is less than {DEADLINE_H} hours away",
    "urgent": "Kurooto can't do its job until you act on it",
    "security": "it's about who can reach your call line",
    "bundle": "it's the evening bundle itself",
    "limit": "it says the day's limit was reached, once a day",
}
TITLES = {  # features that aren't modules
    "ai": "The AI",
    "kurooto": "Kurooto",
    "health": "Kurooto keeps itself working",
    "updates": "Updates",
    "calm": "Calm",
    "agy": "agy",
    "claude": "Claude Code",
    "presence": "Online and offline messages",
    "reply_drafts": "Reply drafts",
    "keep": "Keep or drop",
    "rhythm": "Your rhythm",
    "local_helper": "Offline helper",
    "proposals": "Proposals (the AI's changes waiting for your OK)",
}


@dataclass
class Change:
    """What one Less-of-this action does: one setting gets a new value, or one feature goes off."""

    said: str
    key: str = ""
    value: Any = None
    module: str = ""


Action = Callable[["App", dict], Change | None]
MUTE, FEATURE, DAILY = "mute", "feature", "daily"


@dataclass(frozen=True)
class Reason:
    id: str
    what: str  # plain words: why it came
    many: str = ""  # what they're called together ("after-class questions")
    setting: str = ""  # the setting that controls it
    stop: Action | str | None = MUTE  # MUTE: Calm's own list; FEATURE: the feature goes off; None: no Stop
    fewer: Action | str | None = None  # DAILY: at most one a day; None: no Fewer
    later: bool = True  # Another time (the evening bundle) is offered
    exempt: str = ""  # one of EXEMPT: never held, never stopped
    suggest: bool = False  # a question you're meant to answer: the monthly suggestion may offer to stop it
    feature: str = ""
    counted: bool = True  # False: not counted against the daily limit, and never held by it
    fold: bool = False  # several in a day fold into one (Calm._fold)
    # (0.9.0) a setting that brings Calm's holds (exam season, a quiet week, Another time, Fewer, the per-kind rules,
    # the daily limit) to this kind; while it's off only your Stop applies. Add-on reasons (register_reason) use it.
    rules: str = ""

    @property
    def owner(self) -> str:
        return self.feature or self.id.split(".")[0]

    @property
    def plural(self) -> str:
        return self.many or self.what


def to(value, said: str) -> Action:
    """Stop / Fewer: the message's own setting gets this value."""
    return lambda app, rec: Change(said, key=rec.get("setting") or "", value=value) if rec.get("setting") else None


def _ping_stop(app: App, rec: dict) -> Change:
    urgent = app.settings.get("deadlines.urgent_h") or 6
    said = f"no more reminders a day ahead; the last {urgent} hours' ones still come"
    return Change(said, key="deadlines.ping_h", value=urgent)


def _first_time(key: str) -> Action:
    """'daily 08:00,18:00' -> 'daily 08:00' (one a day instead of several)."""

    def fn(app: App, rec: dict) -> Change | None:
        spec = str(app.settings.get(key) or "").strip()
        head, _, times = spec.partition(" ")
        if head != "daily" or "," not in times:
            return None
        first = times.split(",")[0].strip()
        return Change(f"once a day, at {first}", key=key, value=f"daily {first}")

    return fn


def _weekly(key: str, day: str) -> Action:
    """'daily 08:00' -> 'weekly <day> 08:00'."""

    def fn(app: App, rec: dict) -> Change | None:
        spec = str(app.settings.get(key) or "").strip()
        head, _, at = spec.partition(" ")
        if head != "daily" or "," in at or not at:
            return None
        return Change(f"once a week ({day.title()} {at})", key=key, value=f"weekly {day} {at}")

    return fn


def _double(key: str, unit: str) -> Action:
    def fn(app: App, rec: dict) -> Change | None:
        try:
            n = int(app.settings.get(key) or 0)
        except (TypeError, ValueError):
            return None
        if n <= 0:
            return None
        return Change(f"half as often ({n * 2} {unit} instead of {n})", key=key, value=n * 2)

    return fn


def _skip_subject(app: App, rec: dict) -> Change | None:
    slug = rec.get("item") or ""
    skip = list(app.settings.get("capture.skip_subjects") or [])
    if not slug or slug in skip:
        return None
    return Change(f"none after {rec.get('about') or slug}", key="capture.skip_subjects", value=[*skip, slug])


def inside(window: str, t: dt.datetime) -> bool:
    """Is t within "10:00-18:00" (a window past midnight wraps)? A window that can't be read lets everything in."""
    try:
        a, b = (dt.time.fromisoformat(x.strip().zfill(5)) for x in str(window).split("-", 1))
    except ValueError:
        return True
    tt = t.time()
    return (a <= tt or tt < b) if a > b else a <= tt < b


def streak(rows, at: float) -> int:
    """How many in a row you left unanswered as of `at`: rows are (sent ts, answered ts or None), newest first; ones
    younger than IGNORED_H hours don't count yet, and one answered by then ends the run."""
    n = 0
    for ts, answered in rows:
        if ts > at - IGNORED_H * 3600:
            continue
        if answered is not None and answered <= at:
            break
        n += 1
    return n


ADDON_REASONS: set[str] = set()  # reason ids an add-on registered (register_reason), never a built-in one
RID_OK = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")


def register_reason(
    rid: str, what: str, setting: str = "", counted: bool = False, exempt: str = "", rules: str = "", **kw
) -> Reason:
    """(0.9.0) An add-on declares a kind of message it sends by itself, so its messages get Why? and Less of this and
    obey your Stop like Kurooto's own. `rid` is "<add-on>.<what>"; a built-in reason can't be replaced (ValueError).
    `counted` False keeps it out of the daily limit; `rules` names the add-on's setting that brings Calm's other holds
    (evening, Fewer, windows, exam season, the limit) to it, so by default nothing it sends today waits. `exempt` is
    one of EXEMPT. Registering again (the add-on reloaded) replaces its own earlier entry."""
    if not RID_OK.match(rid or ""):
        raise ValueError(f"a reason id is <add-on>.<what> in lower case: {rid!r}")
    if rid in REASONS and rid not in ADDON_REASONS:
        raise ValueError(f"{rid} is one of Kurooto's own reasons")
    if exempt and exempt not in EXEMPT:
        raise ValueError(f"exempt is one of {sorted(EXEMPT)}")
    r = Reason(rid, str(what)[:200], setting=setting, counted=counted, exempt=exempt, rules=rules, **kw)
    REASONS[rid] = r
    ADDON_REASONS.add(rid)
    return r


def unregister_reason(rid: str) -> None:
    """An add-on that was removed takes its reasons back (built-in ones stay)."""
    if rid in ADDON_REASONS:
        ADDON_REASONS.discard(rid)
        REASONS.pop(rid, None)


STILL_MARK = "(Since then: "
CALL_CAUSE = {  # (0.10.7) why a call of Kurooto's own didn't ring; anything else is said as recorded
    "limit": "the day's call limit was reached",
    "exams": "exam season",
    "declined": "you declined it earlier",
    "gate": "Brain's gate said to wait",
    "muted": "you muted calls like this",
    "busy": "another call was going on or ringing",
}


def _matter(key: str | None) -> str:
    """What a call is about, from its key: a quiz call booked for a time ("quiz:la:202611021800") is "quiz:la"."""
    return re.sub(r":\d{12}$", "", key or "")


def still(app: App, m) -> str:
    """(0.9.0) What changed about a held message's item since it was written, as a short line ("done 14:10", "moved to
    Fri 17:00", "class skipped", "quiz over"); "" when nothing did or it can't tell. Reads Message.ws_item (or a
    deadline's map_ref), the deadlines' own file (modules/deadlines.py) and the day's skipped classes
    (modules/subjects.py). Never raises."""
    try:
        ws = str(getattr(m, "ws_item", None) or "")
        if not ws and getattr(m, "map_kind", None) == "deadline" and getattr(m, "map_ref", None):
            ws = f"deadline:{m.map_ref}"
        talked = str(getattr(m, "talked", "") or "")
        head, _, ref = ws.partition(":")
        if not ref:
            return f"talked through {talked}" if talked else ""
        if head in ("deadline", "quiz"):
            dl = app.modules.get("deadlines") if app.is_on("deadlines") else None
            it = (dl.items() if dl is not None else {}).get(ref)
            if not it:
                return ""
            st = it.get("status") or "open"
            if st == "done":
                at = it.get("done_at")
                return f"done {dt.datetime.fromisoformat(at):%H:%M}" if at else "done"
            if st == "ignored":
                return "marked not yours"
            if st != "open":
                return "dropped"
            due = dt.datetime.fromisoformat(it["due"]) if it.get("due") else None
            if head == "quiz" and due is not None and due.replace(tzinfo=None) < now().replace(tzinfo=None):
                return "quiz over"
            was = getattr(m, "due", None)
            if due is not None and was and str(was) != str(it["due"]):
                return f"moved to {due:%a %H:%M}"
            return f"talked through {talked}" if talked else ""
        if head == "class":
            sj = app.modules.get("subjects") if app.is_on("subjects") else None
            if sj is not None and ref in sj.skipped():
                return "class skipped"
        if talked:  # (0.9.1) a call or a desk talk went over it (Calm.talked)
            return f"talked through {talked}"
    except Exception as e:  # can't tell: it goes as it was
        app.events.emit("calm_failed", error=f"still: {type(e).__name__}"[:60])
    return ""


def recheck(app: App, m: Message) -> Message | None:
    """(0.9.0, notify.calm.recheck) A held message, as it should go out now: with what changed meanwhile added to its
    text ("rewrite", the default), left out ("drop", None) or as it was (off). A message is rewritten once."""
    from dataclasses import replace

    mode = app.settings.get("notify.calm.recheck")
    if not mode or STILL_MARK in (m.text or ""):
        return m
    line = still(app, m)
    if not line:
        return m
    app.events.emit("calm_rechecked", what="dropped" if mode == "drop" else "rewritten")
    if mode == "drop":
        return None
    return replace(m, text=f"{m.text}\n\n{STILL_MARK}{line}.)")


def R(rid: str, what: str, **kw) -> Reason:
    return Reason(rid, what, **kw)


# Every reason a message comes by itself. A message without one says "No reason recorded" (it isn't guessed).
REASONS: dict[str, Reason] = {
    r.id: r
    for r in (
        # ------------------------------------------------------------------ never held, never stopped
        R("reminders.own", "a reminder you set", exempt="own", stop=None, later=False),
        R("calls.own", "a call you asked for", exempt="own", stop=None, later=False),
        R("mind.off", "you turned Brain off: what it kept, and whether to delete it", exempt="own", stop=None),
        R("mood.off", "you turned Brain's read off: whether to delete what it kept", exempt="own", stop=None),
        R("face.off", "you turned Face presence off: whether to delete your face model", exempt="own", stop=None),
        R("face.look", "how Add this look went, which you started with /face add-look", exempt="own", stop=None),
        R(
            "voice.muted",
            "Voice was muted since before 0.15.0 and an add-on may have done it (asked once)",
            stop=None,
            feature="voice",
        ),
        R(  # (0.9.2) a fix, said once per microphone
            "voice.id_mic",
            "Voice ID was unsure of most of your turns since it began listening through a microphone it wasn't "
            "enrolled on (said once for each microphone)",
            setting="voice.speaker_id.on",
            stop=None,
            feature="voice",
        ),
        R(  # (0.9.2) a fix, said once per camera
            "face.camera_changed",
            "Face presence stopped knowing you on most frames since it began looking through a camera it wasn't "
            "enrolled with (said once for each camera)",
            stop=None,
            feature="face",
        ),
        R(
            "mind.skill_learned",
            "a new skill it learned from a task that worked out (it asks before it runs)",
            stop=None,
        ),
        R("mind.skill_offer", "a question: you do this over and over, shall it learn to do it", stop=None),
        R(
            "mind.false_belief",
            "a correction, once, with the evidence, when something you were told has since turned out wrong",
            stop=None,
        ),
        R(
            "mind.plan",
            "the weekly line about a milestone that may be missed at your current pace (at most one a week)",
            stop=None,
        ),
        R(
            "mind.study_push",
            "the morning line about the subject Brain is most uneasy about, in place of its separate nudges",
            many="morning lines about a subject",
            setting="mind.study_push.on",
            stop=to(False, "no more morning lines about a subject (its separate reminders come back)"),
        ),
        R(
            "mind.precedent",
            "a question when two of your values pull against each other and no earlier ruling of yours covers it",
            stop=None,
        ),
        R(
            "mind.play",
            "the Sunday note on what its free-time exploring found that helped (only when something did)",
            stop=None,
        ),
        R(
            "sorter.duplicate",
            "a note in your scratch folder that copies one you have: keep both, merge or leave it",
            setting="sorter.duplicates",
        ),
        R("sorter.read", "files read from your scratch folder into notes", setting="sorter.read_files"),
        R("mind.lab", "the morning note on what the overnight lab tried, with nulls as much as wins", stop=None),
        R(
            "mind.act_digest",
            "the Sunday list of what Kurooto did on its own this week, with an Undo for each",
            stop=None,
        ),
        R(
            "mind.act_ask",
            "a question before Kurooto does something on its own it isn't trusted with yet",
            many="questions before it acts",
            stop=None,
            suggest=True,
        ),
        R(
            "mind.story_core",
            "Brain's fixed core text doesn't match its signature, so its story isn't loaded",
            stop=None,
        ),
        R("mind.journal_check", "Brain's journal checks slipped, so it stopped learning", stop=None),
        R("mind.promise_broken", "Kurooto owning up first to something it said it would do and didn't", stop=None),
        R("sorter.summary", "notes the sorter moved out of your scratch folder, with Undo", setting="sorter.on"),
        R("study.timer", "the end of a study session you started with a length", exempt="own", stop=None),
        R("quiz.checkin", "a quiz time you set", exempt="own", stop=None, later=False),
        R(
            "calendar.remind",
            "a reminder before an event in your calendar",
            setting="calendar.remind_min",
            exempt="own",
            stop=None,
        ),
        R("research.remind", "a reminder you asked for about a project", exempt="own", stop=None),
        R(
            "calendar.shared",
            "deadlines and exams in a class calendar you subscribed to",
            many="dates from shared class calendars",
            setting="calendar.shared_offer",
            stop=to(False, "their entries only show as events, without Add buttons"),
        ),
        R("lidsafe.failed", "a reminder of yours your call line couldn't get to your phone", exempt="own", stop=None),
        R("alarm.ring", "your wake-up alarm", exempt="alarm", stop=None, later=False),
        R(
            "exam_season.leave",
            "the alarm to leave for an exam",
            setting="exam_season.leave_alarm",
            exempt="alarm",
            stop=None,
        ),
        R(
            "exam_season.alarm_check",
            "the nightly alarm check during exams",
            setting="exam_season.alarm_check",
            exempt="alarm",
            stop=None,
        ),
        R("health.alarm", "tonight's alarm might not ring", exempt="alarm", stop=None),
        R("calls.device_paired", "a device was paired with your call line", exempt="security", stop=None),
        R("calls.shortcut_made", "a Tell Kurooto link was made on a paired phone", exempt="security", stop=None),
        R("reply_drafts.approval", "a reply draft waiting for Send, Edit or Discard", exempt="approval", stop=None),
        R("agy.consent", "whether agy may use Kurooto's tools", exempt="approval", stop=None),
        R(
            "tap.approval",
            "an AI request wants to set an alarm or place a call: your OK first",
            exempt="approval",
            stop=None,
        ),
        R(
            "presence.line",
            "whether your call line may say when this computer is offline",
            exempt="approval",
            stop=None,
        ),
        R(
            "calm.bundle",
            "the evening bundle: what waited today",
            setting="notify.calm.evening_at",
            exempt="bundle",
            stop=None,
        ),
        R(
            "calm.limit",
            "the day's limit was reached, so the rest wait for the evening bundle",
            setting="notify.calm.messages",
            exempt="limit",
            stop=None,
            later=False,
        ),
        R("ai.limit", "the AI you picked hit a limit or was signed out", setting="brain.fallback", stop=None),
        R("google.signin", "a Google sign-in ended, so what uses it is paused", stop=None),
        R("kurooto.crash", "Kurooto kept crashing", stop=None),
        R("calls.no_line", "a call that couldn't ring because your call line wasn't connected", stop=None),
        R(  # (0.10.8) on this computer only (modules/calls/outage.py)
            "calls.line_down",
            "your call line is down or back, or a call came while it was down",
            setting="calls.line_warn_min",
            exempt="urgent",
            stop=None,
        ),
        # ------------------------------------------------------------------------------ deadlines and study
        R(
            "deadlines.reminder",
            "a reminder before something on your deadline list is due",
            many="deadline reminders",
            setting="deadlines.ping_h",
            stop=_ping_stop,
        ),
        R(
            "deadlines.call",
            "the call a few hours before a deadline",
            setting="deadlines.call",
            stop=to(False, "no deadline calls; a message comes instead"),
        ),
        R(
            "deadlines.overdue",
            'an "Overdue?" question after a deadline passed',
            many='"Overdue?" questions',
            setting="deadlines.overdue_check",
            stop=to(False, 'no more "Overdue?" questions'),
            suggest=True,
        ),
        R(
            "mind.feeling",
            "Kurooto saying how it feels about a specific item (Brain's feelings)",
            many="lines about how Kurooto feels",
            setting="mind.feelings.express",
            stop=to(False, "no more lines about how Kurooto feels"),
        ),
        R(
            "mood.ask",
            "a question about whether the week felt heavier than usual (Brain's read of you, shadow mode)",
            many="questions about how your week felt",
            setting="mind.read.asks_per_week",
            stop=to(0, "no more questions about how your week felt"),
            suggest=True,
        ),
        R(
            "deadlines.meeting_brief",
            "the evening before a meeting: the project since you last met",
            setting="deadlines.meeting_brief",
        ),
        R(
            "meetings.actions",
            "a meeting's action items you said Later to, back the next evening",
            setting="meetings.minutes",
        ),
        R("deadlines.exam_mode", "exam mode starting for a quiz or exam", setting="deadlines.exam_mode_days"),
        R(
            "startby.tell",
            "a start-by date for a deadline (an estimate)",
            many="start-by messages",
            setting="startby.tell",
            stop=to(False, "no more start-by messages (/startby still shows them)"),
        ),
        R(
            "startby.ask_exams",
            "how long a subject's exams take to prepare for",
            setting="startby.ask_exams",
            stop=to(False, "no more of these questions"),
            suggest=True,
            many="exam-preparation questions",
        ),
        R(
            "quiz.offer",
            "the evening before a quiz or exam, an offer to practise",
            many="practice offers",
            setting="quiz.offer_at",
            stop=to("", "no more practice offers (/quiz still works)"),
            later=False,
            suggest=True,
        ),
        R(
            "quiz.exam_daily",
            "exam mode's daily practice check-in",
            many="practice check-ins",
            setting="quiz.exam_daily",
            stop=to("", "no daily practice check-ins"),
            later=False,
            suggest=True,
        ),
        R("quiz.call", "a quiz by call", setting="quiz.by_call", stop=to(False, "quizzes come as messages")),
        R(
            "quiz.links",
            "a link recall card: how two of your concepts relate",
            many="link cards",
            setting="quiz.links",
            stop=to(False, "no more link cards by themselves (/card still gives one)"),
            fewer=DAILY,
            suggest=True,
        ),
        R(
            "quiz.to_doubts",
            "after a call, the quiz questions you missed on it, offered as doubts",
            setting="quiz.to_doubts",
            stop=to(False, "no more doubt offers after calls"),
        ),
        R(
            "packs.offer",
            "an offer to build a revision pack before an exam",
            many="revision pack offers",
            setting="skills.auto_pack",
            stop=to("off", "no more revision pack offers"),
            suggest=True,
            feature="skills",
        ),
        R(
            "capture.after_class",
            "after a class, a question about what was worth keeping",
            many="after-class questions",
            setting="capture.skip_subjects",
            stop=FEATURE,
            fewer=_skip_subject,
            suggest=True,
        ),
        R(
            "doubts.before_class",
            "your open doubts before a subject's class",
            many="doubt lists",
            setting="doubts.before_min",
            later=False,
        ),
        R("exam_season.start", "exam season starting"),
        R(
            "exam_season.eve",
            "the evening before an exam: where it is, seat, calculator, ID",
            many="exam-eve questions",
            setting="exam_season.eve",
            stop=to(False, "no more exam-eve questions"),
            later=False,
            suggest=True,
        ),
        R(
            "exam_season.debrief",
            "a two-minute debrief after an exam",
            many="exam debriefs",
            setting="exam_season.debrief",
            stop=to(False, "no more exam debriefs"),
            suggest=True,
        ),
        R(
            "exam_season.revise",
            "the evening question: did you cover today's revision topics?",
            many="revision questions",
            setting="exam_season.revision_ask",
            stop=to(False, "no more revision questions"),
            later=False,
            suggest=True,
        ),
        # ----------------------------------------------------------------------------------- your day
        R(
            "checkins.question",
            "a check-in you set up",
            many="check-in questions",
            setting="checkins.times",
            stop=to(None, "that check-in is off"),
            later=False,
            suggest=True,
        ),
        R(
            "checkins.call",
            "a check-in by call",
            setting="checkins.by_call",
            stop=to(False, "check-ins come as messages"),
        ),
        R("checkins.moved", "a check-in call that moved to another time", setting="checkins.by_call"),
        R("startby.window", "Start-by's day window moved to when you're up", setting="startby.learn_window"),
        R(
            "rhythm.night",
            "the night hours (and mornings) moved to when you're usually quiet",
            setting="availability.learn_night",
            stop=to(False, "the night hours stay where they are"),
        ),
        R(
            "rhythm.lighter",
            "a lighter day after an exam or a heavy day",
            setting="notify.calm.lighter_after",
            stop=to(False, "no more lighter days"),
            later=False,
        ),
        R(
            "rhythm.absence",
            "a check after days of not hearing from you",
            setting="availability.absence_days",
            stop=to(0, "no more of these"),
            later=False,
        ),
        R(
            "alarm.suggest",
            "an alarm suggested before your usual bedtime, with none set",
            setting="alarm.suggest",
            stop=to(False, "no more alarm suggestions"),
            later=False,
        ),
        R(  # (0.9.0)
            "alarm.skip_if_up",
            "you were up before the alarm: skip the ring?",
            setting="alarm.skip_if_up",
            stop=to(False, "no more of these (the alarm always rings as set)"),
            later=False,
        ),
        R(  # (0.9.0)
            "alarm.sleep_aware",
            "up late with a short night ahead: a later ring offered (set only if you tap it)",
            setting="alarm.sleep_aware",
            stop=to(False, "no more of these"),
            later=False,
        ),
        R(
            "alarm.phone_mismatch",
            "a question, once per pair, when your phone's own alarm and Kurooto's alarm disagree",
            setting="availability.night.phone_alarm",
            stop=to(False, "the phone's own alarm is ignored (no more of these, and it no longer ends the night)"),
            later=False,
        ),
        R(
            "startby.negotiate",
            "a reshaped plan for a slipping deadline, instead of the same reminder again",
            many="reshaped plans",
            setting="startby.negotiate",
            stop=to(False, "no more reshaped plans; reminders come as before"),
        ),
        R("startby.moved", "the part of a deadline's work you moved to today", exempt="own", stop=None),
        R(
            "cases.rephrased",
            "a phrasing learned because you said it again in other words",
            setting="cases.learn_rephrased",
        ),
        R("cases.repaired", "a phrasing learned because you picked the same reading twice", setting="cases.learn"),
        R("subjects.catch_up", "a catch-up for a class you missed", setting="subjects.catch_up"),
        # 0.9.0, the planning links
        R("agent_plan.moved", "a moved deadline's plan blocks: remove or keep them", feature="agent_plan"),
        R(
            "agent_plan.start_focus",
            "a focus offered as a block you planned starts",
            setting="agent_plan.start_focus",
            stop=to(False, "no focus offers when a block starts"),
            feature="agent_plan",
        ),
        R(  # (0.9.1)
            "learning.skill_failing",
            "a skill it learned went wrong more often than right (Retire, with Undo)",
            setting="learning.skills_tested",
            stop=to(False, "learned skills aren't counted or shown as going wrong"),
            feature="learning",
        ),
        R(  # (0.9.1)
            "agent_plan.thread_slot",
            "a half-hour block put in your free time for something you said you'd do today",
            setting="agent_plan.thread_slot",
            stop=to(False, "no more blocks for what you said you'd do"),
            feature="agent_plan",
        ),
        R(
            "startby.share",
            "a share of free time for deadlines, from your pace",
            setting="startby.learn_share",
            stop=to(False, "no more share offers"),
        ),
        R(
            "study.face",
            "Face presence's study offers: on paper, pause, resume",
            setting="study.face",
            stop=to(False, "no more of these"),
        ),
        R(
            "study.places",
            "a study session offered at a place you saved",
            setting="study.places",
            stop=to(False, "no more of these"),
        ),
        R(
            "subjects.attend_by_place",
            '"went to it?" when the phone reached a saved place during a class',
            setting="subjects.attend_by_place",
            stop=to(False, "no more of these"),
        ),
        R("checkins.learned", "a check-in's time moved to when you've been doing it", setting="checkins.learn_times"),
        R("weekly.summary", "the weekly summary", setting="weekly.when", stop=FEATURE),
        R("weekly.call", "the Sunday review call", setting="weekly.call", stop=to(False, "no Sunday review call")),
        R(
            "quests.day",
            "a first-week quest",
            many="first-week quests",
            setting="quests.days",
            stop=FEATURE,
            suggest=True,
        ),
        # ------------------------------------------------------------------------------------- Google
        R(
            "google.announcement",
            "a new announcement in one of your Classroom courses",
            many="Classroom announcements",
            setting="google.classroom",
            fewer=DAILY,
        ),
        R("google.setup", "a Google feature that's paused until you set it up again"),
        R("classroom_notes.filed", "Classroom posts filed into your notes", setting="classroom_notes.at", fewer=DAILY),
        R("classroom_notes.failed", "Classroom posts the AI couldn't file"),
        R(
            "mail_digest.digest",
            "your mail digest",
            many="mail digests",
            setting="mail_digest.at",
            stop=FEATURE,
            fewer=_first_time("mail_digest.at"),
        ),
        R("mail_digest.setup", "what the mail digest may read", setting="mail_digest.read"),
        R("mail_digest.failed", "a mail digest that didn't come together"),
        R("digest_email.failed", "the digest couldn't be emailed to you"),
        R(
            "mail_digest.mail_in",
            "mail you sent to Kurooto (+kurooto or your Email in label), filed into your notes",
            many="mail filed into your notes",
            setting="mail_digest.mail_in",
            stop=to(False, "Email in is off"),
        ),
        # ---------------------------------------------------------------------------- notes and research
        R(
            "research.papers",
            "the new-papers digest",
            setting="research.papers",
            fewer=_weekly("research.papers", "mon"),
        ),
        R(
            "research_addon.latex",
            "the LaTeX tracker's morning line: a build that broke, or words written",
            many="LaTeX tracker lines",
            setting="research_addon.latex",
            stop=to(False, "the LaTeX tracker is off (its card switches it back on)"),
        ),
        R(
            "repo_projects.refresh",
            "a project's repository changed overnight: its README or docs, a new release, new dated milestones",
            many="lines about your projects' repositories",
            setting="repo_projects.refresh",
            stop=to(False, "repositories aren't looked at again each night"),
        ),
        R(
            "research.idle",
            "a question about a project with no commits for a while",
            many="questions about quiet projects",
            setting="research.idle_days",
            stop=to(0, "no more questions about quiet projects"),
            fewer=_double("research.idle_days", "days"),
            suggest=True,
        ),
        R(
            "retro.suggestion",
            "a suggestion from the look back",
            many="look-back suggestions",
            setting="retro.when",
            stop=FEATURE,
            fewer=_weekly("retro.when", "sun"),
            suggest=True,
        ),
        R(
            "retro.routine",
            "a routine the look back saw in your records (the same thing at the same time, 3+ weeks)",
            many="routines from the look back",
            setting="retro.routines",
            stop=to(False, "no more routines suggested from your records"),
            suggest=True,
        ),
        R(
            "retro.fixed",
            "a data fix the look back was sure of (two copies of one deadline), with Undo",
            many="data fixes from the look back",
            setting="retro.fixes",
            stop=to(False, "no more data fixes by the look back"),
        ),
        R(
            "learning.skill",
            "a skill learned (or improved) from a request that took many steps",
            many="learned skills",
            setting="learning.skills",
            stop=to(False, "no more skills learned from requests"),
            fewer=DAILY,
        ),
        R(
            "learning.lesson",
            "a lesson a skill took from your correction",
            setting="learning.corrections",
            stop=to(False, "skills don't take lessons from corrections any more"),
        ),
        R(
            "learning.remember",
            "facts from your chats and calls kept in your how-to-help-me note",
            setting="learning.remember",
            stop=to(False, "nothing more is kept by itself"),
        ),
        R(
            "remember.recheck",
            "a line in your how-to-help-me note that hasn't come up in a while: still true?",
            many="still-true questions",
            setting="remember.recheck_days",
            stop=to(0, "no more still-true questions"),
            suggest=True,
        ),
        R(
            "cases.review",
            "the look back at what you typed that I didn't understand",
            setting="cases.review_days",
            fewer=_double("cases.review_days", "days"),
        ),
        R("handwritten.got", "a PDF of handwriting to be written out at night"),
        R("handwritten.done", "handwritten pages written out into notes", fewer=DAILY),
        R("handwritten.failed", "a handwritten file that couldn't be written out"),
        R("handwritten.linked", "handwritten notes linked to their lecture, course page and concepts", fewer=DAILY),
        R(
            "handwritten.overlap",
            "the sections of new handwritten notes that are already in your notes",
            setting="handwritten.overlap",
            fewer=DAILY,
            stop=to(False, "handwritten notes aren't checked against your notes any more"),
        ),
        R("books.read", "a book that was read", setting="books.at"),
        R("space.cleaned", "the Space keeper cleaned off old files", setting="space.when"),
        R("integrate.summary", "what the concept graph did overnight", setting="integrate.at"),
        R(
            "integrate.duplicates",
            "concept notes that look like the same concept (Merge / Keep both / Add alias)",
            setting="integrate.duplicates",
            stop=to(False, "no more questions about look-alike concept notes"),
        ),
        R("gbrain.upkeep", "the notes brain's nightly upkeep didn't finish", setting="gbrain.upkeep"),
        R(
            "gbrain.checkup",
            "the notes brain's weekly checkup",
            setting="gbrain.checkup",
            stop=to(False, "no weekly checkup"),
        ),
        R(
            "gbrain.checkup_line",
            "the notes brain's weekly one-line checkup",
            setting="gbrain.checkup_line",
            stop=to(False, "no weekly checkup line"),
        ),
        R("notes_sync.clash", "notes that changed in two places at once"),
        R("notes_sync.failed", "Notes sync didn't work"),
        R("profile.failed", "Profile sync didn't work"),
        R("backups.failed", "a backup didn't work"),
        # ---------------------------------------------------------------------------------- Kurooto itself
        R("health.now", "something that stopped working, before a deadline or exam", setting="health.on"),
        R("health.digest", "things that stopped working and need a look", setting="health.on"),
        R("updates.available", "a new version to install (updates.mode is ask)", setting="updates.mode", stop=None),
        R("updates.failed", "an update that couldn't be prepared", setting="updates.mode"),
        R("updates.done", "Kurooto updated itself", setting="updates.mode", counted=False, fold=True),
        R("updates.rolled_back", "an update that was undone because it kept crashing", setting="updates.mode"),
        R("updates.whats_new", "what's new after an update"),
        R(
            "addons.official_update",
            "a newer official add-on you have came with Kurooto (it waits for your yes)",
            setting="addons.official_updates",
            stop=to(False, "no more of these (Features and /addons still offer Update)"),
        ),
        R("calls.line_update", "your call line couldn't be updated", setting="updates.mode"),
        R(
            "alive.event",
            "something that happened and matters to you (Alive picked how to bring it up; /alive says why)",
            many="things that happened",
            setting="alive.events",
            stop=to(False, "Nothing is brought up by itself any more when something happens"),
            counted=False,  # alive.level decides how much comes
        ),
        R(
            "alive.call",
            "a call about something that happened and couldn't wait",
            setting="alive.calls",
            stop=to(False, "What happens never makes it call you any more"),
        ),
        R(
            "selfbuild.broke",
            "a plugin built here kept failing and was switched off",
            setting="selfbuild.switch_off",
            stop=None,
        ),
        R(
            "selfbuild.own",
            "something Kurooto made for itself, or would like to",
            many="things Kurooto made for itself",
            setting="selfbuild.wishes",
            stop=to(False, "It makes nothing for itself any more; what it has stays"),
        ),
        R(
            "selfbuild.says",
            "a message from a plugin Kurooto made for itself (/built lists them)",
            many="messages from its own plugins",
            setting="selfbuild.wishes",
            stop=None,
        ),
        R(
            "alive.want",
            "something Kurooto would like and only you can give it",
            many="things Kurooto would like",
            setting="alive.asks",
            stop=to(False, "It won't ask for things for itself any more"),
        ),
        R(
            "alive.told",
            "one thing Kurooto came across and wanted to tell you, once",
            many="things Kurooto came across",
            setting="alive.told_once",
            stop=to(False, "What it finds stays on the Alive page and comes up when you ask"),
        ),
        R(
            "alive.argue",
            "Kurooto back from checking something you two disagreed about, or taking something back",
            many="things Kurooto went and checked",
            setting="alive.argue",
            stop=to(False, "It doesn't go and check any more when you object"),
        ),
        R(
            "alive.bet",
            "a bet Kurooto offers you, or how one ended",
            many="Kurooto's bets",
            setting="alive.bets",
            stop=to(False, "No more bets"),
        ),
        R(
            "threads.agent",
            "a project's agent: the morning briefing, or a thread that still waits for you",
            many="messages from your projects' agents",
            setting="threads.agent",
            stop=to(False, "No project's agent says anything any more; threads go on"),
        ),
        R("alive.follow", "the result of something Kurooto said it would do", setting="alive.follow", stop=None),
        R("alive.think", "one step of Kurooto's own thinking", setting="alive.think", stop=None),
        R(
            "face.greet",
            "a spoken greeting when you sat down at your desk after a while",
            setting="face.greet.on",
            stop=to(False, "No more greetings"),
            later=False,
            counted=False,
            feature="face",
        ),
        R(  # (0.9.1)
            "face.desk_break",
            "a long stretch at the desk without a break (Face presence's times only)",
            setting="face.desk_break",
            stop=to(False, "no more break suggestions"),
            feature="face",
        ),
        R(
            "face.away.others",
            "someone else was in view at your desk while you were away (times only)",
            setting="face.away.report_others",
            stop=to(False, "No more of these"),
            feature="face",
        ),
        R(  # (0.9.0) Voice, voice.speak.what "all": checked with speak_ok, never counted against the daily limit
            "voice.read_all",
            "an answer read aloud at the desk that you asked for elsewhere (voice.speak.what is all)",
            setting="voice.speak.what",
            stop=to("voice", "only answers to what you say aloud are read"),
            later=False,
            counted=False,
            feature="voice",
        ),
        R(  # (0.9.1) calls.desk_first: "shall we do it here?" said aloud before a call Kurooto places by itself
            "calls.desk_first",
            "a call it was about to place, offered at your desk first (calls.desk_first)",
            setting="calls.desk_first",
            stop=to(False, "calls aren't offered at the desk any more"),
            later=False,
            counted=False,
            feature="calls",
        ),
        R(  # (0.9.1) Voice, voice.speak.messages: a due reminder said aloud at the desk too (the phone copy still goes)
            "voice.messages.reminder",
            "a due reminder, said aloud at your desk as well (voice.speak.messages)",
            setting="voice.speak.messages",
            stop=to(False, "reminders aren't said aloud any more"),
            later=False,
            counted=False,
            feature="voice",
        ),
        R(  # (0.9.2) Voice ID's one-time yes for a microphone's own print (voice.speaker_id.per_device), once each
            "voice.id_device",
            "Voice ID learned how you sound through another microphone and asks once before using it there",
            setting="voice.speaker_id.per_device",
            stop=to(False, "Voice ID no longer learns other microphones"),
            counted=False,
            feature="voice",
        ),
        R(  # (0.9.1) the same for a question someone asked you (ask-me): your spoken answer closes it everywhere
            "voice.messages.question",
            "a question for you, said aloud at your desk as well (voice.speak.messages)",
            setting="voice.speak.messages",
            stop=to(False, "questions aren't said aloud any more"),
            later=False,
            counted=False,
            feature="voice",
        ),
        R(  # (0.9.0)
            "calm.voice_stops",
            "you told it to stop a few times when it spoke up by itself: stop that kind?",
            setting="notify.calm.voice_stops",
            stop=to(False, "no more of these offers"),
            later=False,
        ),
        R("calls.rang_offline", "a call your call line placed while this computer was off"),
        R("calls.held", "a call that waits for a better time"),
        R("calls.review", "what Kurooto fixed and learned looking back at a call", setting="calls.review"),
        R("calls.after_infer", "what Kurooto noted from what you said on a call", setting="calls.after_infer"),
        R("local_models.spill", "a local model that doesn't fit your graphics card", setting="local_models"),
        R(
            "local_helper.offer",
            "an offer of the offline helper, a small model on this computer, when the free AI limit ran short or the "
            "internet often dropped",
            setting="local_helper.offer",
            stop=to(False, "no more offers of the offline helper (/helper on sets it up any time)"),
        ),
        R("dreaming.morning", "what Kurooto did while you slept, and the loose ends", setting="dreaming.when"),
        R(
            "proposals.morning",
            "changes the AI proposed during the night, waiting for your OK (Apply, Change, Discard)",
            setting="proposals.morning",
        ),
        R(
            "proposals.night",
            "a change the AI worked on with nobody waiting for it (told in the morning, as a proposal)",
            setting="proposals.morning",
        ),
        R(
            "infer.done",
            "something set up from what you said (a project, a class, a quiz, a routine)",
            setting="infer.on",
        ),
        R(
            "calm.monthly",
            "the monthly look at what you rarely answer",
            setting="notify.calm.monthly",
            stop=to(False, "no more monthly suggestions"),
            later=False,
        ),
        R(
            "keep.ask",
            "a look at what you use of each feature, with Keep, Quiet and Off",
            many="questions about the features you use",
            setting="keep.ask",
            stop=to(False, "no more questions about the features you use (/keep still shows the counts)"),
        ),
    )
}


def _jsonable(rows) -> list:
    return [[list(b) if isinstance(b, tuple) else b for b in row] for row in rows or []]


def _data(buttons) -> list[str]:
    """The callback data of a message's buttons (not links)."""
    out = []
    for row in buttons or []:
        for b in row:
            if isinstance(b, (list, tuple)) and len(b) == 2 and isinstance(b[1], str):
                out.append(b[1])
    return out


SCHEMA = """
create table if not exists sent (
    id text primary key, ts real, day text, why text, setting text, feature text, about text, item text,
    kind text, title text, text text, state text, held text, ref text, buttons text, map_kind text, map_ref text,
    answered real, exempt text, budgeted integer, msg text
);
create index if not exists sent_day on sent(day, state);
create index if not exists sent_why on sent(why, ts);
"""


class Calm:
    def __init__(self, app: App):
        self.app = app
        self.db_file = app.paths.state / "calm.db"
        self.state_file = app.paths.state / "calm.json"
        self.undo_file = app.paths.state / "calm-undo.json"
        self._lock = threading.RLock()
        self._ready = False

    # ------------------------------------------------------------------------------------------ settings
    def s(self, key: str, default=None):
        v = self.app.settings.get(f"notify.calm.{key}")
        return default if v is None else v

    def on(self) -> bool:
        return bool(self.s("on", True))

    def limit(self, key: str, default: int) -> int:
        try:
            return max(0, int(self.s(key, default)))
        except (TypeError, ValueError):
            return default

    def day_limit(self) -> int:
        """notify.calm.messages, halved on a lighter day after an exam or a heavy one (core/rhythm.py)."""
        n = self.limit("messages", 6)
        rh = getattr(self.app, "rhythm", None)
        return rh.lighter_limit(n) if rh is not None else n

    def evening_at(self, day: dt.date | None = None) -> dt.datetime:
        try:
            t = dt.time.fromisoformat(str(self.s("evening_at", "20:00")).strip().zfill(5))
        except ValueError:
            t = dt.time(20, 0)
        return dt.datetime.combine(day or now().date(), t)

    # ---------------------------------------------------------------------------------------- the ledger
    @contextlib.contextmanager
    def _db(self):
        with self._lock:
            db = sqlite3.connect(self.db_file, timeout=10)
            try:
                if not self._ready:
                    db.executescript(SCHEMA)
                    owner_only(self.db_file)
                    self._ready = True
                db.row_factory = sqlite3.Row
                yield db
                db.commit()
            finally:
                db.close()

    def _insert(self, rec: dict) -> None:
        cols = ",".join(rec)
        with self._db() as db:
            db.execute(f"insert into sent({cols}) values({','.join('?' * len(rec))})", tuple(rec.values()))  # noqa: S608

    def get(self, rid: str) -> dict | None:
        with self._db() as db:
            row = db.execute("select * from sent where id=?", (rid,)).fetchone()
        return dict(row) if row else None

    def call_limit(self) -> int | None:
        """notify.calm.calls: how many answered calls a day may come by themselves; None: no limit."""
        v = self.s("calls")
        try:
            return None if v is None else max(0, int(v))
        except (TypeError, ValueError):
            return None

    def call_day(self, t: dt.datetime | None = None) -> str:
        """The day a call belongs to: it runs from checkins.day_starts (05:00), as check-ins do, not from midnight."""
        v = self.app.settings.get("checkins.day_starts")
        try:
            s = dt.time.fromisoformat("05:00" if v is None else v or "00:00")
        except (TypeError, ValueError):
            s = dt.time(0, 0)
        return ((t or now()) - dt.timedelta(hours=s.hour, minutes=s.minute)).date().isoformat()

    def _count(self, day: str, why: str | None = None, kind: str = "msg") -> int:
        q = "select count(*) from sent where day=? and budgeted=1"
        args: list = [day]
        if kind == "ring":  # (0.10.7) only a call you answered uses up the day
            q += " and kind='ring' and state='rang' and answered is not null"
        else:
            q += " and state in ('sent','rang') and kind!='ring'"
        if why:
            q += " and why=?"
            args.append(why)
        with self._db() as db:
            return int(db.execute(q, args).fetchone()[0])

    def today(self) -> dict:
        """Today's numbers: messages and calls counted against the limit, and what waits for the evening."""
        day = now().date().isoformat()
        with self._db() as db:
            waiting = int(db.execute("select count(*) from sent where state='held'").fetchone()[0])
            by_limit = int(db.execute("select count(*) from sent where state='held' and held='budget'").fetchone()[0])
        return {
            "messages": self._count(day),
            "messages_max": self.day_limit(),
            "calls": self._count(self.call_day(), kind="ring"),  # answered ones
            "calls_max": self.call_limit(),  # None: no limit
            "waiting": waiting,
            "waiting_limit": by_limit,  # of those, held by the daily limit
            "flowing": self.flowing(),  # Send them as they come today: the limit is off today
            "evening_at": f"{self.evening_at():%H:%M}",
        }

    def flowing(self, t: dt.datetime | None = None) -> bool:
        """You tapped Send them as they come today: the daily limit holds nothing more today."""
        day = (t or now()).date().isoformat()
        return (jload(self.state_file, {}) or {}).get("flow_day") == day

    # ------------------------------------------------------------------------------------------ deciding
    def reason(self, why: str | None) -> Reason | None:
        return REASONS.get(why or "")

    def exempt(self, why: str | None, kind: str = "", urgent: bool = False, due: str | None = None) -> str:
        """Why this one always comes ("" if it doesn't)."""
        r = self.reason(why)
        if r is not None and r.exempt:
            return r.exempt
        if kind == "approval":
            return "approval"
        if urgent:
            return "urgent"
        if due:
            try:
                d = dt.datetime.fromisoformat(str(due))
                d = d.astimezone().replace(tzinfo=None) if d.tzinfo else d
            except ValueError:
                return ""
            if dt.timedelta(0) <= d - now() < dt.timedelta(hours=DEADLINE_H):
                return "deadline"
        return ""

    def rules_apply(self, r: Reason | None) -> bool:
        """Do Calm's holds (beyond your Stop) apply to this kind? Always, unless it names a `rules` setting that's
        off (an add-on's reason, register_reason)."""
        return r is None or not r.rules or bool(self.app.settings.get(r.rules))

    def exam_keep(self) -> tuple | None:
        """During exam season (with its budget part on): the features whose messages still come during the day."""
        es = self.app.modules.get("exam_season")
        if es is None or not self.app.is_on("exam_season") or not es.setting("budget"):
            return None
        try:
            b = es.budget_during_exams()
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"exam season: {e}"[:200])
            return None
        return tuple(b["keep"]) if b else None

    def _wait(self, why: str, feature: str, t: dt.datetime, counted: bool = True) -> str:
        """Why a message waits for the evening bundle ("" if it goes now)."""
        keep = self.exam_keep()
        if keep is not None and feature not in keep:
            return "exams"  # even after this evening's bundle: until the next one
        rh = getattr(self.app, "rhythm", None)
        if rh is not None and rh.quiet_week(t):
            return "quiet"  # Busy, quiet for a week (core/rhythm.py): each evening's bundle
        if t >= self.evening_at(t.date()):
            return ""
        if why in (self.s("evening") or []):
            return "evening"
        cap = (self.s("fewer") or {}).get(why)
        if cap is not None and self._count(t.date().isoformat(), why=why) >= int(cap):
            return "fewer"
        n = (self.s("habituate") or {}).get(why)
        # (0.15.0) at MAX what it says as itself isn't put off for going unanswered (core/limits.py)
        from kurooto.mind import gate

        own = why in gate.TOUCH_KINDS or str(why or "").startswith("alive.")
        if n and not (own and limits.on(self.app)) and self.ignored(why, t) >= int(n):
            return "habit"
        window = (self.s("windows") or {}).get(why)
        if window and not inside(window, t):
            return "window"
        if counted and self._count(t.date().isoformat()) >= self.day_limit() and not self.flowing(t):
            return "budget"
        return ""

    def ignored(self, why: str, t: dt.datetime) -> int:
        """How many of this kind you could answer came in a row without an answer (streak())."""
        with self._db() as db:
            rows = db.execute(
                "select ts, answered from sent where why=? and state in ('sent','bundled') and "
                "(buttons!='[]' or map_kind!='') order by ts desc, rowid desc limit 30",
                (why,),
            ).fetchall()
        return streak([(float(a), b) for a, b in rows], t.timestamp())

    def decide(self, msg: Message) -> str:
        """Before a message goes out: "send", "hold" (for the evening bundle) or "stop" (you stopped this kind).
        Only messages that came by themselves are looked at; anything going wrong here lets the message through."""
        if not self.on() or msg.why == ASKED or msg.kind == "call":
            return "send"
        try:
            return self._decide(msg)
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"{type(e).__name__}: {e}"[:200])
            return "send"

    def _decide(self, msg: Message) -> str:
        t = now()
        r = self.reason(msg.why)
        msg.rid = "n" + uuid.uuid4().hex[:10]
        if r is not None and not msg.setting:
            msg.setting = r.setting or None
        rec = {
            "id": msg.rid,
            "ts": t.timestamp(),
            "day": t.date().isoformat(),
            "why": msg.why or "",
            "setting": msg.setting or "",
            "feature": r.owner if r else (msg.why or "").split(".")[0],
            "about": (msg.about or "")[:200],
            "item": (msg.item or "")[:120],
            "kind": msg.kind,
            "title": (msg.title or "")[:120],
            "text": msg.text[:300],
            "buttons": json.dumps(_data(msg.buttons)),
            "map_kind": msg.map_kind or "",
            "map_ref": str(msg.map_ref or ""),
            "budgeted": 0,
        }
        ex = self.exempt(msg.why, msg.kind, msg.urgent, msg.due)
        if ex or not msg.why:
            self._insert({**rec, "state": "sent", "exempt": ex})
            return "send"
        if msg.why in (self.s("stopped") or []):
            self._insert({**rec, "state": "stopped"})
            self.app.events.emit("calm_stopped", why=msg.why)
            return "stop"
        counted = r is None or r.counted
        wait = self._wait(msg.why, rec["feature"], t, counted) if self.rules_apply(r) else ""
        if wait:
            body = {k: v for k, v in msg.__dict__.items() if k not in ("rid", "extra", "state_read", "before")}
            body["buttons"] = _jsonable(msg.buttons)
            self._insert(
                {**rec, "state": "held", "held": wait, "msg": json.dumps(body, ensure_ascii=False, default=str)}
            )
            self.app.events.emit("calm_held", why=msg.why, held=wait)
            if wait == "budget":
                self._tell_limit(t)
            return "hold"
        msg.extra = [[("Why?", f"calm:{msg.rid}:why"), ("Less of this", f"calm:{msg.rid}:less")]]
        if r is not None and r.fold and self._fold(msg, rec):
            return "folded"
        self._insert({**rec, "state": "sent", "budgeted": 1 if counted else 0})
        return "send"

    def _fold(self, msg: Message, rec: dict) -> bool:
        """A kind that folds (updates.done) came earlier today: this one says "(and N earlier today)". On Telegram the
        first of them is changed in place to it (True: nothing new is sent); otherwise it comes as a new message."""
        with self._db() as db:
            rows = db.execute(
                "select ref from sent where day=? and why=? and state='sent' order by ts, rowid",
                (rec["day"], rec["why"]),
            ).fetchall()
        if not rows:
            return False
        msg.text = f"{msg.text.rstrip().rstrip('.')} (and {len(rows)} earlier today)."
        rec["text"] = msg.text[:300]
        ref = next((x[0] for x in rows if x[0]), None)
        if ref is None or not self.app.notifier.edit(ref, msg):
            return False
        self._insert({**rec, "state": "sent", "budgeted": 0, "ref": ref})
        self.app.events.emit("calm_folded", why=rec["why"], earlier=len(rows))
        return True

    def _tell_limit(self, t: dt.datetime) -> None:
        """The first message the daily limit holds today: one line says so at once, with what you can do. Never
        fails the message it's about."""
        day = t.date().isoformat()
        try:
            with self._lock:
                st = jload(self.state_file, {}) or {}
                if st.get("limit_told") == day:
                    return
                st["limit_told"] = day
                jsave(self.state_file, st)
            lim, n = self.day_limit(), self.limit("messages", 6)
            if lim <= 0:  # nothing by itself during the day is what you chose
                return
            came = "messages that came by themselves" if lim != 1 else "message that came by itself"
            text = (
                f"That's today's {lim} {came}. The rest wait for the evening bundle at "
                f"{self.evening_at(t.date()):%H:%M}, which lists each one."
            )
            if lim != n:
                text += f" (Today is a lighter day: half the usual {n}.)"
            self.app.notify(
                text,
                kind="info",
                why="calm.limit",
                buttons=[
                    [("Send them as they come today", f"calm:{day}:flow")],
                    [(f"Raise to {n * 2}", f"calm:{day}:raise"), ("Fine", f"calm:{day}:fine")],
                ],
            )
            self.app.events.emit("calm_limit_told", limit=lim)
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"limit notice: {type(e).__name__}: {e}"[:200])

    def release(self, cap: int | None = None) -> int:
        """Today's messages the daily limit held go out now, in the order they came, with Why? and Less of this
        (cap: only while today's count is under it). A question dealt with meanwhile doesn't. How many went."""
        from kurooto.core.ask import OPEN
        from kurooto.core.notify import Message

        day = now().date().isoformat()
        with self._db() as db:
            rows = db.execute(
                "select * from sent where state='held' and held='budget' and day=? order by ts, rowid", (day,)
            ).fetchall()
        n = 0
        for rec in (dict(x) for x in rows):
            if cap is not None and self._count(day) >= cap:
                break
            if rec.get("map_kind") == "ask":
                q = self.app.ask.get(rec.get("map_ref") or "")
                if not q or q.get("status") not in OPEN:
                    with self._db() as db:
                        db.execute("update sent set state='settled', msg=null where id=?", (rec["id"],))
                    continue
            try:
                body = json.loads(rec.get("msg") or "{}")
                m = Message(**{k: v for k, v in body.items() if k in Message.__dataclass_fields__})
                m.talked = body.get("talked") or ""  # type: ignore[attr-defined]  # (0.9.1) Calm.talked, for recheck
            except (ValueError, TypeError):
                m = Message(rec.get("text") or "", kind=rec.get("kind") or "info")
            m2 = recheck(self.app, m)  # (0.9.0) what changed meanwhile, said with it
            if m2 is None:
                with self._db() as db:
                    db.execute("update sent set state='settled', msg=null where id=?", (rec["id"],))
                continue
            m = m2
            with self._db() as db:
                db.execute("update sent set state='sent', budgeted=1, msg=null where id=?", (rec["id"],))
            m.rid = rec["id"]
            m.extra = [[("Why?", f"calm:{m.rid}:why"), ("Less of this", f"calm:{m.rid}:less")]]
            try:
                self.app.notifier.release(m)
            except Exception as e:
                self.app.events.emit("calm_failed", error=f"release: {type(e).__name__}: {e}"[:200])
            n += 1
        if n:
            self.app.events.emit("calm_released", items=n)
        return n

    def delivered(self, rid: str, ref) -> None:
        """The Telegram message id, so Why? and Less of this can answer under it."""
        if ref is None:
            return
        try:
            with self._db() as db:
                db.execute("update sent set ref=? where id=?", (str(ref), rid))
        except sqlite3.Error as e:
            self.app.events.emit("calm_failed", error=f"delivered: {e}"[:200])

    def call_ok(
        self, why: str | None, key: str = "", alarm: bool = False, due: str | None = None, reason: str = ""
    ) -> bool:
        """Before a call rings: True to ring. No number limit unless notify.calm.calls is set, and then only calls you
        answered count. The alarm, calls you asked for and a deadline under 12 hours away always ring; the same call
        again (its repeat after a miss) isn't counted twice; a matter you declined stays quiet until the next day
        starts. A refusal is kept with why (held_calls)."""
        if not self.on() or alarm or not why:
            return True
        try:
            r = self.reason(why)
            if why == ASKED or self.exempt(why, due=due):
                self._rang_anyway(key)
                return True
            t = now()
            day = self.call_day(t)
            with self._db() as db:
                rows = db.execute(
                    "select item, state from sent where day=? and kind='ring' and state in ('rang','declined')", (day,)
                ).fetchall()
            cause = ""
            if key and self.s("decline_settles", True):
                if any(x["state"] == "declined" and _matter(x["item"]) == _matter(key) for x in rows):
                    cause = "declined"
            if not cause and key and any(x["state"] == "rang" and x["item"] == key[:120] for x in rows):
                return True
            feature = r.owner if r else why.split(".")[0]
            if not cause:
                keep = self.exam_keep()
                lim = self.call_limit()
                if keep is not None and feature not in keep:
                    cause = "exams"
                elif lim is not None and self._count(day, kind="ring") >= lim:
                    cause = "limit"
            if cause:
                self.call_held(why, key, reason, cause)
                return False
            self._insert(self._ring_row(why, key, t, state="rang", budgeted=1))
            return True
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"call: {type(e).__name__}: {e}"[:200])
            return True

    def _rang_anyway(self, key: str) -> None:
        """A call that always rings (you asked, a deadline close by) takes its matter off today's held list."""
        if not key or not self.db_file.exists():
            return
        with self._db() as db:
            db.execute(
                "update sent set state='call_called' where day=? and kind='ring' and item=? and state='call_held'",
                (self.call_day(), key[:120]),
            )

    def _ring_row(self, why: str, key: str, t: dt.datetime, **extra) -> dict:
        r = self.reason(why)
        return {
            "id": "c" + uuid.uuid4().hex[:10],
            "ts": t.timestamp(),
            "day": self.call_day(t),
            "why": why,
            "setting": (r.setting if r else "") or "",
            "feature": r.owner if r else why.split(".")[0],
            "item": (key or "")[:120],
            "kind": "ring",
            **extra,
        }

    def call_held(self, why: str | None, key: str, reason: str, cause: str) -> None:
        """A call Kurooto would have placed by itself didn't ring, and why ("limit", "exams", "declined", "gate",
        "muted", "busy", or the plain reason: a class, focus, asleep...), for /calls and the dashboard. Calls you
        asked for aren't recorded. Never fails the call it's about."""
        r = self.reason(why)
        if not self.on() or not why or why == ASKED or (r is not None and r.exempt == "own") or why == "alarm.ring":
            return
        try:
            t = now()
            item = (key or "")[:120]
            with self._db() as db:
                last = db.execute(
                    "select state, held from sent where day=? and kind='ring' and item=? and why=? "
                    "order by ts desc, rowid desc limit 1",
                    (self.call_day(t), item, why),
                ).fetchone()
            if last and last["state"] == "call_held" and last["held"] == cause:
                return  # tried again for the same reason: one line
            self._insert(
                self._ring_row(why, key, t, state="call_held", held=cause, text=(reason or "")[:300], budgeted=0)
            )
            self.app.events.emit("calm_call_held", why=why, held=cause[:40])
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"held call: {type(e).__name__}: {e}"[:200])

    def call_result(self, key: str, outcome: str) -> None:
        """How a self-started call went: "answered" (it counts against a number limit) or "declined" (its matter is
        settled for the day). A miss needs nothing: it uses up nothing."""
        if not self.on() or not key or outcome not in ("answered", "declined"):
            return
        try:
            t = now().timestamp()
            with self._db() as db:
                row = db.execute(
                    "select id from sent where kind='ring' and item=? and state in ('rang','declined') and ts>=? "
                    "order by ts desc, rowid desc limit 1",
                    (key[:120], t - 12 * 3600),
                ).fetchone()
                if row is None:
                    return
                if outcome == "answered":
                    db.execute("update sent set state='rang', answered=? where id=?", (t, row["id"]))
                else:
                    db.execute("update sent set state='declined' where id=? and answered is null", (row["id"],))
        except sqlite3.Error as e:
            self.app.events.emit("calm_failed", error=f"call result: {e}"[:200])

    def allow_again(self, key: str) -> None:
        """You moved or booked this matter yourself after declining it: it may ring again."""
        if not self.on() or not self.db_file.exists():
            return
        try:
            with self._db() as db:
                db.execute(
                    "update sent set state='declined_lifted' where day=? and kind='ring' and item=? "
                    "and state='declined'",
                    (self.call_day(), key[:120]),
                )
        except sqlite3.Error as e:
            self.app.events.emit("calm_failed", error=f"allow again: {e}"[:200])

    def held_calls(self) -> list[dict]:
        """Today's self-started calls that didn't ring (and haven't rung since), oldest first: id, at, key, reason
        (what the call was about) and cause (why not, in plain words)."""
        if not self.on() or not self.db_file.exists():
            return []
        with self._db() as db:
            rows = db.execute(
                "select id, ts, item, why, state, held, text from sent where day=? and kind='ring' order by ts, rowid",
                (self.call_day(),),
            ).fetchall()
        out: dict[str, dict] = {}
        for x in rows:
            m = _matter(x["item"]) or x["id"]
            if x["state"] == "call_held":
                out[m] = {
                    "id": x["id"],
                    "at": float(x["ts"]),
                    "key": x["item"] or "",
                    "reason": x["text"] or self.title_of(str(x["why"]).split(".")[0]),
                    "cause": CALL_CAUSE.get(x["held"] or "", x["held"] or CALL_CAUSE["limit"]),
                }
            elif x["state"] in ("rang", "declined", "declined_lifted", "call_called"):
                out.pop(m, None)  # it rang after all
        return sorted(out.values(), key=lambda r: r["at"])

    def held_cause(self, key: str) -> str:
        """The last reason ("limit", "exams", "declined", "gate"...) a call with this key didn't ring today; ""."""
        if not self.on() or not self.db_file.exists():
            return ""
        with self._db() as db:
            row = db.execute(
                "select held from sent where day=? and kind='ring' and item=? and state='call_held' "
                "order by ts desc, rowid desc limit 1",
                (self.call_day(), (key or "")[:120]),
            ).fetchone()
        return str(row["held"] or "") if row else ""

    def held_call(self, rid: str) -> dict | None:
        """One of held_calls(), by id (Call now)."""
        return next((r for r in self.held_calls() if r["id"] == rid), None)

    def held_call_placed(self, rid: str) -> None:
        with self._db() as db:
            db.execute("update sent set state='call_called' where id=? and state='call_held'", (rid,))

    def call_lines(self) -> list[str]:
        """held_calls() as lines ("23:15 Night check-in: you declined it earlier")."""
        return [
            f"{dt.datetime.fromtimestamp(r['at']):%H:%M} {r['reason'][:80]}: {r['cause']}" for r in self.held_calls()
        ]

    def speak_ok(self, why: str, about: str = "") -> bool:
        """Before Kurooto says something aloud by itself (Face presence's greeting): True to speak now. The same rules
        as a message (on, the stopped list, exam season, a quiet week, Fewer, a window), except that what would wait
        for the evening is simply not said: a greeting at 20:00 is no use. Recorded (kind 'spoken', state 'spoken' or
        'skipped', held = why) for Why? and the monthly look; never the words. Anything going wrong: True (the
        availability rules already ran)."""
        if not self.on():
            return True
        try:
            t = now()
            r = self.reason(why)
            feature = r.owner if r else why.split(".")[0]
            rec = {
                "id": "s" + uuid.uuid4().hex[:10],
                "ts": t.timestamp(),
                "day": t.date().isoformat(),
                "why": why,
                "setting": (r.setting if r else "") or "",
                "feature": feature,
                "about": (about or "")[:200],
                "kind": "spoken",
                "text": "",
                "buttons": "[]",
                "budgeted": 0,
            }
            if why in (self.s("stopped") or []):
                self._insert({**rec, "state": "skipped", "held": "stopped"})
                self.app.events.emit("calm_stopped", why=why)
                return False
            wait = self._wait(why, feature, t, counted=r.counted if r else True) if self.rules_apply(r) else ""
            if wait:
                self._insert({**rec, "state": "skipped", "held": wait})
                return False
            self._insert({**rec, "state": "spoken"})
            return True
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"spoken: {type(e).__name__}: {e}"[:200])
            return True

    def voice_stop(self, why: str) -> bool:
        """(0.9.0, notify.calm.voice_stops) You told it off aloud ("stop", "shut up") over something it said by itself
        (`why`: face.greet, voice.read_all, an add-on's line): one counted mark (kind 'spoken', state 'told_off'), never
        the words. It applies nothing itself; after STOPS_PROPOSE marks of one kind in STOPS_DAYS days, one message
        offers to stop that kind (calm:<why>:apply, Undo kept; :no keeps them), at most once in STOPS_DAYS days. True
        when it offered."""
        if not self.on() or not self.s("voice_stops", True) or not why or why == ASKED:
            return False
        try:
            t = now()
            r = self.reason(why)
            self._insert(
                {
                    "id": "s" + uuid.uuid4().hex[:10], "ts": t.timestamp(), "day": t.date().isoformat(), "why": why,
                    "setting": (r.setting if r else "") or "", "feature": r.owner if r else why.split(".")[0],
                    "about": "", "kind": "spoken", "text": "", "buttons": "[]", "budgeted": 0, "state": "told_off",
                    "held": "",
                }
            )  # fmt: skip
            self.app.events.emit("calm_told_off", why=why)
            since = t.timestamp() - STOPS_DAYS * 86400
            with self._db() as db:
                n = db.execute(
                    "select count(*) from sent where why=? and kind='spoken' and state='told_off' and ts>=?",
                    (why, since),
                ).fetchone()[0]
            if n < STOPS_PROPOSE or r is None or r.stop is None or why in (self.s("stopped") or []):
                return False
            with self._lock:
                st = jload(self.state_file, {}) or {}
                asked = st.setdefault("voice_stops", {})
                if float(asked.get(why) or 0) >= since:
                    return False
                asked[why] = t.timestamp()
                jsave(self.state_file, st)
            self.app.notify(
                f"You've told me to stop {n} times lately when I spoke up by myself ({r.what}). Stop these?",
                kind="question",
                why="calm.voice_stops",
                buttons=[[("Stop these", f"calm:{why}:apply"), ("Keep them", f"calm:{why}:no")]],
            )
            return True
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"told off: {type(e).__name__}"[:200])
            return False

    def hold(self, text: str, why: str | None, held: str = "calls", **kw) -> None:
        """Straight into the evening bundle (a call that wasn't placed; held "workspace": a message that kept losing at
        Brain's door for hours, mind/workspace.py)."""
        from kurooto.core.notify import Message

        msg = Message(text, why=why, **kw)
        t = now()
        r = self.reason(why)
        body = {k: v for k, v in msg.__dict__.items() if k not in ("rid", "extra")}
        body["buttons"] = _jsonable(msg.buttons)
        self._insert(
            {
                "id": "n" + uuid.uuid4().hex[:10],
                "ts": t.timestamp(),
                "day": t.date().isoformat(),
                "why": why or "",
                "setting": (r.setting if r else "") or "",
                "feature": r.owner if r else "",
                "kind": msg.kind,
                "title": (msg.title or "")[:120],
                "text": text[:300],
                "state": "held",
                "held": held if held in HELD else "calls",
                "buttons": "[]",
                "budgeted": 0,
                "msg": json.dumps(body, ensure_ascii=False, default=str),
            }
        )

    # --------------------------------------------------------------------------------- answered or not
    def touched(self, button: str | None = None, map_kind: str | None = None, map_ref=None) -> None:
        """You tapped a button on one of these messages, or replied to it: it counts as answered (for the monthly
        suggestion). Why? and Less of this don't count."""
        if not self.on() or (button and button.startswith("calm:")):
            return
        since = (now() - dt.timedelta(days=KEEP_DAYS)).timestamp()
        try:
            with self._db() as db:
                if button:
                    row = db.execute(
                        "select id from sent where ts>=? and instr(buttons, ?)>0 and answered is null "
                        "order by ts desc, rowid desc limit 1",
                        (since, json.dumps(button)),
                    ).fetchone()
                elif map_kind:
                    row = db.execute(
                        "select id from sent where ts>=? and map_kind=? and map_ref=? and answered is null "
                        "order by ts desc, rowid desc limit 1",
                        (since, map_kind, str(map_ref or "")),
                    ).fetchone()
                else:
                    return
                if row:
                    db.execute("update sent set answered=? where id=?", (now().timestamp(), row[0]))
        except sqlite3.Error as e:
            self.app.events.emit("calm_failed", error=f"touched: {e}"[:200])

    # ---------------------------------------------------------------------------------- the evening bundle
    def start(self) -> None:
        sch = self.app.scheduler
        sch.action("calm.tick", lambda p: self.tick())
        sch.every("calm:tick", "every 5m", "calm.tick", module="calm", misfire="coalesce")

    def tick(self) -> dict:
        """Every few minutes: once it's evening, the bundle (and the monthly suggestion, when it's time)."""
        t = now()
        if self.app.settings.get("notify.respect_phone_dnd"):  # (0.9.0) Do Not Disturb over: what waited for it goes
            with contextlib.suppress(Exception):
                self.app.notifier.flush_dnd()
        st = jload(self.state_file, {}) or {}
        out: dict = {}
        if t >= self.evening_at(t.date()) and st.get("bundle_day") != t.date().isoformat():
            if self._bedside_hold():  # (0.9.1, night_bedside) in bed already: it waits for bedside mode to close
                if st.get("bundle_held") != t.date().isoformat():
                    st["bundle_held"] = t.date().isoformat()
                    jsave(self.state_file, st)
                    self.app.events.emit("calm_bundle_held", why="bedside")
                return out
            st["bundle_day"] = t.date().isoformat()
            st.pop("bundle_held", None)
            jsave(self.state_file, st)
            out["bundled"] = self.bundle()
            out["suggested"] = self.monthly()
            self.prune()
        elif st.get("bundle_held") and not self._bedside_hold():  # (0.9.1) bedside mode closed: last night's comes
            st.pop("bundle_held", None)
            jsave(self.state_file, st)
            out["bundled"] = self.bundle()
        return out

    def _bedside_hold(self) -> bool:
        """(0.9.1, notify.calm.night_bedside, off) Bedside mode is open on the paired phone (phone.bedside.signal,
        said within 12 hours): the evening bundle waits."""
        if not self.s("night_bedside", False):
            return False
        calls = self.app.modules.get("calls")
        try:
            return bool(calls is not None and self.app.is_on("calls") and calls.chat.bedside())
        except Exception:
            return False

    def held(self) -> list[dict]:
        with self._db() as db:
            rows = db.execute("select * from sent where state='held' order by ts, rowid").fetchall()
        return [dict(r) for r in rows]

    def talked(self, items: set[str], said: str, settle: bool = False, words: str = "") -> int:
        """(0.9.1, L29) A call or a talk at the desk went over these items (ws_item "deadline:<id>", "class:<slug>"...):
        each held message about one is marked "talked through <said>" (said: "on your 17:00 call"), which recheck adds
        to it when it goes out and the Waiting page shows with Settled; words: your own lines, where what a message is
        about ("Linear Algebra") said counts too. settle (calls.settle_messages): those held messages are settled
        instead, as if dealt with. How many."""
        words = " ".join(words.lower().split())
        if not items and not words:
            return 0
        n = 0
        for rec in self.held():
            try:
                body = json.loads(rec.get("msg") or "{}")
            except ValueError:
                continue
            ws = str(body.get("ws_item") or "")
            if not ws and body.get("map_kind") == "deadline" and body.get("map_ref"):
                ws = f"deadline:{body['map_ref']}"
            about = " ".join(str(rec.get("about") or "").lower().split())
            named = len(about) >= 4 and about in words  # what it's about, said in your own words on the call
            if ws not in items and str(rec.get("item") or "") not in items and not named:
                continue
            with self._db() as db:
                if settle:
                    db.execute("update sent set state='settled', msg=null where id=?", (rec["id"],))
                else:
                    body["talked"] = said
                    db.execute("update sent set msg=? where id=?", (json.dumps(body, ensure_ascii=False), rec["id"]))
            n += 1
        if n:
            self.app.events.emit("calm_talked", items=n, settled=settle)
        return n

    def settle(self, rid: str) -> bool:
        """(0.9.1) Settled on the Waiting page: a held message that was talked through doesn't go out."""
        with self._db() as db:
            cur = db.execute("update sent set state='settled', msg=null where id=? and state='held'", (rid,))
            return cur.rowcount > 0

    def held_rows(self) -> list[dict]:
        """(0.9.1) What waits, for the dashboard's Waiting page and the being's held count (the same list Today counts):
        each held message's id, title, full text, why it waits in words, and when; a question answered meanwhile is
        left out. Send now (send_held) sends them all."""
        from kurooto.core.ask import OPEN

        out = []
        for rec in self.held():
            if rec.get("map_kind") == "ask":
                q = self.app.ask.get(rec.get("map_ref") or "")
                if not q or q.get("status") not in OPEN:
                    continue
            try:
                body = json.loads(rec.get("msg") or "{}")
            except ValueError:
                body = {}
            out.append(
                {
                    "id": rec["id"],
                    "title": str(body.get("title") or rec.get("title") or ""),
                    "text": str(body.get("text") or rec.get("text") or ""),
                    "waits": HELD.get(rec.get("held") or "", "it waits for the evening"),
                    "at": float(rec.get("ts") or 0),
                    "map_kind": rec.get("map_kind") or "",
                    "map_ref": rec.get("map_ref") or "",
                    "talked": str(body.get("talked") or ""),
                }
            )
        return out

    def bundle(self) -> int:
        """What waited today, as one message (its buttons numbered by item); files come after it. The phone app
        gets the waiting questions one by one, as it would have."""
        from kurooto.core.ask import OPEN
        from kurooto.core.notify import Message

        items, settled = [], []
        for rec in self.held():
            if rec.get("map_kind") == "ask":  # a question answered meanwhile (/q, a call) or expired: not again
                q = self.app.ask.get(rec.get("map_ref") or "")
                if not q or q.get("status") not in OPEN:
                    settled.append(rec["id"])
                    continue
            try:
                body = json.loads(rec.get("msg") or "{}")
                m = Message(**{k: v for k, v in body.items() if k in Message.__dataclass_fields__})
                m.talked = body.get("talked") or ""  # type: ignore[attr-defined]  # (0.9.1) Calm.talked, for recheck
            except (ValueError, TypeError):
                m = Message(rec.get("text") or "", kind=rec.get("kind") or "info")
            m2 = recheck(self.app, m)  # (0.9.0) what changed since it waited: said with it, or left out ("drop")
            if m2 is None:
                settled.append(rec["id"])
                continue
            items.append((rec, m2))
        if settled:
            with self._db() as db:
                db.executemany("update sent set state='settled', msg=null where id=?", [(x,) for x in settled])
        if not items:
            return 0
        exams = any(rec.get("held") == "exams" for rec, _ in items)
        lim = self.day_limit()
        held: dict[str, int] = {}
        for rec, _ in items:
            held[rec.get("held") or ""] = held.get(rec.get("held") or "", 0) + 1
        why = {k: BUNDLED.get(k, "over the limit").format(lim=lim) for k in held}
        head = f"This evening's bundle: {len(items)} message{'s' if len(items) != 1 else ''} that waited"
        if len(held) == 1:
            head += f", {why[next(iter(held))]}"
        else:
            head += " (" + "; ".join(f"{n} {why[k]}" for k, n in held.items()) + ")"
        head += ". /calm changes the limit."
        if not self.app.settings.get("notify.calm.bundle_one"):  # (0.8.17) each one by itself, its buttons its own
            self.app.notify(head, kind="info", why="calm.bundle")
            for _, m in items:
                self.app.notify(
                    m.text,
                    kind=m.kind,
                    why="calm.bundle",
                    title=m.title,
                    buttons=m.buttons,
                    map_kind=m.map_kind,
                    map_ref=m.map_ref,
                    file=m.file,
                )
            ids = [(rec["id"],) for rec, _ in items]
            with self._db() as db:
                db.executemany("update sent set state='bundled', msg=null where id=?", ids)
            self.app.events.emit("calm_bundle", items=len(items), exams=exams)
            return len(items)
        parts: list[tuple[list[str], list, list]] = [([head], [], [])]
        for i, (_rec, m) in enumerate(items, 1):
            body = f"{m.title}: {m.text}" if m.title else m.text
            line = f"{i}. {body}"
            if len(line) > 1200:
                line = line[:1200] + "…"
            lines, rows, maps = parts[-1]
            if sum(len(x) + 2 for x in lines) + len(line) > BUNDLE_CHARS:
                parts.append(([], [], []))
                lines, rows, maps = parts[-1]
            lines.append(line)
            for row in m.buttons or []:
                rows.append([(f"{i}: {b[0]}"[:60], b[1]) for b in row if isinstance(b, (list, tuple)) and len(b) == 2])
            if m.map_kind:
                maps.append((m.map_kind, m.map_ref))
        for lines, rows, maps in parts:
            one = maps[0] if len(maps) == 1 else (None, None)
            self.app.notify(
                "\n\n".join(lines),
                kind="info",
                why="calm.bundle",
                buttons=rows[:40] or None,
                map_kind=one[0],
                map_ref=one[1],
            )
        app_ch = self.app.notifier.channels.get("app")
        kinds = self.app.settings.get("notify.app_kinds") or []
        for _, m in items:
            if m.file:
                self.app.notify(m.text, kind=m.kind, file=m.file, why="calm.bundle")
            if app_ch is not None and m.kind in kinds:
                try:
                    app_ch(m)
                except Exception as e:
                    self.app.events.emit("notify_failed", channel="app", error=str(e)[:200])
        with self._db() as db:
            db.executemany("update sent set state='bundled', msg=null where id=?", [(rec["id"],) for rec, _ in items])
        self.app.events.emit("calm_bundle", items=len(items), exams=exams)
        return len(items)

    def prune(self) -> None:
        cutoff = (now() - dt.timedelta(days=KEEP_DAYS)).timestamp()
        with self._db() as db:
            db.execute("delete from sent where ts<? and state!='held'", (cutoff,))
        undo = jload(self.undo_file, {}) or {}
        keep = {k: v for k, v in undo.items() if float(v.get("at") or 0) >= cutoff}
        if len(keep) != len(undo):
            jsave(self.undo_file, keep)

    def forget(self, lo: float, hi: float) -> int:
        """(retention) The words of messages recorded in [lo, hi) go; when, why and whether you answered stay for
        their 45 days. A message still waiting for the evening keeps its words until then. How many."""
        with self._db() as db:
            return db.execute(
                "update sent set text='', title='' where ts>=? and ts<? and state!='held' "
                "and (coalesce(text,'')!='' or coalesce(title,'')!='')",
                (lo, hi),
            ).rowcount

    # ------------------------------------------------------------------------------------------ Why?
    def title_of(self, feature: str) -> str:
        m = self.app.modules.get(feature)
        return m.title if m is not None else TITLES.get(feature, feature.replace("_", " ").title())

    def why_text(self, rec: dict | None) -> str:
        if rec is None:
            return f"I don't have a record of that message any more (they're kept {KEEP_DAYS} days)."
        if not rec.get("why"):
            return (
                "No reason recorded for that message: whatever sent it didn't say why (Kurooto's own features "
                "always do, so it came from an add-on or a script)."
            )
        r = self.reason(rec["why"])
        if r is None:
            return f"Its reason is {rec['why']!r} (an add-on's own; nothing more was recorded)."
        lines = [f"Why: {self.title_of(r.owner)}, {r.what}."]
        if rec.get("about"):
            lines.append(f"About: {rec['about']}.")
        key = rec.get("setting") or r.setting
        if key:
            sec = key.split(".")[0]
            where = self.title_of(sec) if sec in self.app.modules else sec.title()
            lines.append(f"Setting: {key} = {json.dumps(self.app.settings.get(key))} (Settings → {where}).")
        elif r.stop == MUTE:
            lines.append("Setting: none of its own; Less of this → Stop turns these off (notify.calm.stopped).")
        if rec.get("exempt"):
            lines.append(f"It always comes: {EXEMPT[rec['exempt']]}.")
        elif rec.get("state") == "bundled":
            lines.append(f"It waited for the evening bundle ({HELD.get(rec.get('held') or '', 'over the limit')}).")
        sent = dt.datetime.fromtimestamp(float(rec["ts"]))
        t = self.today()
        lines.append(f"Sent {sent:%a %H:%M}. Today: {t['messages']} of {t['messages_max']} messages.")
        from kurooto.mind import records  # (Brain, 0.8.14) what its gate and door did, and what it expected

        lines += records.why_lines(self.app, rec["id"])
        return "\n".join(lines)

    # ------------------------------------------------------------------------------------- Less of this
    def options(self, rec: dict) -> list[tuple[str, str, Change]]:
        """(act, label, change) for each Less-of-this action this message's kind has."""
        r = self.reason(rec.get("why"))
        if r is None or r.exempt or rec.get("exempt"):
            return []
        out: list[tuple[str, str, Change]] = []
        stop = self._change(r, r.stop, rec, "stop")
        if stop is not None:
            out.append(("stop", "Stop", stop))
        if not self.rules_apply(r):  # (0.9.0) Fewer and Another time would do nothing for it: only Stop
            return out
        fewer = self._change(r, r.fewer, rec, "fewer")
        if fewer is not None:
            out.append(("fewer", "Fewer", fewer))
        if r.later and r.id not in (self.s("evening") or []):
            later = list(self.s("evening") or [])
            said = f"they wait for the evening bundle ({self.evening_at():%H:%M})"
            out.append(("later", "Another time", Change(said, key="notify.calm.evening", value=[*later, r.id])))
        return out

    def _change(self, r: Reason, spec, rec: dict, act: str) -> Change | None:
        if spec is None:
            return None
        if spec == MUTE:
            stopped = list(self.s("stopped") or [])
            if r.id in stopped:
                return None
            return Change(f"no more {r.plural}", key="notify.calm.stopped", value=[*stopped, r.id])
        if spec == FEATURE:
            if not self.app.is_on(r.owner):
                return None
            return Change(f"turns off {self.title_of(r.owner)}", module=r.owner)
        if spec == DAILY:
            fewer = dict(self.s("fewer") or {})
            if fewer.get(r.id) == 1:
                return None
            return Change(
                "at most one a day; the rest wait for the evening", key="notify.calm.fewer", value={**fewer, r.id: 1}
            )
        try:
            return spec(self.app, rec)
        except Exception as e:
            self.app.events.emit("calm_failed", error=f"{act} {r.id}: {e}"[:200])
            return None

    def less_text(self, rec: dict) -> tuple[str, list | None]:
        r = self.reason(rec.get("why"))
        if r is None:
            return self.why_text(rec) + "\nThere's no setting to turn down for it.", None
        if r.exempt or rec.get("exempt"):
            ex = rec.get("exempt") or r.exempt
            return f"These always come ({EXEMPT.get(ex, ex)}), so there's nothing to turn down here.", None
        opts = self.options(rec)
        if not opts:
            return f"Nothing left to turn down for {r.plural}.", None
        lines = [f"Less of these: {r.plural}."] + [f"{label}: {c.said}." for _, label, c in opts]
        return "\n".join(lines), [[(label, f"calm:{rec['id']}:{act}") for act, label, _ in opts]]

    def apply(self, c: Change, why: str = "") -> tuple[bool, str, str | None]:
        """Make one change; (ok, what happened, undo id)."""
        if c.module:
            ok, said = self.app.disable(c.module)
            if not ok:
                return False, said, None
            undo = {"module": c.module}
        else:
            had, old = self._raw(c.key)
            self.app.settings.set(c.key, c.value)
            undo = {"key": c.key, "had": had, "old": old}
        uid = "u" + uuid.uuid4().hex[:8]
        store = jload(self.undo_file, {}) or {}
        store[uid] = {**undo, "said": c.said, "why": why, "at": now().timestamp()}
        jsave(self.undo_file, dict(list(store.items())[-200:]))
        self.app.events.emit("calm_less", why=why, key=c.key or c.module)
        return True, c.said, uid

    def _raw(self, key: str) -> tuple[bool, Any]:
        """Your own value for a setting (not the default), and whether there is one."""
        cur: Any = self.app.settings.user()
        for k in key.split("."):
            if not isinstance(cur, dict) or k not in cur:
                return False, None
            cur = cur[k]
        return True, cur

    def undo(self, uid: str) -> str:
        store = jload(self.undo_file, {}) or {}
        u = store.pop(uid, None)
        if u is None:
            return "That can't be undone any more."
        if u.get("module"):
            ok, said = self.app.enable(u["module"])
            if not ok:
                return f"Couldn't turn it back on: {said}"
        elif u.get("had"):
            self.app.settings.set(u["key"], u.get("old"))
        else:
            self.app.settings.reset(u["key"])
        jsave(self.undo_file, store)
        self.app.events.emit("calm_undo", why=u.get("why", ""))
        return f'Undone: back to how it was before "{u.get("said", "that change")}".'

    # ---------------------------------------------------------------------------------------- buttons
    def button(self, ref: str, act: str) -> str:
        """calm:<record>:why|less|stop|fewer|later, calm:<undo>:undo, calm:<reason>:apply|no|unstop."""
        if act == "undo":
            text = self.undo(ref)
            self._say(text, None)
            return text[:190]
        if act in ("apply", "no", "unstop"):
            return self._by_reason(ref, act)
        if act in ("flow", "raise", "fine"):
            return self._limit_button(ref, act)
        rec = self.get(ref)
        if rec is None:
            return self.why_text(None)[:190]
        if act == "why":
            _, buttons = self.less_text(rec)
            self._say(self.why_text(rec), [[("Less of this", f"calm:{ref}:less")]] if buttons else None, rec)
            return "Why it came: below."
        if act == "less":
            text, buttons = self.less_text(rec)
            self._say(text, buttons, rec)
            return "Pick one below." if buttons else text[:190]
        opt = next((c for a, _, c in self.options(rec) if a == act), None)
        if opt is None:
            return "That's already done, or not possible any more."
        ok, said, uid = self.apply(opt, rec.get("why") or "")
        if not ok:
            return said[:190]
        self._say(f"Done: {said}.", [[("Undo", f"calm:{uid}:undo")]], rec)
        return f"Done: {said}."[:190]

    def _limit_button(self, day: str, act: str) -> str:
        """The buttons under the line that says the day's limit was reached."""
        if act == "fine":
            return f"OK, they come at {self.evening_at():%H:%M}."
        if act == "flow":
            if day != now().date().isoformat():
                return "That was about an earlier day; today's limit holds as usual."
            with self._lock:
                st = jload(self.state_file, {}) or {}
                st["flow_day"] = day
                jsave(self.state_file, st)
            self.app.events.emit("calm_flow", day=day)
            n = self.release()
            said = f"Today they come as they happen{f'; the {n} that waited are below' if n else ''}."
            return said[:190]
        n = self.limit("messages", 6)
        if n <= 0:
            return "There's no limit to raise: /calm 6 sets one."
        c = Change(f"up to {n * 2} messages a day by themselves (was {n})", key="notify.calm.messages", value=n * 2)
        ok, said, uid = self.apply(c, "calm.limit")
        if not ok:
            return said[:190]
        out = self.release(cap=self.day_limit()) if day == now().date().isoformat() else 0
        more = f" {out} that waited come now." if out else ""
        self._say(f"Done: {said}.{more}", [[("Undo", f"calm:{uid}:undo")]])
        return f"Done: {said}."[:190]

    def _say(self, text: str, buttons, rec: dict | None = None) -> None:
        ref = rec.get("ref") if rec else None
        reply = int(ref) if ref and str(ref).isdigit() else None
        self.app.notify(text, kind="info", why=ASKED, buttons=buttons, reply_to=reply)

    def _by_reason(self, why: str, act: str) -> str:
        r = self.reason(why)
        if r is None:
            return "That kind of message isn't known any more."
        if act == "unstop":
            stopped = [x for x in (self.s("stopped") or []) if x != why]
            self.app.settings.set("notify.calm.stopped", stopped)
            return f"{r.plural[:1].upper()}{r.plural[1:]} come again."[:190]
        st = jload(self.state_file, {}) or {}
        if act == "no":
            st.setdefault("declined", {})[why] = now().timestamp()
            jsave(self.state_file, st)
            self.app.events.emit("calm_suggestion", why=why, answer="no")
            return "OK, they stay."
        rec = self._latest(why)
        stop = self._change(r, r.stop, rec or {"why": why, "setting": r.setting}, "stop")
        if stop is None:
            return "That's already off."
        ok, said, uid = self.apply(stop, why)
        self.app.events.emit("calm_suggestion", why=why, answer="apply")
        if not ok:
            return said[:190]
        self._say(f"Done: {said}.", [[("Undo", f"calm:{uid}:undo")]])
        return f"Done: {said}."[:190]

    def _latest(self, why: str) -> dict | None:
        with self._db() as db:
            row = db.execute("select * from sent where why=? order by ts desc, rowid desc limit 1", (why,)).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------------------- the monthly look
    def answer_rates(self, days: int = 30) -> list[dict]:
        """Per kind of question you're meant to answer: how many came in `days` days, and how many you answered."""
        since = (now() - dt.timedelta(days=days)).timestamp()
        with self._db() as db:
            rows = db.execute(
                "select why, count(*), sum(answered is not null), min(ts) from sent where ts>=? and "
                "state in ('sent','bundled') and (buttons!='[]' or map_kind!='') and why!='' group by why",
                (since,),
            ).fetchall()
        return [{"why": w, "n": int(n), "answered": int(a or 0), "first": float(f)} for w, n, a, f in rows]

    def monthly(self) -> str | None:
        """Once a month: the kind of question you answered least (8 or more, a fifth or fewer answered), and
        whether to turn it off. Returns the reason id it asked about."""
        if not self.on() or not self.s("monthly", True):
            return None
        t = now().timestamp()
        st = jload(self.state_file, {}) or {}
        if t - float(st.get("suggested_at") or 0) < SUGGEST_EVERY_DAYS * 86400:
            return None
        with self._db() as db:
            first = db.execute("select min(ts) from sent").fetchone()[0]
        if first is None or t - float(first) < (SUGGEST_EVERY_DAYS - 2) * 86400:
            return None  # a month of records first
        declined = st.get("declined") or {}
        best = None
        for row in self.answer_rates():
            r = self.reason(row["why"])
            if r is None or not r.suggest or row["n"] < SUGGEST_MIN or row["answered"] > SUGGEST_RATIO * row["n"]:
                continue
            if t - float(declined.get(row["why"]) or 0) < SUGGEST_AGAIN_DAYS * 86400:
                continue
            rec = self._latest(row["why"]) or {"why": row["why"], "setting": r.setting}
            stop = self._change(r, r.stop, rec, "stop")
            if stop is None:
                continue
            key = (row["answered"] / row["n"], -row["n"])
            if best is None or key < best[0]:
                best = (key, row, r, stop)
        if best is None:
            return None
        _, row, r, stop = best
        st["suggested_at"] = t
        jsave(self.state_file, st)
        self.app.notify(
            f"In the last 30 days you answered {row['answered']} of {row['n']} {r.plural}. Turn them off? "
            f"({stop.said[:1].upper()}{stop.said[1:]}; Undo puts it back.)",
            kind="question",
            title="Calm",
            why="calm.monthly",
            about=r.plural,
            buttons=[[("Apply", f"calm:{r.id}:apply"), ("No", f"calm:{r.id}:no")]],
        )
        self.app.events.emit("calm_suggestion", why=r.id, answer="asked")
        return r.id

    def sent_by(self, since: float) -> dict[str, int]:
        """Per feature, the messages and calls that came by themselves since then (not your own reminders)."""
        with self._db() as db:
            rows = db.execute(
                "select feature, count(*) from sent where ts>=? and state in ('sent','bundled','rang','declined') "
                "and why!='' "
                "and coalesce(exempt,'')!='own' group by feature",
                (since,),
            ).fetchall()
        return {f: int(n) for f, n in rows}

    # ---------------------------------------------------------------------------------------- /calm, /why
    def command(self, arg: str = "") -> tuple[str, list | None]:
        """/calm: today's numbers and what's turned down; /calm on|off, /calm 8, /calm calls 2 (or off: no limit),
        /calm evening 21:00."""
        a = arg.strip().lower().split()
        if a == ["off"]:
            self.app.settings.set("notify.calm.on", False)
            return "Calm is off: everything comes as it happens, with no Why? buttons. /calm on brings it back.", None
        if a == ["on"]:
            self.app.settings.set("notify.calm.on", True)
        elif len(a) == 1 and a[0].isdigit():
            self.app.settings.set("notify.calm.messages", int(a[0]))
        elif len(a) == 2 and a[0] == "calls" and a[1].isdigit():
            self.app.settings.set("notify.calm.calls", int(a[1]))
        elif len(a) == 2 and a[0] == "calls" and a[1] in ("off", "none", "unlimited"):
            self.app.settings.set("notify.calm.calls", None)  # no limit
        elif len(a) == 2 and a[0] == "evening":
            try:
                at = dt.time.fromisoformat(a[1].zfill(5))
            except ValueError:
                return "Which time? /calm evening 21:00", None
            self.app.settings.set("notify.calm.evening_at", f"{at:%H:%M}")
        elif a:
            return (
                "/calm, /calm on, /calm off, /calm 8 (messages a day), /calm calls 2, /calm calls off (no limit), "
                "/calm evening 21:00",
                None,
            )
        if not self.on():
            return "Calm is off: everything comes as it happens. /calm on turns it on.", None
        t = self.today()
        of = "messages (the limit is off today)" if t["flowing"] else f"of {t['messages_max']} messages"
        held = f", {t['waiting_limit']} of them held by the daily limit" if t["waiting_limit"] else ""
        rang = f"{t['calls']} of {t['calls_max']} calls" if t["calls_max"] is not None else f"{t['calls']} calls"
        limit = (
            "only answered calls count" if t["calls_max"] is not None else "no limit on calls, counting answered ones"
        )
        lines = [
            f"Today: {t['messages']} {of} and {rang} that came by themselves ({limit}); "
            f"{t['waiting']} waiting for the evening bundle ({t['evening_at']}){held}.",
            "Always come: the alarm, approvals, your own reminders, deadlines under 12 hours, anything urgent. "
            "Update notices aren't counted.",
        ]
        if self.exam_keep() is not None:
            lines.append("Exam season: during the day only deadlines, quizzes and the alarm come.")
        buttons = []
        for label, key in (("Stopped", "stopped"), ("Evening only", "evening")):
            names = [self.reason(x).plural if self.reason(x) else x for x in self.s(key) or []]
            if names:
                lines.append(f"{label}: {', '.join(names)}.")
        fewer = self.s("fewer") or {}
        if fewer:
            names = [self.reason(x).plural if self.reason(x) else x for x in fewer]
            lines.append(f"One a day: {', '.join(names)}.")
        name = lambda x: self.reason(x).plural if self.reason(x) else x  # noqa: E731
        habit = self.s("habituate") or {}
        if habit:
            bits = [f"{name(x)} after {n} unanswered in a row" for x, n in habit.items()]
            lines.append(f"Evening once you stop answering: {', '.join(bits)}.")
        windows = self.s("windows") or {}
        if windows:
            lines.append("Only at some hours: " + ", ".join(f"{name(x)} ({w})" for x, w in windows.items()) + ".")
        for x in (self.s("stopped") or [])[:5]:
            r = self.reason(x)
            buttons.append([(f"Start {r.plural if r else x} again"[:60], f"calm:{x}:unstop")])
        missed = len(self.held_calls())
        if missed:
            lines.append(f"{missed} call{'s' if missed != 1 else ''} of mine didn't ring today: /calls lists them.")
        lines.append("/why: why the last one came. /calm 8, /calm calls 2 (or off), /calm evening 21:00, /calm off.")
        return "\n".join(lines), buttons or None

    def last(self) -> dict | None:
        with self._db() as db:
            row = db.execute(
                "select * from sent where kind!='ring' and state in ('sent','bundled') and why!='calm.bundle' "
                "order by ts desc, rowid desc limit 1"
            ).fetchone()
        return dict(row) if row else None

    def why_last(self) -> tuple[str, list | None]:
        """/why: the last message that came by itself."""
        if not self.on():
            return "Calm is off, so nothing is recorded. /calm on turns it on.", None
        rec = self.last()
        if rec is None:
            return "Nothing has come by itself yet.", None
        _, buttons = self.less_text(rec)
        head = f'The last one ({dt.datetime.fromtimestamp(float(rec["ts"])):%a %H:%M}): "{rec["text"][:80]}"\n'
        return head + self.why_text(rec), [[("Less of this", f"calm:{rec['id']}:less")]] if buttons else None

    # --------------------------------------------------------------------- said in plain words (0.9.0)
    def talk_on(self) -> bool:
        return self.on() and bool(self.s("talk", True))

    def kind_named(self, words: str) -> Reason | None:
        """The kind of message these words name ("after-class questions", "research watch"), from what Calm knows
        and has sent; None when nothing fits clearly."""
        w = _norm(words)
        if len(w) < 4:
            return None
        hits = []
        for r in REASONS.values():
            if r.exempt:
                continue
            names = {_norm(r.plural), _norm(r.what)}
            if any(w == n or (" " in w and len(w) >= 8 and w in n) for n in names if n):
                hits.append(r)
        if len(hits) > 1:  # prefer one that has actually come
            sent = [r for r in hits if self._latest(r.id)]
            hits = sent or hits
        return hits[0] if len(hits) == 1 else None

    def less_of(self, kind: str = "", act: str = "") -> tuple[str, list | None]:
        """Less of this, said: the last message's options as buttons, or for a named kind with an act ("stop",
        "fewer", "later") that change made at once, through apply() so it has Undo."""
        if kind:
            r = self.kind_named(kind)
            if r is None:
                return f'I don\'t know which messages "{kind}" means. /calm lists what comes by itself.', None
            rec = self._latest(r.id) or {"why": r.id, "setting": r.setting}
        else:
            rec = self.last()
            if rec is None:
                return "Nothing has come by itself yet.", None
        opt = next((c for a, _, c in self.options(rec) if a == act), None) if act else None
        if opt is None and rec.get("id"):
            return self.less_text(rec)
        if opt is None:  # a kind that hasn't come yet: no record to put buttons under
            r = self.reason(rec.get("why"))
            return f"Nothing to turn down for {r.plural if r else 'those'}: it's done already, or not possible.", None
        ok, said, uid = self.apply(opt, rec.get("why") or "")
        if not ok:
            return said, None
        return f"Done: {said}.", [[("Undo", f"calm:{uid}:undo")]]

    def send_held(self) -> str:
        """What waits for the evening bundle, now (only when you ask)."""
        n = self.bundle()
        return f"Sent the {n} that waited." if n else "Nothing is waiting."

    def intent(self, text: str) -> tuple[str, str, list | None] | None:
        """(name, reply, buttons) for a plain-English Calm request, or None when it isn't one (or notify.calm.talk is
        off)."""
        t = text.strip()
        if not t or not self.talk_on():
            return None
        if TALK_WHY.search(t):
            return ("calm_why", *self.why_last())
        if TALK_LESS.search(t):
            return ("calm_less", *self.less_of())
        if TALK_HELD.search(t):
            return "calm_held", self.send_held(), None
        if TALK_COUNT.search(t):
            return ("calm_count", *self.command(""))
        for rx, act in ((TALK_STOP, "stop"), (TALK_FEWER, "fewer")):
            m = rx.match(t)
            if m and self.kind_named(m.group("kind")) is not None:
                return (f"calm_{act}", *self.less_of(m.group("kind"), act))
        return None

    def call_tools(self) -> list:
        """On a call or at the desk (Live): the same four things, said."""
        from kurooto.modules.calls.tools import Tool, arg

        if not self.talk_on():
            return []
        acts = {"stop": "stop", "fewer": "fewer", "later": "later", "another time": "later", "evening": "later"}
        return [
            Tool(
                "why_that_message",
                "Why the last message Kurooto sent by itself came: which feature, which setting, what it was about.",
                lambda a: self.why_last()[0],
                offline="brief",
                writes=False,
            ),
            Tool(
                "less_of_these",
                'Turn down a kind of message Kurooto sends by itself, when they ask ("stop the after-class '
                'questions", "fewer of these"). kind: their words for it, or empty for the last one. action: stop, '
                "fewer or later (they wait for the evening). Each change comes with an Undo on their chat.",
                lambda a: self._less_tool(str(a.get("kind") or ""), acts.get(str(a.get("action") or "").lower(), "")),
                {
                    "kind": arg("what kind of messages, in their words; empty: the last one"),
                    "action": arg("stop, fewer or later"),
                },  # fmt: skip
                ("action",),
                offline="queue",
                writes=True,
            ),
            Tool(
                "send_waiting_messages",
                "Send now what waits for the evening bundle. Only when they ask for it.",
                lambda a: self.send_held(),
                offline="queue",
                writes=True,
            ),
            Tool(
                "messages_today",
                "How many messages Kurooto sent by itself today, the daily limit and how many wait.",
                lambda a: self.command("")[0],
                offline="brief",
                writes=False,
            ),
        ]

    def _less_tool(self, kind: str, act: str) -> str:
        text, buttons = self.less_of(kind, act)
        if buttons and text.startswith("Done:"):
            self._say(text, buttons)  # the Undo, on their chat
            return text + " (Undo is on their chat.)"
        return text


# (0.9.0, notify.calm.talk) the plain-English ways to reach Why?, Less of this, the bundle and /calm
TALK_WHY = re.compile(
    r"^(why (did|do) (you|i|that|this|it) (send|sent|get|got|come|came|say|said)\b|why (that|this) (message|ping|one)"
    r"\b|why did (that|this) (come|arrive))",
    re.I,
)
TALK_LESS = re.compile(
    r"^(less of (this|that|these|those)|fewer of (these|those|them)|(send|show) me less of (this|that))\W*$", re.I
)
TALK_STOP = re.compile(
    r"^(stop|no more|turn off) (sending me |sending |the |those |these |all )*(?P<kind>.+?)[.!]?$", re.I
)
TALK_FEWER = re.compile(r"^(fewer|less) (of )?(the |those |these )?(?P<kind>.+?)[.!]?$", re.I)
TALK_HELD = re.compile(
    r"^(send|give|show) me (what'?s|what is|everything|all that'?s|the messages?) (waiting|held|that waited|you held)"
    r"|^(send|release) (the )?(held|waiting) (messages|ones)",
    re.I,
)
TALK_COUNT = re.compile(r"^how many (messages )?(have you sent|did you send|today|so far)\b", re.I)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


HELD = {
    "budget": "the day's limit was reached",
    "quiet": "you asked for a quiet week",
    "fewer": "you asked for fewer of these",
    "evening": "you asked for these in the evening",
    "exams": "exam season",
    "calls": "the day's call was used",
    "habit": "you hadn't answered the last few of these",
    "window": "it came outside the hours set for these",
    "workspace": "more pressing things kept winning Brain's attention for hours",
}
BUNDLED = {  # the bundle's first line: why they waited
    "budget": "held by the daily limit of {lim}",
    "fewer": "because you asked for fewer of these",
    "evening": "because you asked for these in the evening",
    "exams": "because of exam season (during the day only deadlines, quizzes and the alarm come)",
    "calls": "because the day's call was used",
    "habit": "because you hadn't answered the last few of these",
    "window": "because they came outside the hours set for them",
    "quiet": "because of your quiet week",
    "workspace": "because more pressing things kept winning Brain's attention for hours",
}
