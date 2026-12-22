"""How to bring something up (0.11.0): do it quietly, keep it for when you next talk, say it at the desk, message, call.

    choose(stake, urgency, act_now, where, level) -> one of WAYS

Three things decide: what's at stake (0..1), how soon it matters (0..1) and whether you can do something about it now.
Where you are says what can reach you; the level (alive.level: quiet, normal, max) says how much it takes. It's plain
arithmetic, so why something was a call and not a message can always be said (`why`).

    weight = stake x urgency            both have to be there: big but far off isn't news, soon but trivial isn't either
    (halved when you can't act on it now)

This only picks a way. The message or call still goes through Brain's gate and door, Calm and the call rules, which may
hold it; they can't make it louder.
"""

from __future__ import annotations

WAYS = ("quiet", "save", "say", "message", "call")
LEVELS = ("quiet", "normal", "max")
# the weight it takes, per level: to be worth keeping for later, saying aloud or messaging, and calling
BARS = {
    "quiet": {"save": 0.15, "tell": 0.55, "call": 0.90},
    "normal": {"save": 0.08, "tell": 0.35, "call": 0.70},
    "max": {"save": 0.03, "tell": 0.18, "call": 0.50},
}
CANT_ACT = 0.5
WAKE_AT = 0.90  # what's worth waking you for, at every level
NO_SOUND = ("in_class", "asleep")  # nothing is said aloud and no call rings
BUSY = ("walking", "out")  # the phone reaches you, the desk doesn't


def weight(stake: float, urgency: float, act_now: bool = True) -> float:
    def c(v: float) -> float:
        return max(0.0, min(1.0, float(v)))

    return round(c(stake) * c(urgency) * (1.0 if act_now else CANT_ACT), 3)


def choose(stake: float, urgency: float, act_now: bool, where: str, level: str = "normal") -> str:
    bars = BARS.get(level) or BARS["normal"]
    w = weight(stake, urgency, act_now)
    if w < bars["save"]:
        return "quiet"
    if where == "asleep":  # it can wait for the morning, unless it can't
        return "call" if w >= WAKE_AT else "save"
    if w < bars["tell"]:
        return "save"
    if where == "in_class":  # silent, and never a call: a message is there when you look
        return "message"
    if where in ("at_desk", "just_woke"):
        return "say"
    return "call" if w >= bars["call"] else "message"


def why(way: str, stake: float, urgency: float, act_now: bool, where: str, level: str) -> str:
    """The choice in words, for Why? and Alive's page."""

    def pick(v: float, high: str, some: str, low: str) -> str:
        return high if v >= 0.7 else some if v >= 0.35 else low

    from kurooto.alive.state import LABELS

    matters = pick(stake, "it matters a lot", "it matters somewhat", "it matters little")
    soon = pick(urgency, "it's soon", "it's not far off", "there's time")
    act = "you can act on it now" if act_now else "there's nothing you can do right now"
    you = f"you were {LABELS[where]}" if where in LABELS and where != "unknown" else "I couldn't tell where you were"

    how = {
        "quiet": "done quietly",
        "save": "kept for when you next talk",
        "say": "said at the desk",
        "message": "sent as a message",
        "call": "worth a call",
    }[way]
    return f"{how}: {matters}, {soon}, {act}, and {you} (set to {'MAX' if level == 'max' else level})"
