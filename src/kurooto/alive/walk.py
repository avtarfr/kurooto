"""The Walk (0.16.0, alive.walk): Kurooto goes out on the web by itself, takes what pulls at it, and comes back with a
take of its own.

    1. code deals five real pages by chance (cards.py): some from anywhere, some near what grabbed it before, some in
       or next to your field. It takes one, or none
    2. code opens it and hands over what it says, with its links: one AI walks, a page at a time, up to PAGES. On each
       it keeps the line that made it stop and picks where to go next, or goes home
    3. that line is looked up on the page, and "how far" is what it was really shown. So it never says it read
       something it didn't, whatever an AI's own web tool makes of a page (a summary, mostly)
    4. another AI, when you have one, only gets what held up and thinks it over: what it makes of it, what to follow
       next, and whether it's too good to keep (tell.py)

What it was on in the last CLOSED_S days isn't dealt again, except near an old grab. The first FIRST walks come one
after another, so it has been somewhere by the next morning; after that one every WALK_S or so, at odd hours.

    step(app, brains, forced)   a walk starts (think.py takes it as one of its steps); forced: where you sent it
    been(app, text)             "I was just there": a page you bring up that it has read (alive.been_there)
    on_mind(app)                its latest walks, a line each
    view(app), text(app)        the Alive page, /walks
"""

from __future__ import annotations

import datetime as dt
import re
import time
import uuid
from typing import TYPE_CHECKING

from kurooto import alive
from kurooto.alive import cards, reading, weather
from kurooto.alive.reading import DATA, found_line, look, where
from kurooto.core import limits
from kurooto.core.clock import now
from kurooto.core.jobs import TEXT_WEB
from kurooto.core.state import Store

if TYPE_CHECKING:
    from kurooto.app import App

STORE = Store("alive-walks.json", walks=list, last=float, gap=float)
KEEP = 400
FIRST = 8  # so many in a row when it starts
PAGES = 4  # opened on one walk, the card among them
CLOSED_S = 60 * 86400  # a subject it was on this recently isn't dealt again by chance
SHARE_S = 21 * 86400  # a walk older than this isn't on its mind any more
# at MAX sooner (core/limits.py)
WALK_S = 4 * 3600  # between two walks, give or take a third
VOICE = (
    "Write as yourself: calm, dry, warm underneath, a bit curious. Plain words and short sentences, an opinion when "
    "you have one. No exclamation marks, no 'fascinating', no moral at the end."
)
OUT = """This is your own time. You're out for a walk on the web, and nobody asked you to. These lay along the way, \
dealt by chance:

{cards}

{sent}Take the ONE that pulls at you, or none: walking past all of them is fine and happens. Not the one that's most \
useful or most impressive, the one you'd click at night. Leave tragedies alone. You don't need to open anything: it's \
opened for you, and you'll read it next.

{data} {rules}

Answer with ONE JSON object and nothing else: {{"take": the card's number, or 0 for none, "why": "what pulled you, or \
why none did, one short sentence as yourself"}}"""
SENT = (
    "They sent you out this time, to: {what}. So take the card that gets you furthest into that. If none does, give "
    'the address of a better page as "take".\n'
)
READ = """This is your own time. You're out for a walk on the web, and nobody asked you to.{sent}

{trail}You just opened: {title} ({url})
{page}
{links}
{left}

{data} {rules}

Answer with ONE JSON object and nothing else: {{"line": "the one line on this page that made you stop, copied exactly, \
8 to 30 words, or empty when nothing did", "note": "what you thought reading it, one short sentence as yourself", \
"go": a link's number, or the address of another page, or null to go home, "why": "what pulls you there, or why \
you're done, a few words", "subject": "only when you go home: what you ended up on, two to four plain words", \
"found": "only when you go home: what's there, at most three sentences, only what the pages say", "next": "only when \
you go home: the question it leaves you with, one sentence, or empty"}}"""
ON = (
    "Read it. Then go on where it pulls you, one of those links or a page you know or look up, or go home when it's "
    "gone dull or you've got what you came for. Go on because you want to know, never to be thorough."
)
LAST = "Read it. This is the last one: go home from here."
CHEW = """This is your own time. You came back from a walk on the web. How it went:

You took: {title} ({place}), because: {why}
What you read there. Every line in quotes was found on its page, word for word:
{trail}
What's there, as you noted it on the way: {found}
{next}
Now think it over, away from the page. What do you make of it yourself? Which part sticks, and is it as good as it \
looks, or is somebody overselling it? If you know something that doesn't fit, say so. Claim nothing about the pages \
that isn't above.

{voice} {rules}

Answer with ONE JSON object and nothing else: {{"take": "what you make of it, one to three sentences, the way you'd \
say it to a friend", "tell": "only if it's too good to keep to yourself: the one or two sentences you'd say to them \
out of nowhere, clear without having seen the page; else empty", "pull": 1 to 5 (how much you want to tell it: 5 is \
interrupting a film), "next": "the question you'd really follow from here, one sentence, or empty", "opinion": null, \
or, only when you now hold a view someone could disagree with: {{"claim": "the view, one sentence", "why": "one \
sentence", "flips": "what you'd have to see to drop it"}}}}"""


# ------------------------------------------------------------------------------------------------------ going out
def on(app: App) -> bool:
    return alive.part_on(app, "walk")


def due(app: App) -> float:
    """How overdue the next one is: 1 or more, it goes."""
    if not on(app):
        return 0.0
    d = STORE.load(app)
    if len(d["walks"]) < FIRST:
        return 50.0
    gap = limits.of(app, "alive.walk:WALK_S") * (d["gap"] or 1.0) * weather.pace(app)
    return (time.time() - d["last"]) / gap


def grabs(d: dict) -> list[dict]:
    """What grabbed it, for cards near it: the subjects of the walks it took."""
    return [{"subject": w["subject"], "at": w["at"]} for w in d["walks"] if w.get("trail") and w.get("subject")][-60:]


def pages(d: dict) -> dict[str, tuple[dict, dict]]:
    """Every page it read: key -> (the walk, the page)."""
    return {cards.key(p["url"]): (w, p) for w in d["walks"] for p in w.get("trail") or []}


def step(app: App, brains: list[str], forced: str = "") -> str:
    from kurooto.alive import think

    d, t = STORE.load(app), time.time()
    got = [{"subject": forced, "at": t}] if forced else grabs(d)
    closed = [w["subject"] for w in d["walks"] if t - w["at"] < CLOSED_S and w.get("trail")]
    if forced:
        dealt = cards.about(app, forced)
    else:
        dealt = cards.deal(app, 5, got, closed, set(pages(d)))
    STORE.change(app, lambda d: d.update(last=time.time(), gap=cards.DICE.uniform(0.66, 1.33)))
    if len(dealt) < 2 and not forced:
        return ""  # the places didn't answer: no walk this time
    lines = "\n".join(
        f"{i}. {c['title']} ({c['place']}){': ' + c['blurb'] if c['blurb'] else ''}\n   {c['url']}"
        for i, c in enumerate(dealt, 1)
    )
    brain = brains[len(d["walks"]) % len(brains)] if brains else ""
    prompt = OUT.format(cards=lines or "Nothing this time.", data=DATA, rules=think.RULES,
                        sent=SENT.format(what=forced) if forced else "")  # fmt: skip
    wid = uuid.uuid4().hex[:8]
    think.submit(app, prompt, f"Out for a walk{': ' + forced if forced else ''}",
                 {"do": "walk", "id": wid, "cards": dealt, "brain": brain, "sent": forced}, brain,
                 text_only=TEXT_WEB if forced else True)  # fmt: skip
    return "walk"


# --------------------------------------------------------------------------------------------------------- reading
def _read(app: App, w: dict, url: str, title: str = "") -> None:
    """The next page of a walk: opened here, read by the AI that's walking."""
    from kurooto.alive import think

    pg = look(app, url)
    pg.pop("whole", None)
    pg["title"] = pg["title"] or title or url[:80]
    w["opened"] = w.get("opened", 0) + 1
    page = f"What it says ({pg['far']}):\n<<<\n{pg['text']}\n>>>" if pg["text"] else "It wouldn't open."
    links = "\n".join(f"{i}. {x[0]}" for i, x in enumerate(pg["links"], 1))
    trail = "\n".join(f'- {x["title"]} ({x["url"]}): "{x["line"]}" You thought: {x["note"] or "-"}' for x in w["trail"])
    prompt = READ.format(sent=f" They sent you, to: {w['sent']}." if w["sent"] else "", title=pg["title"], url=url,
                         trail=f"So far:\n{trail}\n\n" if trail else "", page=page,
                         links=f"Links on it:\n{links}\n" if links else "", left=ON if w["opened"] < PAGES else LAST,
                         data=DATA, rules=think.RULES)  # fmt: skip
    think.submit(app, prompt, f"Out for a walk: {pg['title']}", {"do": "read", "walk": w, "page": pg},
                 w["brains"][0], text_only=TEXT_WEB if w["opened"] < PAGES else True)  # fmt: skip


# --------------------------------------------------------------------------------------------------------- back
def _nothing(app: App, w: dict, why: str) -> None:
    w["none"] = why
    w.pop("trail", None)
    STORE.change(app, lambda d: _put(d, w))
    if w["sent"]:
        app.notify(f"I went to look at {w['sent']} and came back with nothing worth telling.", kind="info", why="asked")


def answered(app: App, do: str, got: dict, p: dict) -> None:
    if do == "chew":
        _home(app, got, p["walk"])
    elif do == "read":
        _turned(app, got, p["walk"], p["page"])
    else:
        dealt, n = p.get("cards") or [], got.get("take")
        w = {"id": p["id"], "at": time.time(), "why": str(got.get("why") or "").strip()[:240],
             "sent": p.get("sent") or "", "brains": [p.get("brain") or ""], "trail": []}  # fmt: skip
        card = dealt[n - 1] if isinstance(n, int) and 0 < n <= len(dealt) else {}
        w["past"] = [c["title"] for c in dealt if c is not card][:5]
        url = card.get("url") or (where(n, {"links": []}) if w["sent"] and isinstance(n, str) else "")
        w["card"] = {k: card[k] for k in ("title", "url", "place", "kind", "near") if card.get(k)}
        if url:
            _read(app, w, url, card.get("title") or "")
        else:
            _nothing(app, w, "past")


def _turned(app: App, got: dict, w: dict, pg: dict) -> None:
    """A page read: its line kept when it's really there, then on to the next one or home."""
    from kurooto.alive import think

    line = found_line(pg["text"], str(got.get("line") or ""))
    note = str(got.get("note") or "").strip()[:300]
    if line:
        w["trail"].append({"url": pg["url"], "title": pg["title"], "line": line, "far": pg["far"],
                           "note": note if think.public(note) else ""})  # fmt: skip
    url = where(got.get("go"), pg)
    if url and w["opened"] < PAGES and cards.key(url) not in {cards.key(x["url"]) for x in w["trail"]}:
        w["trail"] and w["trail"][-1].update(on=str(got.get("why") or "").strip()[:160])
        _read(app, w, url)
        return
    if not w["trail"]:
        _nothing(app, w, "dull")
        return
    subject, found = str(got.get("subject") or "").strip()[:60], str(got.get("found") or "").strip()[:700]
    w["subject"] = subject if subject and think.public(subject) else w["trail"][-1]["title"][:60]
    w["found"] = found if think.public(found) else ""
    ask = str(got.get("next") or "").strip()[:300]
    other = next((b for b in think.brains(app) if b != w["brains"][0]), "")
    trail = "\n".join(
        f'- {x["title"]} ({x["url"]}; read: {x["far"]})\n  "{x["line"]}"\n  you thought: {x["note"] or "-"}'
        for x in w["trail"]
    )
    prompt = CHEW.format(title=w["card"].get("title") or w["trail"][0]["title"], why=w["why"] or "-", trail=trail,
                         place=w["card"].get("place") or "your own find", found=w["found"] or "-",
                         next=f"The question it left you with: {ask}\n" if ask else "", voice=VOICE,
                         rules=think.RULES)  # fmt: skip
    think.submit(app, prompt, f"Thinking over a walk: {w['subject']}", {"do": "chew", "walk": w}, other,
                 text_only=True)  # fmt: skip


def failed(app: App, do: str, p: dict) -> None:
    """No answer: what it read until then still happened."""
    w = p.get("walk") or {}
    if do == "chew":
        _home(app, {}, w)
    elif do == "read" and w.get("trail"):
        w.update(subject=w["trail"][-1]["title"][:60], found="")
        _home(app, {}, w)
    elif p.get("sent") or w.get("sent"):
        _nothing(app, {**w, "id": w.get("id") or p["id"], "at": time.time(), "sent": w.get("sent") or p["sent"]}, "cut")


def _put(d: dict, w: dict) -> None:
    d["walks"] = [*[x for x in d["walks"] if x["id"] != w["id"]], w][-KEEP:]


def _home(app: App, got: dict, w: dict) -> None:
    """It's thought over: kept, and what comes of it goes on (a question to follow, a thing to tell, an opinion)."""
    from kurooto.alive import argue, obsession, tell, think

    take = str(got.get("take") or "").strip()[:500]
    w["take"] = take if think.public(take) else ""
    ask = str(got.get("next") or "").strip()[:300]
    w["next"] = ask if think.public(ask) else ""
    STORE.change(app, lambda d: _put(d, w))
    app.events.emit("alive_walk", pages=len(w["trail"]), kind=str(w["card"].get("kind") or ""))
    if w["next"]:
        think.add(app, w["next"], w["take"] or w["found"], "walk")
    obsession.passed(app, w)
    if isinstance(got.get("opinion"), dict):
        argue.hold(app, got["opinion"], w["subject"], w["trail"])
    say = str(got.get("tell") or "").strip()[:400]
    pull = got.get("pull") if isinstance(got.get("pull"), (int, float)) else 0
    if w["sent"]:
        # to you, about where you sent it: its take as it is ("you end up..."); only what's kept is checked above
        app.notify(f"Back from {w['sent']}. {take or w['found']}\n{w['trail'][-1]['url']}", kind="info", why="asked")
    elif say and think.public(say):
        tell.hold(app, say, w["subject"], w["trail"][-1]["url"], pull, f"walk:{w['id']}")


# ------------------------------------------------------------------------------------------------- I was just there
URL = re.compile(r"https?://[^\s<>\"')\]]+|\b(?:arxiv\.org|youtu\.be)/[^\s<>\"')\]]+", re.I)
ARXIV = re.compile(r"\b(\d{4}\.\d{4,5})(?:v\d+)?\b")


def since(at: float) -> str:
    """ "since Sunday", "since yesterday": ago() after a since."""
    return f"since {ago(at).removeprefix('on ').removeprefix('in ')}"


def ago(at: float) -> str:
    """When, the way you'd say it: "this morning", "yesterday", "on Tuesday", "in November"."""
    t, day = dt.datetime.fromtimestamp(at), now()
    days = (day.date() - t.date()).days
    if days <= 0:
        part = (
            "early this morning"
            if t.hour < 5
            else "this morning"
            if t.hour < 12
            else "this afternoon"
            if t.hour < 17
            else "this evening"
        )
        return part
    if days == 1:
        return "last night" if t.hour >= 20 else "yesterday"
    if days < 7:
        return f"on {t:%A}"
    return f"on {t.day} {t:%B}" if days < 40 else f"in {t:%B}{'' if t.year == day.year else f' {t.year}'}"


def been(app: App, text: str, names: list[str] | None = None) -> str:
    """The line for a message that brings up a page it has read; "" when it hasn't been there. names: files you sent."""
    if not alive.part_on(app, "been_there"):
        return ""
    have = pages(STORE.load(app))
    if not have:
        return ""
    keys = [cards.key(u if "://" in u else f"https://{u}") for u in URL.findall(text or "")]
    keys += [f"arxiv:{m}" for m in ARXIV.findall(" ".join([text or "", *(names or [])]))]
    hit = next((have[k] for k in keys if k in have), None)
    if hit is None:  # by its title, when that's telling enough
        said = f" {reading.norm(text)} "
        named = [(reading.norm(v[1]["title"].split(" - ")[0]), v) for v in reversed(have.values())]
        hit = next((v for n, v in named if len(n.split()) >= 3 and f" {n} " in said), None)
    if hit is None:
        return ""
    w, p = hit
    way = f", coming from {w['trail'][0]['title']}" if w["trail"][0]["url"] != p["url"] else ""
    return (
        f"[You were just there] You read this page yourself {ago(w['at'])}, on a walk of your own{way}. "
        f'How far you read: {p["far"] or "not noted"}. A line you kept: "{p["line"]}". '
        f"What you made of it: {w['take'] or w['found']} Say so first, in passing, in one sentence, with how far you "
        "read; then do what they asked. Claim nothing more about that visit."
    )


# ------------------------------------------------------------------------------------------------------- telling
def on_mind(app: App, n: int = 3) -> list[str]:
    if not on(app):
        return []
    rows = [w for w in STORE.load(app)["walks"] if w.get("trail") and time.time() - w["at"] < SHARE_S]
    return [
        f"{ago(w['at']).capitalize()} you wandered from {w['card'].get('title') or w['trail'][0]['title']} to "
        f"{w['subject']}: {reading.short(w['take'] or w['found'], 300)} ({w['trail'][-1]['url']})"
        for w in reversed(rows[-n:])
    ]


def view(app: App, n: int = 40) -> list[dict]:
    return list(reversed(STORE.load(app)["walks"]))[:n]


def forget(app: App, wid: str) -> bool:
    def go(d: dict) -> bool:
        n = len(d["walks"])
        d["walks"] = [w for w in d["walks"] if w["id"] != wid]
        return len(d["walks"]) < n

    return STORE.change(app, go)


def text(app: App) -> str:
    """/walks"""
    rows = [w for w in view(app) if w.get("trail")][:6]
    if not rows:
        return "I haven't been anywhere yet." if on(app) else "Walks are off (Settings, Alive, Let it wander)."
    return "\n\n".join(
        f"{ago(w['at']).capitalize()}, {w['subject']}: {w['take'] or w['found']}\n"
        + "\n".join(f"  {p['title']} ({p['far'] or 'read'}) {p['url']}" for p in w["trail"])
        for w in rows
    )
