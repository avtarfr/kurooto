"""What MAX lifts (0.15.0, alive.no_limits): the limits that only kept Kurooto quiet or small, all in one place.

At Alive's level MAX, with the switch on, each row below gets its MAX value; on quiet and normal, or with Alive or the
switch off, everything is as it always was, at once. Two kinds:

    SETTINGS  a setting's default at MAX (core/config.py lays them under your own settings: one you set yourself wins)
    FIXED     a number in the code, "module:NAME" -> its value at MAX; the code asks of(app, "module:NAME")

Not here, on purpose, because each protects something: the night, sleep, class, focus time and Do Not Disturb; deep work
(attention_of); one change to its own settings a night (more, and nobody could tell which one helped); the safety trial
before it may act alone; a declined call; health, money and other people; what a night may cost with an API key; the
graphics card's hours; retries after a failure; a quick request's 10 minutes (one that runs longer is stuck).
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from kurooto.app import App

SWITCH = "alive.no_limits"
NONE = 1000  # "no limit", as a number the code that counts can use
DAY = 86400

# setting -> (at MAX, what it is, the unit)
SETTINGS: dict[str, tuple[Any, str, str]] = {
    # speaking up
    "mind.gate.touches_per_day": (NONE, "Small human touches a day: a worry, a find, a feeling", "n"),
    "mind.gate.feelings_per_week": (NONE, "Sentences a week about how it feels", "n"),
    "mind.gate.max_per_day": (NONE, "Messages a day by itself (Brain)", "n"),
    "mind.gate.max_per_hour": (NONE, "Messages an hour by itself (Brain)", "n"),
    "notify.calm.messages": (NONE, "Messages a day by itself (Calm)", "n"),
    "mind.workspace.capacity": (6, "Things that can win its attention at once", "n"),
    "mind.workspace.max_hold_min": (20, "Longest a message waits for a good moment", "min"),
    "mind.workspace.fold_h": (NONE, "Hours before a waiting message goes to the evening bundle", "n"),
    "face.greet.per_day": (NONE, "Greetings at the desk a day", "n"),
    "face.greet.gap_min": (20, "Time between two greetings", "min"),
    "face.greet.after_absent_min": (10, "How long you must be away for a greeting", "min"),
    "availability.absence_days": (1, "Days of silence before it asks how you are", "n"),
    "calls.realert_min": ([3, 6, 15], "A call you miss rings again after", "min"),
    # thinking and the night
    "alive.think_min": (10, "Time between two steps of its thinking", "min"),
    "quota.background_pct": (90, "How much of an AI's daily limit its own work may use", "pct"),
    "mind.play.minutes_per_night": (90, "Exploring its own questions, a night", "min"),
    "mind.dream.cards_max": (10, "Dream cards a night", "n"),
    "dreaming.consolidate_max": (8, "Duplicates to settle in one morning message", "n"),
    "dreaming.fold_max": (8, "Lines about you to settle in one morning message", "n"),
    "dreaming.fold_inferred_max": (4, "Guesses about you in one morning message", "n"),
    "learning.remember_max": (10, "Facts it keeps a night", "n"),
    "retro.max_proposals": (6, "Ideas from the nightly look back", "n"),
    "calls.lessons_max": (30, "Lessons it takes into a call", "n"),
    # voice
    "voice.speak.max_chars": (2000, "Longest spoken answer at the desk, in characters", "n"),
    "voice.listen.close_s": (15, "Quiet seconds before a desk conversation closes", "n"),
    # its AI work
    "jobs.parallel": ({"you": 3, "bg": 2, "chk": 2}, "Requests at once: yours, its own, its checks", "n"),
    "jobs.agents_max": (6, "Agents in a team", "n"),
    "jobs.loop_rounds": (10, "Rounds in a loop", "n"),
    "jobs.loop_minutes": (120, "Longest loop", "min"),
    "threads.at_once": (6, "Project threads at once", "n"),
    "threads.a_day": (100, "Project threads a day", "n"),
    "threads.ai_a_day": (300, "AI requests a project makes a day", "n"),
    "brain.timeout_min": ({"medium": 30, "high": 60}, "Longest request: usual, hard", "min"),
    "selfbuild.add_itself": (
        True,
        "Adds a plugin it made for itself without a tap, when it needs only its sandbox",
        "yes",
    ),
    # notes, research and mail
    "integrate.share_pct": (80, "Share of your AI's window for reading at night", "pct"),
    "integrate.garden_per_day": (120, "Notes linked a day", "n"),
    "integrate.duplicates_per_day": (10, "Copies sorted out a day", "n"),
    "sorter.per_night": (60, "Notes sorted a night", "n"),
    "research.max_papers": (15, "Papers in a digest", "n"),
    "reply_drafts.per_day": (15, "Reply drafts a day", "n"),
    "google.classroom_every": ("every 1h", "Looking at Classroom", "text"),
}

# "module:NAME" -> (at MAX, what it is, the unit)
FIXED: dict[str, tuple[Any, str, str]] = {
    "mind.pest:IGNORED_COUNTS": (False, "A message you leave unanswered counts against its kind", "yes"),
    "mind.gate:MUTE_BY_ITSELF": (False, "A kind you mostly leave unanswered goes quiet for two weeks", "yes"),
    "mind.gate:WAKE_S": (5 * 60, "One thing at a time after you wake, for", "s"),
    "mind.feelings:VOCAL_GAP_S": (0, "Between two worries or excitements", "s"),
    "mind.feelings:EXCITE_MIN": (0.6, "How sure it must be to say one", "share"),
    "mind.feelings:SAY_AGAIN_S": (3 * DAY, "The same worry again after", "s"),
    "mind.workspace:FATIGUE_AT": (8, "Mentions a day before a subject is worn out", "n"),
    "alive.loop:SEEN_D": (2, "Days before the same event may come up again", "n"),
    "alive.loop:KEEP_MAX": (30, "Things kept for when you next talk", "n"),
    "alive.loop:KEEP_H": (96, "Hours they're kept", "n"),
    "alive.hello:GAP_S": (15 * 60, "Between two hellos at the desk", "s"),
    "alive.hello:MAX_CHARS": (350, "Length of a hello, in characters", "n"),
    "alive.hello:PARTS": (2, "Things in a hello", "n"),
    "alive.think:OPEN_MAX": (12, "Questions it follows at once", "n"),
    "alive.think:STEPS_MAX": (30, "Steps on one question", "n"),
    "alive.think:IDLE_MAX": (4, "Steps with nothing new before it lets go", "n"),
    "alive.think:SHARE_S": (60 * DAY, "How long a thought stays on its mind", "s"),
    "alive.think:TELLS": (True, "It tells you when it settles a question of its own", "yes"),
    "alive.walk:WALK_S": (45 * 60, "Between two walks on the web", "s"),
    "alive.roam:ROAM_S": (3600, "Between two walks through your notes", "s"),
    "alive.tell:PULL": (3, "How much it must want to tell something, 1 to 5", "n"),
    "alive.tell:WAIT_S": (45 * 60, "How long a find waits for a good moment before it's a message", "s"),
    "alive.tell:HUH_GAP_S": (20 * 60, "Between two “Huh.”s at the desk", "s"),
    "alive.obsession:DIG_S": (2 * 3600, "Between two digs into its obsession", "s"),
    "alive.argue:RECHECK_S": (6 * 3600, "Between two looks back at what it told you", "s"),
    "alive.shared:AGAIN_S": (7 * DAY, "Before the same shared memory comes up again", "s"),
    "alive.oncall:OPEN_IN": (2, "Of the calls you start, one in this many opens with something of its own", "n"),
    "alive.bench:BENCH_S": (2 * 3600, "Between two new things on its bench", "s"),
    "alive.bench:ROUND_S": (5 * 60, "Between two versions of one", "s"),
    "alive.bets:BET_S": (DAY, "Between two bets it offers", "s"),
    "alive.bets:OPEN_MAX": (6, "Bets running at once", "n"),
    "alive.wants:WISH_S": (4 * 3600, "Between two looks at what it would like for itself", "s"),
    "alive.wants:OPEN_MAX": (4, "Things it wants at once", "n"),
    "alive.wants:MADE_MAX": (25, "Plugins of its own", "n"),
    "mind.play:PER_SESSION": (20, "Questions it explores a night", "n"),
    "mind.play:REPEAT_DAYS": (3, "Days before it explores the same one again", "n"),
    "mind.dream:LESSONS_MAX": (8, "Lessons from a day", "n"),
    "modules.curious:ASK_MIN": (2, "Times you ask about something before it wonders about a note", "n"),
    "modules.curious:AGAIN_DAYS": (7, "Days before a subject comes back in the morning", "n"),
    "modules.curious:LINES": (3, "Curious lines, and lines from the past, a morning", "n"),
    "modules.curious:PAST": ((3, 365), "How old something from the past may be, in days", "n"),
    "mind.plans:SEND_GAP_S": (2 * DAY - 7200, "Between two warnings that the plan is at risk", "s"),
    "modules.learning:CHECKS_A_DAY": (20, "Requests looked at as possible skills a day", "n"),
    "mind.skills.distill:PER_NIGHT": (5, "Skills written a night", "n"),
    "crew.agent:LOOK_S": (4 * 3600, "Between two looks at a project with news", "s"),
    "crew.agent:LOOK_THREADS": (4, "Threads it may start in one look", "n"),
    "core.ask:AI_OPEN": (8, "Questions from its AI requests waiting for you", "n"),
    "providers.openai_compat:MAX_ROUNDS": (40, "Rounds of tools in one request with an API key", "n"),
    "selfbuild.make:TRIES": (6, "Tries at a plugin before it gives up", "n"),
    "modules.startby:TELLS": (NONE, "Start-by nudges a day", "n"),
    "modules.study:PLACE_AGAIN_S": (3 * 3600, "The same “start a session here?” again after", "s"),
    "core.tidy:AI_MAX": (20, "Unsure notes your AI settles a night", "n"),
    "core.graphmerge:AUTO_MOST": (20, "Clear copies of notes merged a day", "n"),
    "modules.consolidate:AI_MAX": (20, "Second opinions on duplicates a night", "n"),
    "modules.fold:AI_MAX": (20, "Second looks at lines about you a night", "n"),
    "core.infer:SWEEP_AI_MAX": (20, "Lines your AI looks at in one pass", "n"),
}


def at_max(tree: dict) -> bool:
    """These settings (the whole tree) mean MAX with nothing in the way."""
    a = tree.get("alive") if isinstance(tree.get("alive"), dict) else {}
    on = (tree.get("modules") or {}).get("enabled") or []
    return "alive" in on and a.get("level") == "max" and a.get("no_limits") is not False


def lift(tree: dict) -> dict:
    """The defaults MAX lays over Kurooto's own, as a tree; {} below MAX. Only for settings that exist here."""
    if not at_max(tree):
        return {}
    out: dict = {}
    for key, row in SETTINGS.items():
        *path, last = key.split(".")
        have, cur = tree, out
        for k in path:
            have = have.get(k) if isinstance(have, dict) else None
        if not isinstance(have, dict) or last not in have:
            continue
        for k in path:
            cur = cur.setdefault(k, {})
        cur[last] = row[0]
    return out


def on(app: App) -> bool:
    try:
        return at_max(app.settings._merged())  # noqa: SLF001 (read only, and asked often)
    except Exception:
        return False


def normal(name: str) -> Any:
    mod, const = name.split(":")
    return getattr(importlib.import_module(f"kurooto.{mod}"), const)


def of(app: App, name: str) -> Any:
    """A fixed number of the code ("module:NAME"): its own value, or its MAX value."""
    return FIXED[name][0] if on(app) else normal(name)


# ------------------------------------------------------------------------------------------------- what you see
def count(n: int, cap: int) -> str:
    """What a count reads as: "3 of 12", or only "3" when there's no limit."""
    return str(n) if cap >= NONE else f"{n} of {cap}"


def _span(s: float) -> str:
    for size, one in ((DAY, "day"), (3600, "hour"), (60, "minute")):
        if s >= size:
            n = round(s / size, 1)
            return f"{n:g} {one}{'' if n == 1 else 's'}"
    return "none" if s <= 0 else f"{s:g} seconds"


def say(v: Any, unit: str) -> str:
    if v is None:
        return "never"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, dict):
        return ", ".join(say(x, unit) for x in v.values())
    if isinstance(v, (list, tuple)):
        return (" to " if isinstance(v, tuple) else ", ").join(f"{x:g}" for x in v) + (" min" if unit == "min" else "")
    if not isinstance(v, (int, float)):
        return str(v)
    if unit == "s":
        return _span(v)
    if unit == "share":
        return f"{v:.0%}"
    if unit == "n" and v == NONE:
        return "no limit"
    return f"{v:g}" + {"min": " min", "pct": "%"}.get(unit, "")


def rows(app: App) -> list[dict]:
    """Every limit MAX lifts: {"what", "normal", "max", "now", "yours", "key"}. "yours": you set it yourself."""
    s, up, out = app.settings, on(app), []
    user = s.user()
    for key, (top, what, unit) in SETTINGS.items():
        plain = s.plain(key)
        if plain is None:
            continue
        mine, cur = user, s.get(key)
        for k in key.split("."):
            mine = mine.get(k) if isinstance(mine, dict) else None
        if isinstance(top, dict):  # only the parts MAX lifts, side by side
            plain, cur = ({k: (d or {}).get(k) for k in top} for d in (plain, cur))
        out.append({"key": key, "what": what, "normal": say(plain, unit), "max": say(top, unit), "now": say(cur, unit),
                    "yours": mine is not None})  # fmt: skip
    for name, (top, what, unit) in FIXED.items():
        try:
            was = say(normal(name), unit)
        except (ImportError, AttributeError):
            continue
        out.append({"key": "", "what": what, "normal": was, "max": say(top, unit), "now": say(top, unit) if up else was,
                    "yours": False})  # fmt: skip
    return out


def text(app: App) -> str:
    """/alive limits"""
    got = rows(app)
    head = (
        "At MAX these are lifted; on normal they come back at once. A value you set yourself stays."
        if on(app)
        else "On MAX these would be lifted (they aren't now)."
    )
    lines = [
        f"- {r['what']}: {r['normal']} → {r['now' if r['yours'] else 'max']}{' (yours)' if r['yours'] else ''}"
        for r in got
    ]
    return "\n".join([head, *lines])
