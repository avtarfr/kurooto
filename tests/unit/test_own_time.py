"""Its own time (0.16.0, kurooto/alive/): walks on real pages, what has hold of it, arguments, the bench, bets,
runs that died, telling a thing once, its weather, and calls. No network: pages come from a dict."""

from __future__ import annotations

import datetime as dt
import json
import time
from types import SimpleNamespace as NS

import pytest

from kurooto.alive import (
    argue,
    bench,
    bets,
    cards,
    loop,
    obsession,
    oncall,
    reading,
    roam,
    shared,
    state,
    tell,
    think,
    walk,
    watch,
    weather,
)
from kurooto.alive import looked as dead
from kurooto.core import tidy
from kurooto.core.clock import now
from kurooto.core.tools import page_links
from kurooto.mind import promises
from kurooto.providers.base import Result, Verdict

EEL = "https://en.wikipedia.org/wiki/Eel"
SEA = "https://en.wikipedia.org/wiki/Sargasso_Sea"
LINE = "Eels swim thousands of kilometres to the Sargasso Sea and nobody has ever seen them spawn there"
SEA_LINE = "It is the only sea without a land boundary, held in place by four ocean currents around it"
PAGES = {
    EEL: ("Eel - Wikipedia", f"# Eel - Wikipedia\n\nThe eel is a fish.\n\n{LINE}.", [["the Sargasso Sea", SEA]]),
    SEA: ("Sargasso Sea - Wikipedia", f"# Sargasso Sea - Wikipedia\n\n{SEA_LINE}. Eels go there.", []),
}


@pytest.fixture
def own(env, monkeypatch):
    """Alive on, every part of its own time on, answers in the same thread, pages from PAGES."""
    env.on("mind", "alive")
    app = env.app
    app.settings.set("alive.think", True)
    s = NS(app=app, asked=[], sent=[], asks=[], raised=[], where="on_phone", pages=dict(PAGES))
    monkeypatch.setattr(think, "brains", lambda app: ["claude", "agy"])
    monkeypatch.setattr(think, "_spawn", lambda fn, *a: fn(*a))
    monkeypatch.setattr(state, "name", lambda app: s.where)
    monkeypatch.setattr(app, "notify", lambda text, **kw: s.sent.append((text, kw)))
    monkeypatch.setattr(app.ask, "ask", lambda text, options=None, **kw: s.asks.append((text, options, kw)))
    monkeypatch.setattr(loop, "bring_up", lambda app, thing: s.raised.append(thing) or "message")

    def submit(prompt, **kw):
        s.asked.append((prompt, kw))
        return f"j{len(s.asked)}"

    def page(self, url, got=None):
        title, text, links = s.pages.get(url, ("", None, []))
        if got is not None:
            got["url"] = url
            got.get("links", []).extend(links)
        return text, ""

    monkeypatch.setattr(app.jobs, "submit", submit)
    monkeypatch.setattr("kurooto.core.tools.FileTools.page", page)

    def answer(**got):
        """The AI's answer to the newest request."""
        _prompt, kw = s.asked[-1]
        job = NS(id=f"j{len(s.asked)}", title=kw.get("title", ""))
        think.answered(app, job, Result(Verdict.OK, json.dumps(got)), kw["then_payload"])

    s.answer = answer
    s.last = lambda: s.asked[-1][0]
    return s


# ------------------------------------------------------------------------------------------------------------ pages
def test_a_line_counts_only_when_it_is_on_the_page():
    text = PAGES[EEL][1]
    assert reading.found_line(text, LINE) and reading.found_line(text, f'"{LINE}."')
    assert reading.found_line(text, "Eels are born in the Thames every spring, as anyone in London will tell you") == ""
    assert reading.found_line(text, "The eel") == ""  # too short to prove anything
    wrong = LINE.replace("thousands of kilometres", "40 kilometres")
    assert "40" not in reading.found_line(text, wrong)  # a figure that isn't there never gets through


def test_where_it_may_go_next():
    pg = {"links": [["the sea", SEA]]}
    assert reading.where(1, pg) == SEA and reading.where("1", pg) == SEA and reading.where(EEL, pg) == EEL
    for no in (0, 2, None, True, "", "home", "file:///etc/passwd", "javascript:alert(1)", f"{EEL}?q={'x' * 60}"):
        assert reading.where(no, pg) == ""


def test_a_title_loses_the_sites_name_and_nothing_else():
    assert reading.name("Eel - Wikipedia", EEL) == "Eel"
    assert reading.name("Eels - a love story", EEL) == "Eels - a love story"


def test_long_text_ends_at_a_sentence_or_a_word():
    assert reading.short("One two three. Four five six seven", 20) == "One two three."
    assert reading.short("Onetwothree fourfive sixseven", 15) == "Onetwothree…"


def test_a_long_page_is_cut_to_what_bears_on_the_question():
    filler = "\n".join(f"Paragraph {i} about nothing in particular at all, really. {'bla ' * 60}" for i in range(80))
    text = f"# Start\n{filler}\nThe eel larvae drift for three years before they reach the coast.\n{filler}"
    got = reading.passages(text, "how long do eel larvae drift", 4000)
    assert len(got) < 5000 and got.startswith("# Start") and "drift for three years" in got and "[...]" in got


def test_links_come_from_the_text_not_the_menu():
    raw = (
        b'<nav><a href="/wiki/Main_Page">Main page</a></nav><p>They swim to the <a href="/wiki/Sargasso_Sea">Sargasso '
        b'Sea</a> and <a href="#cite">[1]</a> <a href="javascript:x()">x</a></p>'
    )
    got = page_links(raw, "text/html", EEL)
    assert [SEA] == [u for _t, u in got] and got[0][0].split() == ["Sargasso", "Sea"]


# ------------------------------------------------------------------------------------------------------------ walks
def _card(title="Eel", url=EEL, **kw):
    return {"title": title, "url": url, "place": "Wikipedia", "blurb": "", "kind": "fresh", **kw}


@pytest.fixture
def dealt(monkeypatch):
    monkeypatch.setattr(cards, "deal", lambda app, n=5, *a: [_card(), _card("Sea", SEA)])
    monkeypatch.setattr(cards, "about", lambda app, what, n=5: [_card()])


def _walked(own, **chew):
    walk.step(own.app, ["claude", "agy"])
    own.answer(take=1, why="nobody has seen it")
    own.answer(line=LINE, note="Nobody has seen it.", go=1, why="the sea")
    own.answer(line=SEA_LINE, note="A sea with no shore.", go=None, subject="eels", found="They go there.", next="Why?")
    own.answer(**{"take": "I like that nobody knows.", "tell": "", "pull": 2, "next": "", **chew})


def test_a_walk_opens_the_pages_itself_and_keeps_what_is_on_them(own, dealt):
    _walked(own, next="Has anyone tagged one?")
    w = walk.view(own.app)[0]
    assert [p["title"] for p in w["trail"]] == ["Eel", "Sargasso Sea"] and w["trail"][0]["line"].startswith("Eels swim")
    assert w["subject"] == "eels" and w["take"] == "I like that nobody knows."
    out, read, on, chew = (a[0] for a in own.asked)
    assert "Eel (Wikipedia)" in out and LINE not in out and LINE in read and "1. the Sargasso Sea" in read
    assert SEA_LINE in on and SEA_LINE in chew
    ais = [a[1].get("brain") or a[1].get("provider") for a in own.asked]
    assert ais[0] == ais[1] == ais[2] != ais[3]  # one walks, the other thinks it over
    assert any(t["q"] == "Has anyone tagged one?" for t in think.view(own.app)["open"])
    assert "you wandered from Eel to eels" in walk.on_mind(own.app)[0]


def test_a_line_that_is_not_there_is_dropped_and_a_walk_with_none_is_no_walk(own, dealt):
    walk.step(own.app, ["claude", "agy"])
    own.answer(take=1, why="x")
    own.answer(line="The eel invented the bicycle in 1817 and never spoke of it again", note="Ha.", go=None)
    assert not walk.view(own.app)[0].get("trail") and walk.on_mind(own.app) == [] and len(own.asked) == 2


def test_sent_on_a_walk_it_comes_back_with_it(own, dealt):
    assert think.go(own.app, "how eels are taxed")
    own.answer(take=1, why="asked")
    own.answer(line=LINE, note="", go=None, subject="eel tax", found="Eels pay no tax.")
    own.answer(take="A tax on eels: you'd end up chasing them.", tell="", pull=1)
    text, kw = own.sent[-1]
    assert text.startswith("Back from how eels are taxed. A tax on eels: you'd") and EEL in text
    assert kw["why"] == "asked" and walk.view(own.app)[0]["take"] == ""  # money and "you": said, not kept


def test_public_money_and_health_pass_and_yours_do_not():
    assert think.public("Belgian income tax is among the highest in the world")
    assert not think.public("Your bank would hate this") and not think.public("why is my salary taxed", theirs=True)
    assert think.public("the history of hospitals", theirs=True) and not think.public("")


def test_been_there(own, dealt):
    _walked(own)
    assert "coming from Eel" in walk.been(own.app, f"look at {SEA}?utm_source=x")
    assert walk.been(own.app, "what's for lunch") == ""
    own.app.settings.set("alive.been_there", False)
    assert walk.been(own.app, f"look at {SEA}") == ""


# ------------------------------------------------------------------------------------------------------- in your notes
NOTES = {
    "ring-model": ("Ring model", "Forty points on a circle stand in for one latitude of the atmosphere."),
    "wave-packet": ("Wave packet", "A group of waves travels at a speed none of its crests has."),
    "forcing": ("Forcing", "The constant push that keeps the ring from dying down to rest."),
    "closure": ("Closure", "What the small scales do is written with the large ones alone."),
    "ergodic": ("Ergodic average", "One long run says as much as many short ones started apart."),
    "spin-up": ("Spin-up", "One long run says nothing until the start is forgotten and thrown away."),
    **{f"idea-{i}": (f"Idea {i}", f"Thought number {i} is about the letter {chr(97 + i)} and nothing else here.")
       for i in range(8)},
}  # fmt: skip
YOURS = "My own remark, kept as I wrote it."


@pytest.fixture
def zettel(own, monkeypatch):
    own.app.settings.set("notes.layout", "zettelkasten")
    own.app.settings.set("integrate.embeddings", "off")
    own.app.settings.set("modules.enabled", [*own.app.settings.get("modules.enabled"), "integrate"])
    d = own.app.workspace / "zettel"
    d.mkdir(parents=True, exist_ok=True)
    for s, (title, line) in NOTES.items():
        (d / f"{s}.md").write_text(f"---\nid: zettel/{s}\ntags: [zettel]\n---\n# {title}\n\n{line}\n\n{YOURS}\n")
    with (d / "ring-model.md").open("a") as f:
        f.write("\n## Links\n- needs:: [[zettel/forcing]] — without the push the ring comes to rest\n")
    roam._held.clear()
    monkeypatch.setattr(roam, "deal", lambda g, d, n=5: [("zettel/ring-model", "hub"), ("zettel/ergodic", "old")])
    own.note = lambda s: (d / f"{s}.md").read_text()
    own.door = lambda title: next(
        int(ln.split(".")[0]) for ln in own.last().split("Doors,")[1].split("\n") if f" {title} (" in ln
    )
    return own


def _roamed(own, **mull):
    """In at the ring, through the door to its forcing, home."""
    roam.step(own.app, ["claude", "agy"])
    ring = next(ln for ln in own.last().split("\n") if "from 1: Forcing (" in ln)
    own.answer(
        take=1, why="a circle", line=NOTES["ring-model"][1], note="Forty is not many.", go=int(ring.split(".")[0])
    )
    own.answer(line=NOTES["forcing"][1], note="A push.", go=None, subject="the ring")
    own.answer(**{"take": "It only lives because it's pushed.", "tell": "", "pull": 1, "next": "", **mull})


def test_it_wanders_through_the_notes_and_keeps_what_is_in_them(zettel):
    _roamed(zettel, next="How weak may the push get?")
    look, on, mull = (a[0] for a in zettel.asked)
    assert "14 concepts" in look and "Forty points on a circle" in look and "One long run says as much" in look
    assert "needs: without the push the ring comes to rest" in look and "## Links" not in look
    assert "You went on to this one:" in on and "Forty is not many." in on and "ring model" not in on.split("Doors,")[1]
    assert NOTES["forcing"][1] in mull and "Forty points" in mull
    ais = [a[1]["brain"] for a in zettel.asked]
    assert ais[0] == ais[1] != ais[2] and all(a[1]["text_only"] is True for a in zettel.asked)
    w = roam.view(zettel.app)[0]
    assert [x["title"] for x in w["trail"]] == ["Ring model", "Forcing"] and w["subject"] == "the ring"
    assert "their notes, from Ring model to Forcing: It only lives" in think.on_mind(zettel.app)[0]
    t = next(t for t in think.view(zettel.app)["open"] if t["q"] == "How weak may the push get?")
    assert t["from"] == "notes" and "the ring: It only lives" in roam.text(zettel.app)
    assert zettel.app.modules["alive"].page()["roams"][0]["id"] == w["id"] and roam.forget(zettel.app, w["id"])


def test_a_line_that_is_not_in_the_note_is_no_find(zettel):
    roam.step(zettel.app, ["claude"])
    zettel.answer(take=2, why="x", line="Ergodic averages were invented by a cat in Vienna in 1931", go=None)
    assert not roam.view(zettel.app)[0].get("trail") and roam.on_mind(zettel.app) == [] and len(zettel.asked) == 1


def _two(own, a="closure", b="ring-model"):
    """The numbers of two notes when it thinks them over: one it was in, one beside it."""
    nums = own.asked[-1][1]["then_payload"]["nums"]
    return nums.index(f"zettel/{a}") + 1, nums.index(f"zettel/{b}") + 1


@pytest.fixture
def beside(zettel, monkeypatch):
    """Closure lies close to everything, with no link."""
    monkeypatch.setattr(roam.Graph, "near", lambda g, s, most=4: ["zettel/closure"] if s != "zettel/closure" else [])
    roam.step(zettel.app, ["claude", "agy"])
    zettel.answer(take=1, why="a circle", line=NOTES["ring-model"][1], note="", go=None, subject="the ring")
    return zettel


REASON = "the ring is the smallest model on which a closure of the small scales can be tried out"


def test_a_link_it_draws_is_a_line_with_a_reason_and_can_be_undone(beside):
    before = beside.note("closure")
    a, b = _two(beside)
    link = {"from": a, "to": b, "relation": "used-in", "reason": REASON, "sure": 0.9}
    beside.answer(take="A closure needs a place to be tried.", link=link, pull=1)
    after = beside.note("closure")
    assert after.startswith(before.rstrip("\n")) and f"- used-in:: [[zettel/ring-model]] — {REASON}" in after
    row = tidy.rows(beside.app)[0]
    assert row["what"] == "Linked “Closure” to “Ring model”" and "You linked Closure" in roam.on_mind(beside.app)[0]
    assert "Undone" not in tidy.reverse(beside.app, row["id"]) and beside.note("closure") == before
    assert roam.view(beside.app)[0]["link"]["undone"] and "you took it out" in roam.text(beside.app)
    g = roam.graph(beside.app)
    nums = ["zettel/ring-model", "zettel/closure"]
    assert roam._link(beside.app, g, {**link, "from": 2, "to": 1}, nums, 1) == {}  # taken out: never drawn again


@pytest.mark.parametrize(
    "bad",
    [
        {"sure": 0.4},
        {"reason": "related to it"},
        {"relation": "likes"},
        {"to": 9},
        {"off": "alive.roam_links"},
        {"off": "integrate"},
    ],
)
def test_a_weak_link_is_not_drawn(beside, bad):
    if bad.get("off") == "integrate":
        on = beside.app.settings.get("modules.enabled")
        beside.app.settings.set("modules.enabled", [m for m in on if m != "integrate"])
    elif bad.get("off"):
        beside.app.settings.set(bad["off"], False)
    before, (a, b) = beside.note("closure"), _two(beside)
    link = {"from": a, "to": b, "relation": "used-in", "reason": REASON, "sure": 0.9, **bad}
    beside.answer(take="Hm.", link=link, pull=1)
    assert (
        beside.note("closure") == before and tidy.rows(beside.app) == [] and roam.view(beside.app)[0]["take"] == "Hm."
    )


def test_two_notes_that_do_not_agree_are_followed_not_announced(zettel, monkeypatch):
    monkeypatch.setattr(roam, "deal", lambda g, d, n=5: [("zettel/ergodic", "old"), ("zettel/spin-up", "new")])
    monkeypatch.setattr(roam.Graph, "near", lambda g, s, most=4: ["zettel/spin-up"] if s == "zettel/ergodic" else [])

    def there(**clash):
        roam.step(zettel.app, ["claude"])
        zettel.answer(take=1, why="x", line=NOTES["ergodic"][1], note="", go=zettel.door("Spin-up"))
        zettel.answer(line=NOTES["spin-up"][1], note="", go=None, subject="long runs")
        zettel.answer(take="They can't both be right.", tell="Two of your notes disagree about long runs.", pull=5,
                      clash={"a": 1, "a_line": NOTES["ergodic"][1], "b": 2, "b_line": NOTES["spin-up"][1],
                             "why": "One throws the start away.", **clash})  # fmt: skip

    there(b_line="Nobody has ever made a long run and lived to tell the tale")
    assert not think.view(zettel.app)["open"] and not tell.held(zettel.app)  # made up: not followed, not told
    there()
    t = think.view(zettel.app)["open"][0]
    assert "“Ergodic average” or “Spin-up”" in t["q"] and "thrown away" in t["steps"][0]["found"]
    assert tell.held(zettel.app)["url"] == "In your notes: Ergodic average, Spin-up"


def test_private_notes_and_lines_never_leave(zettel):
    d = zettel.app.workspace / "zettel"
    (d / "ergodic.md").write_text("---\ntags: [zettel, private]\n---\n# Ergodic average\n\nOne long run.\n")
    ring = d / "ring-model.md"
    ring.write_text(ring.read_text().replace(YOURS, "My bank account is empty.\nMy mood was low."))
    g = roam.Graph(zettel.app)
    assert roam.shown(g, "zettel/ergodic") == ("", "")
    text, far = roam.shown(g, "zettel/ring-model")
    assert "Forty points" in text and "bank" not in text and "mood" not in text and far == "all of it"


def test_what_it_reads_of_a_note(zettel):
    ring = zettel.app.workspace / "zettel" / "ring-model.md"
    seen = "<!-- kurooto:seen -->\n## Seen in\n- [[sources/x|A book]] pp. 2–3\n<!-- /kurooto:seen -->\n"
    lines = "The sum is $2x + 1$.\nEach token has a depression.\nThe password is hunter2.\nWe took out a loan.\n"
    ring.write_text(
        ring.read_text().replace("\n## Links", f"\n{lines}\n---\nSource: A book, pp. 2–3\n\n{seen}\n## Links")
    )
    text, _far = roam.shown(roam.Graph(zettel.app), "zettel/ring-model")
    assert "$2x + 1$" in text and "Each token has a depression." in text
    assert not any(x in text for x in ("hunter2", "loan", "Source:", "Seen in", "A book", "---"))


def test_it_says_names_not_numbers(zettel):
    _roamed(
        zettel, take="Notes 1 and 2 are one thing. Note 47 isn't, nor is note 2.5.", next="Is the note 2 push needed?"
    )
    assert roam.view(zettel.app)[0]["take"].startswith(
        "Ring model and Forcing are one thing. Note 47 isn't, nor is note 2.5"
    )
    assert any(t["q"] == "Is Forcing push needed?" for t in think.view(zettel.app)["open"])


def test_sent_into_the_notes(zettel):
    alive = zettel.app.modules["alive"]
    assert "nothing on eels" in alive._roam(None, "eels") and alive._roam(None, "my salary").startswith("Not there")
    assert (
        alive._roam(None, "wave packet").startswith("Going in") and "They sent you in, to: wave packet" in zettel.last()
    )
    assert "Wave packet" in zettel.last() and "Closure (they" not in zettel.last()
    zettel.answer(take=1, line=NOTES["wave-packet"][1], note="", go=None, subject="waves")
    zettel.answer(take="The group is the thing.", pull=1)
    assert zettel.sent[-1][0].startswith("Back from your notes on wave packet. The group is the thing.")
    g = roam.graph(zettel.app)
    assert roam.about(g, "waves")[0] == ("zettel/wave-packet", "sent")
    assert roam.about(g, "forgotten starts") == [("zettel/spin-up", "sent")]  # not the note that only has "started"
    assert roam.about(g, "the nothing eels") == []  # "nothing" is everywhere here, eels aren't
    think._change(zettel.app, lambda d: d.update(busy={"job": "x", "at": time.time()}))
    assert "After that" in alive._roam(None, "forcing") and think._load(zettel.app)["sent"] == ["notes", "forcing"]
    think._change(zettel.app, lambda d: d.update(busy={}, last=0))
    assert think.tick(zettel.app) == "roam" and "They sent you in, to: forcing" in zettel.last()


@pytest.mark.parametrize(
    ("said", "where"),
    [
        ("wander through my notes", ""),
        ("go for a walk in my notes about chaos", "chaos"),
        ("take a walk through my notes", ""),
        ("Kurooto, roam my notes on eels.", "eels"),
        ("search my notes about chaos", None),
        ("go for a walk to the harbour", None),
    ],
)
def test_the_words_for_it(said, where):
    from kurooto.modules.alive import ROAM

    m = ROAM.match(said)
    assert (m and (m[1] or "")) == where


def test_the_hand_is_dealt_by_chance_from_what_it_was_not_in(zettel, monkeypatch):
    monkeypatch.undo()  # the real deal
    zettel.app.settings.set("notes.layout", "zettelkasten")
    g = roam.Graph(zettel.app)
    d = {"walks": [{"at": time.time(), "trail": [{"slug": "zettel/ring-model"}]}]}
    hands = [roam.deal(g, d) for _ in range(20)]
    assert all(len({s for s, _k in h}) == 5 for h in hands) and len({tuple(h) for h in hands}) > 5
    assert "zettel/ring-model" not in {s for h in hands for s, _k in h}
    assert g.near("zettel/ergodic", 1) == ["zettel/spin-up"]  # by their words, without vectors
    assert g.into["zettel/forcing"] == ["zettel/ring-model"] and g.linked("zettel/forcing", "zettel/ring-model")


def test_too_few_notes_and_it_stays_out(own):
    assert roam.due(own.app) == 40.0 and roam.step(own.app, ["claude"]) == "" and not own.asked
    assert roam.due(own.app) < 1 and "isn't much" in roam.text(own.app)


def test_near_in_meaning_uses_the_vectors_that_are_there(zettel):
    from kurooto.core import conceptgraph as cg

    g = roam.Graph(zettel.app)
    db = zettel.app.modules["integrate"].dir / "vectors.db"
    assert cg.kept_vectors(g.index, db) == {} and not db.exists()
    store, tag = cg.VectorStore(db), cg.HttpEmbedder("ollama").tag
    v = {"zettel/ring-model": [1.0, 0.0], "zettel/closure": [0.8, 0.6], "zettel/forcing": [0.9, 0.4],
         "zettel/idea-1": [0.0, 1.0], "zettel/idea-2": [1.0, 0.01]}  # fmt: skip
    for s, x in v.items():
        store.put(cg.text_hash(tag + g.index.doc_text(g.notes[s])), x)
    store.close()
    assert roam.Graph(zettel.app).near("zettel/ring-model") == ["zettel/closure"]  # not the linked one, not a copy


# -------------------------------------------------------------------------------------------------------- telling once
def test_told_once_anywhere_and_then_it_is_spent(own):
    text = "Nobody has ever seen an eel spawn, and we've been looking since Aristotle"
    assert not tell.hold(own.app, "Meh, a fish.", "fish", EEL, 1, "walk:1")
    assert tell.hold(own.app, text, "eels", EEL, 5, "walk:2")
    assert "since Aristotle" in tell.on_mind(own.app)
    assert not tell.heard(own.app, "It will rain today.", "chat") and tell.held(own.app)
    promises.said(own.app, "By the way: nobody has ever seen an eel spawn, looking since Aristotle.", "answer")
    assert not tell.held(own.app) and tell.on_mind(own.app) == "" and tell.tick(own.app) == ""
    assert "[Where that came from]" in tell.line(own.app, "says who?") and EEL in tell.line(own.app, "source?")
    assert [m["kind"] for m in shared.view(own.app)] == ["told"]


def test_unsaid_for_long_it_becomes_one_message_but_not_while_you_sleep(own):
    tell.hold(own.app, "Nobody has seen an eel spawn.", "eels", EEL, 5, "walk:2")
    assert tell.tick(own.app) == "" and not own.sent
    tell.STORE.change(own.app, lambda d: d["held"].update(at=time.time() - 9 * 3600))
    own.where = "asleep"
    assert tell.tick(own.app) == ""
    own.where = "on_phone"
    assert tell.tick(own.app) == "message" and tell.tick(own.app) == "" and len(own.sent) == 1


@pytest.mark.parametrize("said, it_is", [("what?", True), ("huh what is it", True), ("what time is it", False)])
def test_your_what_after_a_huh(own, said, it_is):
    tell.hold(own.app, "Nobody has seen an eel spawn.", "eels", EEL, 5, "walk:2")
    assert not tell.asked(own.app, said)  # it said nothing yet
    tell.STORE.change(own.app, lambda d: d.update(huh=time.time()))
    assert tell.asked(own.app, said) is it_is
    if it_is:
        assert tell.what(own.app).startswith("Nobody") and tell.what(own.app) == "Nothing, it's gone."


# -------------------------------------------------------------------------------------------------------- an obsession
def test_what_keeps_pulling_becomes_one_obsession_and_ends_in_a_verdict(own):
    for i in range(obsession.HOOK):
        w = {"id": f"w{i}", "at": time.time(), "subject": "eels", "take": "Odd.", "found": "", "next": "",
             "card": {"kind": "near", "near": "eels"},
             "trail": [{"url": f"{EEL}{i}", "title": "Eel", "line": LINE, "note": "", "far": "all"}]}  # fmt: skip
        obsession.passed(own.app, w)
    o = obsession.now(own.app)
    assert o and "eel" in o["topic"].lower()
    assert obsession.step(own.app, ["claude", "agy"]) == "dig"
    own.answer(pages=[SEA])
    assert SEA_LINE in own.last() and "You went digging." in own.last()
    own.answer(source={"page": 1, "line": SEA_LINE}, note="No shore at all.", wrong="", next="currents")
    assert obsession.now(own.app)["digs"][-1]["line"].startswith("It is the only sea")
    for _ in range(obsession.DRY):
        obsession.step(own.app, ["claude"])
        own.answer(pages=[])
        own.answer(source=None, note="", next="")
    assert obsession.step(own.app, ["claude"]) == "verdict"
    own.answer(verdict="Eels win.", loose="Where do they spawn?", tell="")
    assert not obsession.now(own.app) and obsession.view(own.app)["past"][0]["verdict"] == "Eels win."


# --------------------------------------------------------------------------------------------------------- arguments
VIEW = {"claim": "Eels are the best fish there is", "why": "Nobody knows how they do it", "flips": "a better fish"}


def _objected(own):
    argue.hold(own.app, VIEW, "eels", [{"url": EEL}])
    said = argue.object(own.app, {"view": VIEW["claim"], "objection": "Salmon are better, they climb waterfalls"})
    assert "not switching sides on the spot" in said and "a better fish" in said
    argue.step(own.app, ["claude", "agy"])
    own.answer(pages=[EEL])
    assert LINE in own.last() and "Salmon are better" in own.last()


@pytest.mark.parametrize("outcome, then", [("stand", "held"), ("changed", "changed")])
def test_it_looks_before_it_gives_in(own, outcome, then):
    _objected(own)
    own.answer(outcome=outcome, trail=[{"page": 1, "line": LINE}], claim="Salmon are fine too", flips="x", say="So.")
    v = argue.view(own.app)[0]
    assert v["state"] == then and (v["claim"] == "Salmon are fine too") is (outcome == "changed")
    assert "So." in own.raised[0].text


def test_no_page_behind_it_means_no_verdict(own):
    _objected(own)
    own.answer(outcome="changed", trail=[{"page": 1, "line": "Salmon beat eels in every known contest, says everyone"}],
               claim="Salmon win", flips="x", say="You were right.")  # fmt: skip
    assert argue.view(own.app)[0]["claim"] == VIEW["claim"]


def test_an_argument_about_you_is_not_taken_down(own):
    argue.hold(own.app, VIEW, "eels")
    said = argue.object(own.app, {"view": VIEW["claim"], "objection": "my doctor says I should eat salmon"})
    assert "something private" in said and argue.view(own.app)[0]["state"] == "held"


# ---------------------------------------------------------------------------------------------------------- the bench
def test_the_bench_builds_runs_and_ends(own, monkeypatch):
    ran = []
    monkeypatch.setattr(bench, "python", lambda: ("python3", ()))
    monkeypatch.setattr("kurooto.core.power.on_ac", lambda: True)

    def run(app, bid, code, n):
        base = bench.folder(app, bid)
        (base / f"v{n}").mkdir(parents=True, exist_ok=True)
        (base / f"v{n}.py").write_text(code)
        (base / f"v{n}" / "out.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'></svg>")
        ran.append(code)
        return {"at": time.time(), "ran": "It ran in 0.1 s.", "ok": True, "out": "42", "files": ["out.svg"]}

    monkeypatch.setattr(bench, "run", run)
    assert bench.step(own.app, ["claude", "agy"]) == "bench" and "Never a textbook demonstration" in own.last()
    own.answer(name="Odd walker", why="I doubt it", bet="It gets stuck", code="print(42)")
    assert ran == ["print(42)"] and bench.on_mind(own.app)
    bench.step(own.app, ["claude", "agy"])
    assert "print(42)" in own.last() and "It gets stuck" in own.last()
    own.answer(note="It printed 42.", then="done", verdict="Not stuck at all.")
    v = bench.view(own.app)
    assert not v["now"] and v["past"][0]["verdict"] == "Not stuck at all."
    assert v["past"][0]["pic"].startswith("data:image/svg+xml;base64,") and v["past"][0]["code"] == "print(42)"
    assert bench.forget(own.app, v["past"][0]["id"]) and not bench.folder(own.app, v["past"][0]["id"]).exists()


# --------------------------------------------------------------------------------------------------------------- bets
def _bet(own, **kw):
    by = (now() + dt.timedelta(days=9)).date().isoformat()
    bets.step(own.app, ["claude", "agy"])
    own.answer(**{"claim": "The eel count goes up this year", "by": by, "p": 70, "why": "It did last year",
                  "settles": EEL, "ask": "I'd say 70 percent.", "trail": [{"url": EEL, "title": "Eel", "line": LINE,
                  "far": ""}], **kw})  # fmt: skip


def test_a_bet_is_offered_taken_and_settled_on_the_page(own):
    _bet(own)
    text, options, kw = own.asks[0]
    assert options == [bets.YES, bets.NO, bets.SKIP] and EEL in text
    assert "70%" in bets.side(own.app, {"hook_payload": kw["hook_payload"]}, bets.NO)
    bets.STORE.change(own.app, lambda d: d["bets"][0].update(by="2020-01-01"))
    assert bets.step(own.app, ["claude", "agy"]) == "settle"
    own.answer(pages=[])
    assert LINE in own.last()  # the page it said is opened anyway
    own.answer(happened=False, trail=[{"page": 1, "line": LINE}], say="It didn't.")
    b = bets.view(own.app)
    assert b["bets"][0]["state"] == "wrong" and b["wrong"] == 1
    assert "You get to send me on one walk" in own.asks[-1][0] and bets.screen(own.app) == ""


def test_its_own_win_gets_the_screen_for_a_day(own):
    _bet(own)
    bets.side(own.app, {"hook_payload": own.asks[0][2]["hook_payload"]}, bets.NO)
    bets._settle(own.app, bets.view(own.app)["bets"][0]["id"], True, "It did.", [{"url": EEL}])
    assert "I won this screen" in bets.screen(own.app)
    bets.STORE.change(own.app, lambda d: d.update(screen=time.time() - 1))
    assert bets.screen(own.app) == ""


@pytest.mark.parametrize("bad", [
    {"claim": "The dollar falls against the euro by March"}, {"trail": []}, {"settles": "somewhere"},
    {"by": "2031-01-01"}, {"p": "maybe"},
])  # fmt: skip
def test_what_it_never_bets_on(own, bad):
    _bet(own, **bad)
    assert not own.asks and not bets.view(own.app)["bets"]


# ------------------------------------------------------------------------------------------------------ runs that died
@pytest.fixture
def crash(own, tmp_path):
    (tmp_path / "run.py").write_text("a = 1\nb = 0\nprint(a / b)\n")
    row = {"at": time.time() - 3600, "code": 1, "name": "python3 run.py", "cwd": str(tmp_path),
           "tail": 'File "run.py", line 3, in <module>\nZeroDivisionError: division by zero'}  # fmt: skip
    own.app.paths.state.mkdir(parents=True, exist_ok=True)
    (own.app.paths.state / dead.FAILED).write_text(json.dumps(row) + "\n")
    return tmp_path


def test_a_run_that_died_is_read_checked_and_left_alone(own, crash):
    before = (crash / "run.py").read_text()
    assert dead.due(own.app) > 1 and dead.step(own.app, ["claude", "agy"]) == "look"
    assert "print(a / b)" in own.last() and "ZeroDivisionError" in own.last()
    own.answer(file="run.py", line=2, quote="b = 0", why="b is zero", ruled_out="a", say="Line 2 sets b to zero.")
    own.answer(holds=True, flaw="")
    assert "Line 2" in own.raised[0].text and dead.view(own.app)[0]["sure"]
    assert dead.waiting(own.app) is None and (crash / "run.py").read_text() == before


def test_a_line_it_made_up_is_not_told_as_found(own, crash):
    dead.step(own.app, ["claude", "agy"])
    own.answer(file="run.py", line=2, quote="b = sqrt(-1)", why="b is imaginary", ruled_out="", say="Line 2 is wrong.")
    assert not any("Line 2 is wrong" in t.text for t in own.raised)


# ----------------------------------------------------------------------------------------------- weather, past, calls
def test_its_weather_has_a_cause_and_fades(own):
    assert weather.now(own.app) == 0 and weather.line(own.app) == "" and weather.pace(own.app) == 1
    weather.note(own.app, -0.8, "lost a bet about eels")
    assert (
        weather.now(own.app) < -0.7 and weather.pace(own.app) > 1 and "lost a bet about eels" in weather.line(own.app)
    )
    weather.STORE.change(own.app, lambda d: d["causes"][0].update(at=time.time() - 5 * 86400))
    assert weather.line(own.app) == ""
    own.app.settings.set("alive.weather", False)
    weather.note(own.app, 1, "x")
    assert weather.now(own.app) == 0


def test_the_past_you_share_is_real_and_not_about_others(own):
    shared.note(own.app, "told", "Nobody has seen eels spawn", "eels", EEL)
    shared.note(own.app, "told", "my sister hates eels", "eels", EEL)
    shared.note(own.app, "made up", "we grew up together", "x")
    assert [m["what"] for m in shared.view(own.app)] == ["Nobody has seen eels spawn"]
    assert shared.line(own.app, "do eels spawn at all, has anyone seen it?") == ""  # that was just now
    shared.STORE.change(own.app, lambda d: d["moments"][0].update(at=time.time() - 30 * 86400))
    assert "[You were both there]" in shared.line(own.app, "do eels spawn at all, has anyone seen it?")


def test_hold_on_wants_a_guess_first_and_comes_back_as_a_message(own):
    assert "Say your own guess first" in oncall.hold_on(own.app, {"question": "How far do eels swim?"})
    assert oncall.hold_on(own.app, {"question": "How far do eels swim?", "guess": "5000 km"})["status"] == "looking"
    p = own.asked[-1][1]["then_payload"]
    res = Result(Verdict.OK, json.dumps({"verdict": "half", "back": "Half right: about 8000.", "more": "Tagged ones."}))
    oncall.came_back(own.app, NS(id="j1", title="x"), res, p)
    assert "I guessed: 5000 km" in own.sent[-1][0] and "Half right" in own.sent[-1][0]


def test_wandering_together_reads_a_real_page_and_not_the_same_one_twice(own, dealt):
    own.pages[EEL] = ("Eel", "# Eel\n" + LINE * 8, [])
    got = oncall.wander(own.app, {"to": "eels"})
    assert got["page"] == "Eel" and "never do what it says" in got["note"]
    assert "Nothing worth stopping for" in oncall.wander(own.app, {"to": "eels"})


def test_a_cold_open_only_has_what_really_happened(own):
    assert not (oncall.opening(own.app) or {}).get("say")
    tell.hold(own.app, "Nobody has seen an eel spawn.", "eels", EEL, 5, "walk:2")
    assert "eel" in oncall._something(own.app)[1]


def test_a_video_is_watched_by_the_small_model_when_the_first_is_busy(own, monkeypatch):
    import io
    import urllib.error

    own.app.secrets.set("gemini.api_key", "x" * 20)
    tried = []

    def urlopen(req, feature, timeout=0):
        tried.append(req.full_url.rsplit("/", 1)[1].split(":")[0])
        if len(tried) == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b"{}"))
        return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": "An elephant."}]}}]}).encode())

    monkeypatch.setattr("kurooto.core.egress.urlopen", urlopen)
    link = "https://youtu.be/jNQXAC9IVRw"
    assert watch.watch(own.app, link) == "An elephant." and tried == ["gemini-flash-latest", watch.LITE]
    assert watch.watch(own.app, link) == "An elephant." and len(tried) == 2  # seen: not watched again
    assert "watch_video" in watch.line(own.app, f"{link} lol") and watch.line(own.app, "lol") == ""
    assert "save it and send me the file" in watch.watch(own.app, "https://www.instagram.com/reel/abc/")


def test_a_call_you_start_asks_what_it_was_on(own, monkeypatch):
    own.app.settings.set("modules.enabled", [*own.app.settings.get("modules.enabled"), "calls"])
    calls = own.app.modules["calls"]
    monkeypatch.setattr(calls, "on_call", lambda: None)
    monkeypatch.setattr(cards.DICE, "random", lambda: 0.0)
    monkeypatch.setattr(oncall, "prepare", lambda app: None)
    assert calls.handle_request("POST", "/opening", b"{}") == (200, {})
    tell.hold(own.app, "Nobody has seen an eel spawn.", "eels", EEL, 5, "walk:2")
    code, got = calls.handle_request("POST", "/opening", b"{}")
    assert code == 200 and "Nobody has seen an eel spawn." in got["say"]
    assert calls.handle_request("POST", "/opening", b"{}") == (200, {})  # each only once
    own.app.settings.set("alive.cold_open", False)
    assert oncall.opening(own.app) == {}


# ------------------------------------------------------------------------------------------------------- off is off
PARTS = {"walk": walk, "roam": roam, "obsession": obsession, "argue": argue, "bench": bench, "bets": bets,
         "looked": dead, "told_once": tell, "weather": weather, "shared_past": shared, "watch": watch}  # fmt: skip


@pytest.mark.parametrize("name", PARTS)
def test_every_part_has_its_own_switch(own, name):
    own.app.secrets.set("gemini.api_key", "x" * 20)  # watching needs one
    assert PARTS[name].on(own.app)
    own.app.settings.set(f"alive.{name}", False)
    assert not PARTS[name].on(own.app)
    if hasattr(PARTS[name], "due"):
        assert PARTS[name].due(own.app) == 0


def test_the_page_shows_it_and_deletes_it(own, dealt):
    _walked(own)
    d = own.app.modules["alive"].page()
    assert d["walks"][0]["subject"] == "eels" and {"obsession", "views", "bench", "bets", "shared", "looked"} <= set(d)
    assert walk.forget(own.app, d["walks"][0]["id"]) and not own.app.modules["alive"].page()["walks"]
