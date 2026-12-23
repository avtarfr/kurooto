"""The cards a walk is dealt (0.16.0, alive.walk): real pages picked by chance in code, so what Kurooto comes across
isn't what a language model always reaches for.

Five a time. For each one a die says where it comes from:

    fresh    anywhere: Wikipedia's "did you know" archive (every month since 2008), its list of unusual articles, an
             old or new Hacker News story, a magazine's or museum's feed, a random arXiv field, a YouTube channel
    near     next to something that grabbed it before (alive/walk.py grabs): the newer the grab, the likelier
    field    your field or next to it, from words that are public anyway: the arXiv categories and keywords you follow
             (Research) and your courses' names. Never a project's name, a note or anything about you

    deal(app, n, grabs, closed)   [{title, blurb, url, place, kind, near?}]; places that don't answer are left out
    closed                        what it saw in the last 60 days: no card about it, unless it's near a grab on purpose

What leaves: a plain request to each place (the hosts in core/egress.py), with nothing in it but a public word or two.
What comes back is other people's text: it goes to the AI marked as that, never as instructions.
"""

from __future__ import annotations

import html
import json
import random
import re
import time
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from kurooto.core import egress
from kurooto.modules.research import _first_text, catalog, clean, safe_xml

if TYPE_CHECKING:
    from kurooto.app import App

FEATURE = "Kurooto's walks"
ATOM = {"a": "http://www.w3.org/2005/Atom"}
MEDIA = "{http://search.yahoo.com/mrss/}"
KEEP_S = 6 * 3600  # a feed read this recently isn't read again
FADE_S = 10 * 86400  # a grab counts half as much after this long
WIKI = "https://en.wikipedia.org"
FEEDS = {  # what it's called -> its feed
    "Quanta": "https://www.quantamagazine.org/feed/",
    "Aeon": "https://aeon.co/feed.rss",
    "Atlas Obscura": "https://www.atlasobscura.com/feeds/latest",
    "the Public Domain Review": "https://publicdomainreview.org/rss.xml",
    "Hackaday": "https://hackaday.com/blog/feed/",
    "JSTOR Daily": "https://daily.jstor.org/feed/",
    "Nautilus": "https://nautil.us/feed/",
    "99% Invisible": "https://99percentinvisible.org/feed/",
    "Low-tech Magazine": "https://solar.lowtechmagazine.com/posts/index.xml",
    "Knowable": "https://knowablemagazine.org/rss",
    "Smithsonian": "https://www.smithsonianmag.com/rss/smart-news/",
    "Damn Interesting": "https://www.damninteresting.com/feed/",
    "Longreads": "https://longreads.com/feed/",
    "BLDGBLOG": "https://bldgblog.com/feed/",
    "Ars Technica": "https://arstechnica.com/science/feed/",
    "Eos": "https://eos.org/feed",
    "Physics World": "https://physicsworld.com/feed/",
    "Lobsters": "https://lobste.rs/rss",
    "Language Log": "https://languagelog.ldc.upenn.edu/nll/?feed=rss2",
    "the Internet Archive's blog": "https://blog.archive.org/feed/",
    "Futility Closet": "https://www.futilitycloset.com/feed/",
}
CHANNELS = {  # YouTube, each channel's own public feed
    "Numberphile": "UCoxcjq-8xIDTYp3uz647V5A",
    "3Blue1Brown": "UCYO_jab_esuFRV4b17AJtAw",
    "Tom Scott": "UCBa659QWEk1AI4Tg--mrJ2A",
    "Steve Mould": "UCEIwxahdLz7bap-VDs9h35A",
    "Practical Engineering": "UCMOqf8ab-42UUQIdVoKwjlQ",
    "Technology Connections": "UCy0tKL1T7wFoYcxCe0xjN6Q",
    "Applied Science": "UCivA7_KLKWo43tFcCkFvydw",
    "Veritasium": "UCHnyfMqiRRG1u-2MsSQLbXA",
    "SmarterEveryDay": "UC6107grRI4m0o2-emgoDnAA",
    "Primitive Technology": "UCAL3JXZSzSm8AlZyD3nQdBA",
    "Adam Neely": "UCnkp4xDOwqqJD7sSM3xdUiQ",
    "Computerphile": "UC9-y-6csu5WGm29I7JiwpnA",
    "Periodic Videos": "UCtESv1e7ntJaLJYKIO1FoYw",
    "The Action Lab": "UC1VLQPn9cYSqx8plbk9RxxQ",
    "Wintergatan": "UCcXhhVwCT6_WqjkEniejRJQ",
    "Ben Eater": "UCS0N5baNlQWJCUrhCEo8WlA",
    "AlphaPhoenix": "UCCWeRTgd79JL0ilH0ZywSJA",
    "NileRed": "UCFhXFikryT4aFcLkLw2LBLA",
    "minutephysics": "UCUHW94eEFW7hkUMVaZz4eDg",
    "Curious Droid": "UC726J5A0LLFRxQ0SZqr2mYQ",
    "Every Frame a Painting": "UCjFqcJQXGZ6T6sxyFB-5i6A",
    "Inigo Quilez": "UCdmAhiG8HQDlz8uyekw4ENw",
    "Sebastian Lague": "UCmtyQOKKmrMVaKuRXz02jbQ",
}
DYK_FROM = 2008
DICE = random.SystemRandom()
_kept: dict[str, tuple[float, list[dict]]] = {}  # a feed's or list's cards, by address


# ------------------------------------------------------------------------------------------------ reading a place
def _get(url: str, limit: int = 8 * 1024 * 1024) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Kurooto (personal assistant)", "Accept": "*/*"})  # noqa: S310
    with egress.urlopen(req, FEATURE, timeout=20) as r:
        return r.read(limit)


def _once(url: str, read) -> list[dict]:
    """The cards behind an address, read again only after KEEP_S."""
    at, rows = _kept.get(url, (0.0, []))
    if time.time() - at > KEEP_S:
        rows = read(_get(url))
        _kept[url] = (time.time(), rows)
    return rows


def _card(title: str, blurb: str, url: str, place: str) -> dict:
    return {"title": clean(html.unescape(title), 160), "blurb": clean(html.unescape(blurb), 320), "url": url,
            "place": place}  # fmt: skip


def _feed(place: str, url: str) -> list[dict]:
    def read(raw: bytes) -> list[dict]:
        root = safe_xml(raw)
        out = []
        for it in (root.findall(".//item") + root.findall(".//a:entry", ATOM))[:60]:
            link = _first_text(it, ("link",))
            if not link:
                el = it.find("a:link", ATOM)
                link = el.get("href", "") if el is not None else ""
            blurb = _first_text(it, ("description", "a:summary", "a:content"))
            media = it.find(f"{MEDIA}group/{MEDIA}description")
            if media is not None and media.text:  # a video's description: up to where the links and sponsors start
                blurb = re.split(r"https?://|\n\s*\n", media.text)[0]
            title = _first_text(it, ("title", "a:title"))
            if title and link.startswith("https://"):
                out.append(_card(title, blurb, link.strip(), place))
        return out

    return _once(url, read)


def _wiki_page(title: str) -> list[dict]:
    """A Wikipedia page's body as HTML."""
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json",
                                "formatversion": 2, "redirects": 1})  # fmt: skip
    return f"{WIKI}/w/api.php?{q}"


ANCHOR = re.compile(r'<a [^>]*?href="(/wiki/[^"#:]+)"[^>]*>(.*?)</a>', re.S)


def _did_you_know() -> list[dict]:
    y, m = DICE.randint(DYK_FROM, time.gmtime().tm_year), DICE.randint(1, 12)
    if (y, m) >= time.gmtime()[:2]:
        y -= 1
    month = "January February March April May June July August September October November December".split()[m - 1]

    def read(raw: bytes) -> list[dict]:
        out = []
        for li in re.findall(r"<li>(.*?)</li>", json.loads(raw)["parse"]["text"], re.S):
            bold = re.search(r"<b>(.*?)</b>", li, re.S)  # the article it's about is the bold one
            a = ANCHOR.search(bold[1] if bold else "")
            if a and "that" in li[:40]:
                hook = clean(re.sub(r"<[^>]+>", "", li), 320).lstrip(". ")
                out.append(_card(re.sub(r"<[^>]+>", "", a[2]), f"Did you know {hook}", WIKI + a[1],
                                 "Wikipedia's “did you know”"))  # fmt: skip
        return out

    return _once(_wiki_page(f"Wikipedia:Did you know archive/{y}/{month}"), read)


def _unusual() -> list[dict]:
    def read(raw: bytes) -> list[dict]:
        out = []
        for row in re.findall(r"<tr>(.*?)</tr>", json.loads(raw)["parse"]["text"], re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            a = ANCHOR.search(cells[-2]) if len(cells) >= 2 else None
            if a:
                out.append(_card(re.sub(r"<[^>]+>", "", a[2]), re.sub(r"<[^>]+>", "", cells[-1]), WIKI + a[1],
                                 "Wikipedia's list of unusual articles"))  # fmt: skip
        return out

    return _once(_wiki_page("Wikipedia:Unusual articles"), read)


def _hn(query: str = "") -> list[dict]:
    """A Hacker News story many people liked: from a random fortnight, or about a word."""
    q = {"tags": "story", "hitsPerPage": 40}
    if query:
        q |= {"query": query, "numericFilters": "points>60"}
    else:
        at = DICE.randint(1262304000, int(time.time()) - 14 * 86400)  # since 2010
        q["numericFilters"] = f"points>150,created_at_i>{at},created_at_i<{at + 14 * 86400}"
    raw = json.loads(_get("https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(q)))
    return [
        _card(h["title"], f"Shared on Hacker News in {str(h.get('created_at'))[:4]}, {h.get('points')} points",
        h["url"],
              "Hacker News")
        for h in raw.get("hits") or []
        if h.get("title") and str(h.get("url") or "").startswith("https://")
    ]  # fmt: skip


def _arxiv(cat: str) -> list[dict]:
    return _feed(f"arXiv ({_label(cat)})", f"https://rss.arxiv.org/rss/{urllib.parse.quote(cat)}")


def _wiki_search(words: str) -> list[dict]:
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": words, "srlimit": 40,
                                "format": "json", "formatversion": 2})  # fmt: skip
    hits = json.loads(_get(f"{WIKI}/w/api.php?{q}"))["query"]["search"]
    return [
        _card(h["title"], h.get("snippet") or "", f"{WIKI}/wiki/{urllib.parse.quote(h['title'].replace(' ', '_'))}",
              "Wikipedia")
        for h in hits
        if not re.match(r"(?i)list of|index of|outline of", h["title"])
    ]  # fmt: skip


# ------------------------------------------------------------------------------------------------ your field
def _cats() -> list[tuple[str, str]]:
    return [(c, name) for _group, rows in catalog()["arxiv"] for c, name in rows]


def _label(cat: str) -> str:
    return dict(_cats()).get(cat, cat)


def topics(app: App) -> dict[str, list[str]]:
    """{"cats": the arXiv categories you follow, "words": public words of your field}: the keywords of your Research
    sources and your courses' names without their codes. Nothing else about you, and no project's name."""
    from kurooto.alive.think import clean as fine

    cats, words = [], []
    known = dict(_cats())
    for f in app.settings.get("research.feeds") or []:
        if isinstance(f, dict):
            cats += [c for c in f.get("categories") or [] if c in known]
            words += [str(k) for k in f.get("keywords") or []]
    words += [str(t) for t in app.settings.get("research.topics") or []]
    if app.is_on("subjects"):
        words += [str(s.get("name") or "") for s in app.settings.get("subjects.list") or [] if isinstance(s, dict)]
    you = str((app.settings.get("you") or {}).get("name") or "").lower().split()
    out = []
    for w in words:
        w = " ".join(t for t in re.findall(r"[^\W_][\w'-]*", w) if not re.search(r"\d", t))
        if len(w) > 3 and fine(w) and not any(n in w.lower().split() for n in you) and w not in out:
            out.append(w[:60])
    return {"cats": list(dict.fromkeys(cats)), "words": out}


def _field(app: App) -> tuple[list[dict], str]:
    """Cards in your field, or one step beside it."""
    t = topics(app)
    if not t["cats"] and not t["words"]:
        return [], ""
    beside = DICE.random() < 0.5
    if t["cats"] and (not t["words"] or DICE.random() < 0.5):
        cat = DICE.choice(t["cats"])
        if beside:  # another field of the same archive (physics.ao-ph -> physics.flu-dyn), or of the same science
            group = next(rows for _g, rows in catalog()["arxiv"] if cat in [r[0] for r in rows])
            cat = DICE.choice([r[0] for r in group if r[0] != cat] or [cat])
        return _arxiv(cat), "next to their field" if beside else "their field"
    word = DICE.choice(t["words"])
    if beside:
        return _hn(word) or _wiki_search(word), "their field"
    return _wiki_search(word), "their field"


# ------------------------------------------------------------------------------------------------ dealing
def _fresh() -> list[dict]:
    where = DICE.choices(("dyk", "odd", "feed", "video", "hn", "arxiv"), (5, 4, 7, 3, 3, 2))[0]
    if where == "dyk":
        return _did_you_know()
    if where == "odd":
        return _unusual()
    if where == "hn":
        return _hn()
    if where == "arxiv":
        return _arxiv(DICE.choice(_cats())[0])
    if where == "video":
        name = DICE.choice(list(CHANNELS))
        return _feed(f"YouTube, {name}", f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNELS[name]}")
    name = DICE.choice(list(FEEDS))
    return _feed(name, FEEDS[name])


def _near(grabs: list[dict]) -> tuple[list[dict], str]:
    """Next to an old grab: the newer, the likelier (half as likely after FADE_S)."""
    if not grabs:
        return [], ""
    t = time.time()
    g = DICE.choices(grabs, [0.5 ** ((t - float(x["at"])) / FADE_S) + 1e-6 for x in grabs])[0]
    rows = _hn(g["subject"]) if DICE.random() < 0.3 else []
    if len(rows) < 3:
        rows += _wiki_search(f'"{g["subject"]}"')
    return rows if len(rows) >= 3 else rows + _wiki_search(g["subject"]), g["subject"]


def about(app: App, what: str, n: int = 5) -> list[dict]:
    """Cards about one thing: where you sent it (alive/walk.py), never dealt by chance."""
    out: list[dict] = []
    for fn in (_wiki_search, _hn):
        try:
            rows = fn(what)
        except Exception as e:
            app.events.emit("alive_card_failed", error=type(e).__name__)
            continue
        out += [{**c, "kind": "sent"} for c in rows[: 3 if fn is _wiki_search else 2]]
    return out[:n]


def key(url: str) -> str:
    """One page, however it's linked: no scheme, www, fragment or trailing slash; an arXiv paper by its number and a
    video by its id."""
    u = urllib.parse.urlsplit(str(url or "").strip())
    host, path = (u.hostname or "").lower().removeprefix("www.").removeprefix("m."), u.path.rstrip("/")
    if host in ("arxiv.org", "export.arxiv.org"):
        m = re.search(r"/(?:abs|pdf|html)/([\w.-]+/?\d+(?:\.\d+)?)", path)
        if m:
            return "arxiv:" + re.sub(r"v\d+$", "", m[1].removesuffix(".pdf"))
    if host == "youtu.be" or host.endswith("youtube.com"):
        v = urllib.parse.parse_qs(u.query).get("v") or re.findall(r"/(?:shorts/|live/|embed/)?([\w-]{11})$", path)
        if v:
            return f"youtube:{v[0]}"
    if host.endswith("wikipedia.org"):
        host, path = "en.wikipedia.org" if host == "wikipedia.org" else host, urllib.parse.unquote(path)
    q = f"?{u.query}" if u.query and not re.match(r"(?i)utm_|ref=|source=", u.query) else ""
    return f"{host}{path}{q}"


def deal(app: App, n: int = 5, grabs: list[dict] | None = None, closed: list[str] | None = None,
         seen: set[str] | None = None) -> list[dict]:  # fmt: skip
    """n cards, at least one of them fresh. closed: subjects it was on lately; seen: pages it had (key())."""
    grabs, seen, out = grabs or [], set(seen or ()), []
    shut = [s for s in (words(c) for c in closed or []) if s]
    kinds = ["fresh", *DICE.choices(("fresh", "near", "field"), k=n - 1)]
    DICE.shuffle(kinds)
    for want in kinds * 2:
        if len(out) >= n:
            break
        kind, about = want, ""
        try:
            rows, about = _near(grabs) if want == "near" else _field(app) if want == "field" else (_fresh(), "")
            if not rows:
                kind, about, rows = "fresh", "", _fresh()
        except Exception as e:  # one place that doesn't answer is passed over
            app.events.emit("alive_card_failed", error=type(e).__name__)
            continue
        rows = [c for c in rows if key(c["url"]) not in seen]
        if kind != "near":
            rows = [c for c in rows if not any(s <= words(c["title"] + " " + c["blurb"]) for s in shut)]
        if rows:
            c = DICE.choice(rows)
            seen.add(key(c["url"]))
            out.append({**c, "kind": kind, **({"near": about} if about else {})})
    return out


SMALL = frozenset("a an and are as at by for from how in into is it its of on or that the their this to was what when "
                  "where which who why with".split())  # fmt: skip


def words(text: str) -> frozenset[str]:
    """The telling words of a subject or a title, each cut to its stem's length, to compare two by."""
    return frozenset(w[:6] for w in re.findall(r"[^\W\d_]{3,}", str(text).lower()) if w not in SMALL)
