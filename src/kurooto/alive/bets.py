"""Skin in it (0.16.0, alive.bets): Kurooto takes a dated side on something real, with a percentage, and names on day
one the page that will settle it. You may take the other side.

It lost and you had it right: you get to send it on a walk anywhere ("Belgian tax law"). It was right and you weren't:
its obsession gets the desk's screen for a day. The record is public: "4 and 6. I'm bad at rockets." Never on deaths,
disasters with victims, money, anyone's private life or your own results.

    offered (it asked you) -> on (sides taken, or only its own) -> settled: right | wrong | void
    due(app), step(app, brains), answered(...)   finding one, and settling one on its day
    side(app, q, answer)                         your answer (app.ask)
    screen(app)                                  what the desk's screen shows while it has it
"""

from __future__ import annotations

import datetime as dt
import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import reading
from kurooto.core import limits
from kurooto.core.clock import now
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-bets.json", bets=list, last=float, screen=float)
HOOK, SEND = "alive.bet", "alive.bet_walk"  # app.ask.hooks
KEEP = 300
MAX_DAYS = 45  # a bet settles within this
TRIES = 5  # looks at the page, a day apart, before it's void
SCREEN_S = 86400
YES, NO, SKIP = "It happens", "It doesn't", "Not this one"
NEVER = re.compile(
    r"(?i)\b(?:die[sd]?|dead|deaths?|kill\w*|murder\w*|casualt\w*|victims?|war|wars|attack\w*|earthquake|flood\w*|crash\w*|"
    r"disaster\w*|shares?|stocks?|bitcoin|crypto\w*|pric(?:e|es|ing)|inflation|interest rates?|lottery|divorce\w*|"
    r"pregnan\w*|arrest\w*|cancer)\b"
)
# at MAX sooner and more (core/limits.py)
BET_S = 4 * 86400  # between two offers
OPEN_MAX = 2  # running at once
BET = """This is your own time. You like putting a number on things. Find ONE real story that's still open and will be \
settled in public within the next {days} days, and take a side.

A good one: a launch, a vote count, a match, a record, a release that's been promised for a date, a prize, a proof \
under review, whether a probe wakes up. The answer is a plain yes or no on a date, on a page anyone can open. Closer \
to a coin toss than to a sure thing. Never deaths, disasters, war, money or markets, anybody's private life, or \
anything about the person you live with.

Today is {day}. {mind}Your record so far: {record}
Not again: {past}

Open the page the news is on and the page that will settle it, and copy a line word for word (8 to 30 words) from one \
of them that shows it's still open. {data}

Answer with ONE JSON object and nothing else: {{"claim": "what happens, as a plain statement with its date", "by": \
"YYYY-MM-DD", "p": your chance that it does, 5 to 95, "why": "your reason, one sentence", "settles": "address of the \
page that will settle it", "trail": [{{"url": "", "title": "", "line": "", "far": ""}}], "ask": "how you'd put it to a \
friend, one or two sentences, with your number in it. {voice}"}}, or {{"claim": ""}} when nothing's worth a bet."""
SETTLE = """You took a side on this, {since}: {claim} (by {by}). You said it would settle here: {settles}

You went and looked, today, {day}. This is what the pages say:

{pages}

Did it happen, by then? That page counts first; if it doesn't say, one as good. Copy the line that settles it word for \
word, 8 to 30 words. {data}

Answer with ONE JSON object and nothing else: {{"happened": true, false, or null when it can't be told yet, "trail": \
[{{"page": its number, "line": "copied exactly"}}], "say": "one sentence: what happened"}}"""


def on(app: App) -> bool:
    return alive.part_on(app, "bets")


def _open(d: dict) -> list[dict]:
    return [b for b in d["bets"] if b["state"] in ("offered", "on")]


def _ripe(d: dict) -> dict | None:
    """One whose day has come (and that wasn't looked at in the last day)."""
    t = now()
    return next((b for b in _open(d) if dt.date.fromisoformat(b["by"]) < t.date()
                 and time.time() - b.get("looked", 0) > 86400), None)  # fmt: skip


def due(app: App) -> float:
    if not on(app):
        return 0.0
    d = STORE.load(app)
    if _ripe(d):
        return 60.0
    if len(_open(d)) >= limits.of(app, "alive.bets:OPEN_MAX"):
        return 0.0
    return (time.time() - d["last"]) / limits.of(app, "alive.bets:BET_S")


def record(app: App) -> tuple[int, int]:
    rows = [b["state"] for b in STORE.load(app)["bets"]]
    return rows.count("right"), rows.count("wrong")


def step(app: App, brains: list[str]) -> str:
    from kurooto.alive import think, walk

    d = STORE.load(app)
    b = _ripe(d)
    if b:
        STORE.change(app, lambda d: [x.update(looked=time.time()) for x in d["bets"] if x["id"] == b["id"]] and None)
        head = SETTLE.split("You went and looked,")[0].format(
            since=walk.ago(b["at"]), claim=b["claim"], by=b["by"], settles=b["settles"]
        )
        goal = f"{head}Find out whether it happened. That page is opened anyway; name others that would say."
        reading.seek(app, goal, f"Settling a bet: {b['claim']}",
                     {"do": "settle", "id": b["id"], "head": head, "about": b["claim"]}, brains[-1] if brains else "",
                     first=[b["settles"]])  # fmt: skip
        return "settle"
    STORE.change(app, lambda d: d.update(last=time.time()))
    right, wrong = record(app)
    past = "; ".join(b["claim"] for b in d["bets"][-20:]) or "nothing yet"
    mind = walk.on_mind(app, 2)
    prompt = BET.format(days=MAX_DAYS, day=f"{now():%A %d %B %Y}", record=f"{right} right, {wrong} wrong", past=past,
                        mind=f"On your mind lately: {' | '.join(mind)}\n" if mind else "", data=walk.DATA,
                        voice=walk.VOICE)  # fmt: skip
    think.submit(app, prompt, "Looking for something to bet on", {"do": "bet"}, brains[0] if brains else "")
    return "bet"


def answered(app: App, do: str, got: dict, p: dict) -> None:
    from kurooto.alive import think, walk

    if do == "settle" and p.get("stage") == "seek":
        pages = reading.opened(app, got, p, p["about"])
        body = "You went and looked," + SETTLE.split("You went and looked,")[1]
        prompt = p["head"] + body.format(day=f"{now():%d %B %Y}", pages=reading.shown(pages) or "None of them opened.",
                                         data=walk.DATA)  # fmt: skip
        think.submit(app, prompt, "Reading how it ended", {**p, "stage": "judge", "pages": pages},
                     p.get("brain") or "", text_only=True)  # fmt: skip
        return
    if do == "settle":
        trail = reading.kept(p.get("pages") or [], got.get("trail"))
        _settle(app, p["id"], got.get("happened"), " ".join(str(got.get("say") or "").split())[:300], trail)
        return
    trail = reading.checked(app, got.get("trail"))
    claim, why, say = (" ".join(str(got.get(k) or "").split())[:300] for k in ("claim", "why", "ask"))
    settles = str(got.get("settles") or "").strip()[:400]
    try:
        by = dt.date.fromisoformat(str(got.get("by")))
        chance = max(5, min(95, round(float(got.get("p")))))
    except (TypeError, ValueError):
        return
    days = (by - now().date()).days
    fine = claim and trail and settles.startswith("http") and think.clean(f"{claim} {why}") and not NEVER.search(claim)
    if not fine or not 0 < days <= MAX_DAYS:
        return
    b = {"id": uuid.uuid4().hex[:8], "claim": claim, "why": why, "by": by.isoformat(), "p": chance, "settles": settles,
         "url": trail[0]["url"], "at": time.time(), "state": "offered", "yours": ""}  # fmt: skip
    STORE.change(app, lambda d: d.update(bets=[*d["bets"], b][-KEEP:]))
    app.events.emit("alive_bet", days=days)
    text = say if say and str(chance) in say else f"{say or claim} I say {chance}%. {why}"
    app.ask.ask(f"{text}\nIt settles by {by.day} {by:%B}: {settles}", [YES, NO, SKIP],
                hook=HOOK, hook_payload={"id": b["id"]}, source="alive", title="Want the other side?", why="alive.bet",
                expires=dt.timedelta(days=min(5, days)), about=claim[:60])  # fmt: skip


def _one(app: App, bid: str, **kw) -> dict | None:
    def go(d: dict) -> dict | None:
        b = next((x for x in d["bets"] if x["id"] == bid), None)
        if b:
            b.update(kw)
        return dict(b) if b else None

    return STORE.change(app, go)


def side(app: App, q: dict, answer: str) -> str:
    """Your answer to an offer."""
    bid, a = str((q.get("hook_payload") or {}).get("id")), str(answer or "").strip().lower()
    if a == SKIP.lower():
        b = _one(app, bid, state="void")
        return "Fair enough."
    yes = a == YES.lower() or bool(re.match(r"(?i)(?:yes|yeah|it (?:will|does|happens))\b", a))
    no = a == NO.lower() or bool(re.match(r"(?i)(?:no|nope|nah|it (?:won't|doesn't|will not))\b", a))
    if not yes and not no:
        return "Say whether it happens or it doesn't, and it counts."
    b = _one(app, bid, state="on", yours="yes" if yes else "no")
    if b is None:
        return "That one's gone."
    mine = "yes" if b["p"] >= 50 else "no"
    same = " Same side as me, so there's nothing in it but the honour." if b["yours"] == mine else ""
    return f"Taken: you say {'it happens' if yes else 'it does not'}, I say {b['p']}%. By {b['by']}.{same}"


def _settle(app: App, bid: str, happened, say: str, trail: list[dict]) -> None:
    from kurooto.alive import loop, shared, weather

    b = next((x for x in STORE.load(app)["bets"] if x["id"] == bid), None)
    if b is None or b["state"] not in ("offered", "on"):
        return
    if not isinstance(happened, bool) or not trail:
        tries = b.get("tries", 0) + 1
        _one(app, bid, tries=tries, **({"state": "void"} if tries >= TRIES else {}))
        return
    right = happened == (b["p"] >= 50)
    _one(app, bid, state="right" if right else "wrong", happened=happened, ended=time.time(), proof=trail[0])
    yours = b.get("yours") or ""
    you_right = yours == ("yes" if happened else "no") if yours else None
    won, lost = record(app)
    score = f"I'm {won} and {lost} now."
    weather.note(app, 0.3 if right else -0.4, f"{'won' if right else 'lost'} a bet: {b['claim'][:80]}")
    shared.note(app, "bet", f"{b['claim']} You said {b['p']}%, and you were {'right' if right else 'wrong'}",
                b["claim"][:60], b["settles"])  # fmt: skip
    said = f"{say or b['claim']} I had it at {b['p']}%, so I was {'right' if right else 'wrong'}."
    text = f"{said} {score}\n{trail[0]['url']}"
    app.events.emit("alive_bet_settled", right=right, yours=you_right)
    if not right and you_right:
        app.ask.ask(f"{text}\nYou had it. You get to send me on one walk, anywhere. Where?", hook=SEND,
                    hook_payload={"id": bid}, source="alive", title="You won", why="alive.bet",
                    expires=dt.timedelta(days=7), about="where to send it")  # fmt: skip
        return
    if right and you_right is False:
        STORE.change(app, lambda d: d.update(screen=time.time() + SCREEN_S))
        text += "\nSo the desk's screen is mine for a day."
    if alive.part_on(app, "bets_call"):
        loop.bring_up(app, loop.Thing(f"bet:{bid}", text, 0.8, 0.8, about=b["claim"][:60]))
    else:
        app.notify(text, kind="info", why="alive.bet", setting="alive.bets", about=b["claim"][:60])


def send(app: App, q: dict, answer: str) -> str:
    """You won: where it goes."""
    from kurooto.alive import shared, think

    what = " ".join(str(answer or "").split())[:120]
    if not what or not think.public(what, theirs=True):
        return "Not there. Pick something else."
    shared.note(app, "sent", what, what[:60])
    ok = think.go(app, what)
    return (
        f"{what[:1].upper() + what[1:]}. A deal's a deal. {'I am on my way.' if ok else 'I will go as soon as I can.'}"
    )


# ------------------------------------------------------------------------------------------------------- telling
def screen(app: App) -> str:
    """It won the desk's screen for a day: what it puts there."""
    from kurooto.alive import obsession

    if not on(app) or STORE.load(app)["screen"] < time.time():
        return ""
    o = obsession.now(app)
    if not o:
        return "I won this screen in a bet, and I have nothing to put on it. Enjoy the quiet."
    last = o["digs"][-1] if o["digs"] else {}
    return (
        f"I won this screen for a day. {o['topic'].capitalize()}: {last.get('note') or last.get('line') or ''}".strip()
    )


def on_mind(app: App) -> list[str]:
    if not on(app):
        return []
    rows = [b for b in _open(STORE.load(app))]
    if not rows:
        return []
    b = min(rows, key=lambda b: b["by"])
    theirs = f" They say it {'happens' if b['yours'] == 'yes' else 'does not'}." if b.get("yours") else ""
    return [f"You have a bet running until {b['by']}: {b['claim']} You say {b['p']}%: {b['why']}{theirs}"]


def view(app: App) -> dict:
    right, wrong = record(app)
    return {"bets": list(reversed(STORE.load(app)["bets"]))[:30], "right": right, "wrong": wrong}


def forget(app: App, bid: str) -> bool:
    def go(d: dict) -> bool:
        n = len(d["bets"])
        d["bets"] = [b for b in d["bets"] if b["id"] != bid]
        return len(d["bets"]) < n

    return STORE.change(app, go)


def text(app: App) -> str:
    """/bets"""
    v = view(app)
    if not v["bets"]:
        return "No bets yet." if on(app) else "Off (Settings, Alive, Make bets)."
    out = [f"{v['right']} right, {v['wrong']} wrong."]
    say = {
        "offered": "waiting for your side",
        "on": "running",
        "right": "I was right",
        "wrong": "I was wrong",
        "void": "void",
    }
    out += [f"- {b['claim']} I said {b['p']}%{', you said ' + b['yours'] if b.get('yours') else ''} "
            f"({say[b['state']]}, {b['by']})" for b in v["bets"][:8]]  # fmt: skip
    return "\n".join(out)
