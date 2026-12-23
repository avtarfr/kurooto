"""Sorting out duplicates by itself (tidy.by_itself, core/tidy.py): nothing is asked or announced, a note you wrote
is never edited, only a line Kurooto keeps is ever let go, no deadline's date moves, and each change is listed with an
Undo for 30 days. A fake AI answers; the rest is real."""

# ruff: noqa: F811  (the world and look fixtures are imported)
import datetime as dt
import json
import os
import threading
from types import SimpleNamespace

import pytest

from kurooto.core import conceptgraph as cg
from kurooto.core import graphmerge, notedupes, reserve, runall, tidy
from kurooto.core.clock import now
from kurooto.core.state import jsave
from kurooto.modules import consolidate as cons
from kurooto.modules import remember
from kurooto.providers.base import Result, Verdict
from tests.unit.test_integrate import run_all, world  # noqa: F401 (a fixture)
from tests.unit.test_retro_records import look  # noqa: F401 (a fixture)

FRONT = "---\nid: {slug}\naliases: [{aliases}]\ntags: [zettel]\n{mark}---\n"
MINE = "trust_tier: agent_written\n"
LONG = " ".join(f"word{i}" for i in range(60))


def note(env, slug: str, body: str, aliases: str = "", mine: bool = True, extra: str = "") -> str:
    path = env.app.workspace / f"{slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = FRONT.format(slug=slug, aliases=aliases, mark=(MINE if mine else "") + extra) + body
    path.write_text(text, encoding="utf-8")
    return text


def raw(env, slug: str) -> bytes:
    return (env.app.workspace / f"{slug}.md").read_bytes()


def pair(env, a_mine=True, b_mine=True, extra="") -> None:
    """Two notes sharing a name."""
    note(env, "zettel/brownian-motion", "# Brownian motion\n\nA walk in the limit.\n", '"Wiener"', a_mine)
    note(env, "zettel/wiener-process", "# Wiener process\n\nA Gaussian process.\n", '"Wiener"', b_mine, extra)


def unsure(env, monkeypatch) -> None:
    """The pair's embeddings are too unlike to merge by name alone."""
    ig = env.integrate
    real = ig.index

    def index(*a, **k):
        i = real(*a, **k)
        i.vec = {"zettel/brownian-motion": [1.0, 0.0], "zettel/wiener-process": [0.6, 0.8]}
        return i

    monkeypatch.setattr(ig, "index", index)


def sent(env) -> int:
    return sum(1 for m, _ in env.fake.sent if m in ("sendMessage", "sendDocument"))


def later(monkeypatch, days: int) -> None:
    then = now() + dt.timedelta(days=days)
    monkeypatch.setattr(tidy, "now", lambda: then)


def rec(env) -> dict:
    (only,) = graphmerge.load(env.integrate)["pairs"].values()
    return only


# ------------------------------------------------------------------------------------------- the embeddings store
def test_threads_share_the_embeddings_store_safely(tmp_path):
    store = cg.VectorStore(tmp_path / "v.db")
    vecs = {f"h{i}": [float(i)] * 64 for i in range(20)}
    for h, v in vecs.items():
        store.put(h, v)
    wrong: list = []

    def hammer(n: int) -> None:
        try:
            for i in range(600):
                h = f"h{(i + n) % 20}"
                got = store.get(h)
                if got != vecs[h]:
                    wrong.append((h, got and got[:2]))
                if i % 7 == n % 7:
                    store.put(h, vecs[h])
        except Exception as e:  # "bad parameter or other API misuse", "bad char in struct format"
            wrong.append(repr(e))

    threads = [threading.Thread(target=hammer, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    store.close()
    assert not wrong, wrong[:3]


def test_an_empty_or_short_row_is_embedded_again(tmp_path):
    store = cg.VectorStore(tmp_path / "v.db")
    store.db.execute("insert into v values('none', 2, null)")
    store.db.execute("insert into v values('short', 4, x'0000803f')")
    store.db.execute("insert into v values('nodim', null, x'0000803f')")
    assert [store.get(h) for h in ("none", "short", "nodim")] == [None, None, None]
    store.put("bad", [None])  # an embedder's broken answer is not kept
    assert store.get("bad") is None


def test_a_broken_embedding_does_not_fail_the_index(world):
    env = world
    store = cg.VectorStore(env.app.paths.state / "v.db")

    def embedder(texts):
        return [None if i == 0 else [1.0, 0.0] for i in range(len(texts))]

    index = cg.Index(cg.scan(env.app), embedder, store)
    assert len(index.vec) == len(index.notes) - 1


# ---------------------------------------------------------------------------------------------- the concept graph
def test_a_clear_pair_merges_without_a_word_and_undoes_after_29_days(world, monkeypatch):
    env = world
    pair(env)
    before = raw(env, "zettel/brownian-motion"), raw(env, "zettel/wiener-process")
    n = sent(env)
    assert graphmerge.night(env.integrate) == ""
    assert sent(env) == n and graphmerge.merged_section(env.integrate) == ("", [])
    assert rec(env)["state"] == "merge"
    (row,) = tidy.rows(env.app)
    assert row["what"].startswith("Merged ") and len(row["files"]) == 2 and row["undo"]
    later(monkeypatch, 29)
    assert tidy.reverse(env.app, row["id"]).startswith("Merge undone")
    assert (raw(env, "zettel/brownian-motion"), raw(env, "zettel/wiener-process")) == before
    assert tidy.reverse(env.app, row["id"]) == "Undone already."
    graphmerge.night(env.integrate)  # an undone merge is never made again, nor asked
    assert rec(env)["state"] == "undone" and sent(env) == n


def test_undo_leaves_a_file_changed_since_and_rows_go_after_30_days(world, monkeypatch):
    env = world
    pair(env)
    graphmerge.night(env.integrate)
    (row,) = tidy.rows(env.app)
    kept = env.app.workspace / f"{rec(env)['a']}.md"
    kept.write_text(kept.read_text() + "\nSomething added since.\n")
    changed = kept.read_bytes()
    said = tidy.reverse(env.app, row["id"])
    assert "changed since" in said and kept.read_bytes() == changed
    later(monkeypatch, 31)
    assert tidy.rows(env.app) == []
    assert "isn't on the list" in tidy.reverse(env.app, row["id"])


def test_a_note_you_wrote_is_byte_for_byte_as_it_was(world):
    env = world
    pair(env, a_mine=False)
    yours, mine = raw(env, "zettel/brownian-motion"), raw(env, "zettel/wiener-process")
    n = sent(env)
    graphmerge.night(env.integrate)
    assert raw(env, "zettel/brownian-motion") == yours and sent(env) == n
    assert b"equivalent-to:: [[zettel/brownian-motion]]" in raw(env, "zettel/wiener-process")
    (row,) = tidy.rows(env.app)
    assert tidy.reverse(env.app, row["id"]) == "Link taken out."
    assert raw(env, "zettel/wiener-process") == mine and raw(env, "zettel/brownian-motion") == yours
    graphmerge.night(env.integrate)
    assert len(tidy.rows(env.app)) == 1 and raw(env, "zettel/wiener-process") == mine


def test_two_notes_of_yours_are_only_listed_once(world):
    env = world
    pair(env, a_mine=False, b_mine=False)
    before = raw(env, "zettel/brownian-motion"), raw(env, "zettel/wiener-process")
    graphmerge.night(env.integrate)
    graphmerge.night(env.integrate)
    assert (raw(env, "zettel/brownian-motion"), raw(env, "zettel/wiener-process")) == before
    (row,) = tidy.rows(env.app)
    assert row["undo"] is None and "nothing to undo" in tidy.reverse(env.app, row["id"])
    assert not env.app.jobs.run_next()  # nothing of yours went to the AI


@pytest.mark.parametrize(
    "answer, state",
    [
        ('{"1": "same"}', "merge"),
        ('```json\n{"1": "Different"}\n```', "keep"),
        ('{"1": "unsure"}', "linked"),
        ("Yes, they are the same, merge them.", "linked"),
        ('{"1": "SAME!"}', "linked"),
    ],
)
def test_an_unsure_pair_asks_your_ai_once_and_reads_it_strictly(world, monkeypatch, answer, state):
    env = world
    pair(env)
    unsure(env, monkeypatch)
    env.fake_ai.answer = answer
    n = sent(env)
    graphmerge.night(env.integrate)
    assert rec(env)["state"] == "queued" and tidy.rows(env.app) == []
    assert tidy.flush(env.integrate) == 1 and rec(env)["state"] == "asking"
    assert tidy.flush(env.integrate) == 0  # one request a night
    assert run_all(env) == 1
    assert rec(env)["state"] == state and sent(env) == n
    assert len(tidy.rows(env.app)) == 1
    prompt = json.dumps(env.fake_ai.requests[-1])
    assert "A walk in the limit." in prompt and "A Gaussian process." in prompt


def test_a_failed_request_keeps_both_and_is_tried_again_only_after_60_days(world, monkeypatch):
    env = world
    pair(env)
    unsure(env, monkeypatch)
    graphmerge.night(env.integrate)
    got = []
    monkeypatch.setattr(env.app.jobs, "submit", lambda prompt, **kw: got.append(kw) or "j1")
    assert tidy.flush(env.integrate) == 1
    assert got[0]["text_only"] and got[0]["background"] and got[0]["then"] == "integrate.dupes"
    tidy.answered(env.integrate, None, Result(Verdict.RATE_LIMITED), got[0]["then_payload"])
    assert rec(env)["state"] == "linked"
    assert b"equivalent-to" in raw(env, "zettel/brownian-motion")
    graphmerge.night(env.integrate)
    assert rec(env)["state"] == "linked" and len(tidy.rows(env.app)) == 1
    soon = dt.date.fromisoformat(rec(env)["until"]) + dt.timedelta(days=1)
    monkeypatch.setattr(graphmerge, "day", lambda: soon.isoformat())
    graphmerge.night(env.integrate)
    assert rec(env)["state"] == "queued"


def test_a_private_note_is_never_sent(world, monkeypatch):
    env = world
    pair(env, extra="private: true\n")
    unsure(env, monkeypatch)
    graphmerge.night(env.integrate)
    assert tidy.flush(env.integrate) == 0 and not env.app.jobs.run_next()
    assert rec(env)["state"] == "linked"
    text = tidy.markdown(env.app)
    assert "marked private" in text and "wiener" not in text.lower()


def test_what_counts_as_private(env):
    app = env.app
    ws = app.workspace
    may = lambda rel, text: tidy.may_ask_ai(app, ws / rel, text)  # noqa: E731
    assert may("zettel/a.md", "# A\n\nThe restriction of f is restricted to a subset.\n")
    assert not may("private/a.md", "# A\n")
    assert not may("zettel/a.md", "---\ntags: [zettel, confidential]\n---\n# A\n")
    assert not may("zettel/a.md", "---\nai: false\n---\n# A\n")
    assert not may("zettel/a.md", "# A\n\n#private\n")
    assert not tidy.may_ask_ai(app, ws.parent.parent / "elsewhere.md", "# A\n")


def test_at_most_eight_pairs_go_in_the_nights_request(world, monkeypatch):
    env = world
    ig = env.integrate
    for i in range(10):
        a, b = f"zettel/idea-{i}", f"zettel/notion-{i}"
        note(env, a, f"# Idea {i}\n\nOne.\n")
        note(env, b, f"# Notion {i}\n\nTwo.\n")
        st = graphmerge.load(ig)
        st["pairs"][f"p{i}"] = {"a": a, "b": b, "why": "name", "state": "queued"}
        ig.save(graphmerge.FILE, st)
    got = []
    monkeypatch.setattr(env.app.jobs, "submit", lambda prompt, **kw: got.append(prompt) or "j1")
    assert tidy.flush(ig) == 8 and len(got) == 1
    states = [r["state"] for r in graphmerge.load(ig)["pairs"].values()]
    assert states.count("asking") == 8 and states.count("queued") == 2


def test_a_question_asked_before_is_settled_by_the_first_run(world):
    env = world
    pair(env)
    env.app.settings.set("tidy.by_itself", False)
    env.app.settings.set("integrate.auto_merge", False)
    n = sent(env)
    assert "may be one concept" in graphmerge.night(env.integrate) and sent(env) == n + 1  # off: as before
    button = next(
        b["callback_data"]
        for m, p in env.fake.sent[::-1]
        if m == "sendMessage"
        for row in p["reply_markup"]["inline_keyboard"]
        for b in row
    )
    env.app.settings.set("tidy.by_itself", True)
    env.app.settings.set("integrate.auto_merge", True)
    assert graphmerge.night(env.integrate) == "" and sent(env) == n + 1
    assert rec(env)["state"] == "merge"
    assert env.press(button).startswith("Already answered")
    text, buttons = graphmerge.ask_now(env.integrate)
    assert buttons is None and "/tidied" in text
    n = sent(env)
    said = runall.same_step(SimpleNamespace(app=env.app, buttons=[], progress=lambda *a: None))
    assert "/tidied" in said and sent(env) == n


def unalike(env, monkeypatch, cos: float = 0.6):
    """Two notes with nothing in common by today's vectors (made from the text, as the embedder does it)."""
    note(env, "zettel/bagging", "# Bagging\n\nAverage many models.\n")
    note(env, "zettel/column-abundance", "# Column abundance\n\nMass over a unit area.\n")
    ig, real = env.integrate, env.integrate.index
    vec = {"Bagging": [1.0, 0.0], "Column": [cos, (1 - cos * cos) ** 0.5]}

    def index(*a, **k):
        i = real(*a, **k)
        i.embedder = lambda docs: [vec[d.split(".")[0].split()[0]] for d in docs]
        i.vec = {s: vec[n.title.split()[0]] for s, n in i.notes.items() if n.title.split()[0] in vec}
        return i

    monkeypatch.setattr(ig, "index", index)
    a, b = "zettel/column-abundance", "zettel/bagging"
    return {"a": a, "b": b, "why": "meaning", "shared": "1.00", "score": 1.0}, graphmerge.pid_of(cg.pair_key(a, b))


def test_a_question_kept_with_a_wrong_score_is_measured_again_not_merged(world, monkeypatch):
    env = world
    old, pid = unalike(env, monkeypatch)
    jsave(env.integrate.dir / "dupes.json", {"pairs": {pid: {**old, "asked": "2026-10-30", "state": "open"}}})
    before = raw(env, "zettel/bagging"), raw(env, "zettel/column-abundance")
    graphmerge.night(env.integrate)
    assert (raw(env, "zettel/bagging"), raw(env, "zettel/column-abundance")) == before
    assert graphmerge.load(env.integrate)["pairs"] == {} and tidy.rows(env.app) == []


def test_a_question_kept_without_vectors_to_measure_it_goes_to_your_ai(world, monkeypatch):
    env = world
    old, pid = unalike(env, monkeypatch)
    jsave(env.integrate.dir / "dupes.json", {"pairs": {pid: {**old, "state": "open"}}})
    keep = env.integrate.index

    def index(*a, **k):
        i = keep(*a, **k)
        i.vec, i.embedder = {}, None
        return i

    monkeypatch.setattr(env.integrate, "index", index)
    out = graphmerge.settle(env.integrate)
    assert out["merged"] == [] and rec(env)["state"] == "queued"


@pytest.mark.parametrize(
    ("cos", "by_you", "state"), [(0.6, False, "undone"), (0.99, False, "merge"), (0.6, True, "merge")]
)
def test_a_merge_made_on_a_wrong_score_is_taken_apart_once(world, monkeypatch, cos, by_you, state):
    env, ig = world, world.integrate
    old, pid = unalike(env, monkeypatch, cos)
    before = raw(env, "zettel/bagging"), raw(env, "zettel/column-abundance")
    with ig.lock:
        if by_you:
            graphmerge.merge(ig, pid, dict(old), ig.index())
        else:
            graphmerge._same(ig, pid, dict(old), ig.index(), {"merged": []})  # as the pass before the fix did
    assert raw(env, "zettel/bagging") != before[0]
    graphmerge.settle(ig)
    assert graphmerge.load(ig)["pairs"][pid]["state"] == state
    whats = [r["what"] for r in tidy.rows(env.app)]
    if state == "undone":
        assert (raw(env, "zettel/bagging"), raw(env, "zettel/column-abundance")) == before
        assert whats[0] == "Took Bagging out of Column abundance again" and tidy.rows(env.app)[1]["undone"]
        graphmerge.settle(ig)
        assert len(tidy.rows(env.app)) == 2 and raw(env, "zettel/bagging") == before[0]
    else:
        assert raw(env, "zettel/bagging") != before[0] and not any(w.startswith("Took") for w in whats)


# ---------------------------------------------------------------------------------------------------- copied notes
def test_copies_merge_only_when_both_are_kurootos(world, monkeypatch):
    env = world
    n = sent(env)
    note(env, "a/one", f"# Same\n\n{LONG}\n")
    two = note(env, "b/two-copy", f"# Same\n\n{LONG}\n")
    other = " ".join(f"other{i}" for i in range(60))
    note(env, "a/yours", f"# Yours\n\n{other}\n", mine=False)
    note(env, "b/yours-copy", f"# Yours\n\n{other}\n", mine=False)
    third = " ".join(f"third{i}" for i in range(60))
    note(env, "a/kept", f"# Third\n\n{third}\n", mine=False)
    note(env, "b/made", f"# Third\n\n{third}\n")
    yours = [raw(env, s) for s in ("a/yours", "b/yours-copy", "a/kept")]
    assert notedupes.night(env.app) == "" and sent(env) == n
    assert [raw(env, s) for s in ("a/yours", "b/yours-copy", "a/kept")] == yours
    assert b"kurooto:merged-into" in raw(env, "b/two-copy")
    assert b"equivalent-to:: [[a/kept]]" in raw(env, "b/made")
    rows = tidy.rows(env.app)
    assert len(rows) == 3 and sum(1 for r in rows if r["undo"]) == 2
    later(monkeypatch, 29)
    merged = next(r for r in rows if r["what"].startswith("Merged"))
    assert tidy.reverse(env.app, merged["id"]) == "Put back."
    assert (env.app.workspace / "b" / "two-copy.md").read_text() == two
    notedupes.night(env.app)
    assert (env.app.workspace / "b" / "two-copy.md").read_text() == two


# ------------------------------------------------------------------------------------------------------ the sorter
def test_the_sorter_leaves_a_copy_where_it_is_and_says_nothing(env):
    app = env.app
    env.on("subjects", "sorter")
    app.settings.set("sorter.ai", False)
    sorter = app.modules["sorter"]
    note(env, "zettel/original", f"# Same\n\n{LONG}\n", mine=False)
    note(env, "inbox/copy", f"# Same\n\n{LONG}\n", mine=False)
    past = now().timestamp() - 3600
    os.utime(app.workspace / "inbox" / "copy.md", (past, past))
    before = raw(env, "inbox/copy")
    n = sent(env)
    app.settings.set("tidy.by_itself", False)
    sorter.run()
    assert sent(env) == n + 1  # off: asked
    app.settings.set("tidy.by_itself", True)
    sorter.run()  # the pending question is settled, not asked again
    assert sent(env) == n + 1 and raw(env, "inbox/copy") == before
    (row,) = tidy.rows(app)
    assert row["files"] == ["inbox/copy.md", "zettel/original.md"]
    assert tidy.reverse(app, row["id"]).startswith("It's filed like any other note")

    note(env, "inbox/second", f"# Same\n\n{LONG}\n", mine=False)
    os.utime(app.workspace / "inbox" / "second.md", (past, past))
    sorter.run()
    assert (app.workspace / "inbox" / "second.md").is_file() and sent(env) == n + 1
    assert len(tidy.rows(app)) == 2


# ---------------------------------------------------------------------------------------- what's remembered
def help_text(app):
    return remember.help_file(app).read_text()


def day_note(app, line: str):
    day = now().date() - dt.timedelta(days=1)
    f = app.workspace / "journal" / f"{day.isoformat()}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"# {day}\n\n- {line}\n", encoding="utf-8")
    return f


def test_lines_that_disagree_with_nothing_to_back_either_both_stay(env):
    app = env.app
    env.on("dreaming")
    remember.keep(app, "No calls before 8")
    remember.keep(app, "No calls before 9")
    before = help_text(app)
    n = sent(env)
    assert "Worth a look" not in app.modules["dreaming"].morning()
    cons.scan(app)
    assert help_text(app) == before
    (row,) = tidy.rows(app)
    assert row["undo"] is None and "disagree" in row["what"]
    assert all("dcn:" not in json.dumps(p) for m, p in env.fake.sent[n:])


def test_your_latest_note_decides_and_its_undo_is_not_redone(env, monkeypatch):
    app = env.app
    env.on("dreaming")
    remember.add_line(app, remember.TOLD, "Stats tutorial is at 10:00 in the mornings (2026-01-05)")
    remember.add_line(app, remember.TOLD, "Stats tutorial is at 11:00 in the mornings (2026-01-06)")
    f = day_note(app, "Stats tutorial mornings are at 11:00 now")
    yours = f.read_bytes()
    n = sent(env)
    cons.scan(app)
    assert "at 10:00" not in help_text(app) and "at 11:00" in help_text(app)
    assert f.read_bytes() == yours and sent(env) == n
    row = next(r for r in tidy.rows(app) if r["undo"])
    assert row["what"].startswith('Took "Stats tutorial is at 10:00')
    later(monkeypatch, 29)
    for i in range(25):  # other taps don't push the Undo out
        st = cons._load(app)  # noqa: SLF001
        cons._undo_point(st, {"do": "fact", "line": f"x{i}"})  # noqa: SLF001
        jsave(cons.state_file(app), st)
    assert tidy.reverse(app, row["id"]) == "Put back."
    assert "at 10:00" in help_text(app)
    cons.scan(app)
    assert "at 10:00" in help_text(app)


def test_of_two_lines_saying_the_same_the_fuller_one_stays(env):
    app = env.app
    env.on("dreaming")
    remember.add_line(app, remember.TOLD, "Send the weekly summary on Sunday evening please (2026-01-05)")
    remember.add_line(app, remember.TOLD, "Send weekly summary Sunday evening (2026-01-06)")
    cons.scan(app)
    text = help_text(app)
    assert ("Send weekly summary Sunday evening" in text) != ("on Sunday evening please" in text)


def test_a_deadline_is_never_moved(env):
    app = env.app
    env.on("deadlines", "dreaming")
    dl = app.modules["deadlines"]
    today = now().date()
    fri = today + dt.timedelta(days=(4 - today.weekday()) % 7 or 7)
    dl.add("Stats quiz 3", dt.datetime.combine(fri, dt.time(17, 0)))
    i = next(iter(dl.items()))
    f = day_note(app, f"Stats quiz 3 postponed, due {fri + dt.timedelta(days=3):%d %b} now")
    yours, due = f.read_bytes(), dl.items()[i]["due"]
    n = sent(env)
    cons.scan(app)
    assert dl.items()[i]["due"] == due and f.read_bytes() == yours and sent(env) == n
    (row,) = tidy.rows(app)
    assert row["undo"] is None and "date stays" in row["why"]


# ------------------------------------------------------------------------------------------------------- deadlines
def test_copies_of_a_deadline_merge_silently_only_when_everything_matches(look, monkeypatch):
    env, app = look, look.app
    dl = app.modules["deadlines"]
    due = (now() + dt.timedelta(days=3)).replace(hour=23, minute=59, second=0, microsecond=0)
    dl.add("Linear Algebra: Problem set 3", due, source="classroom")
    dl.add("LA problem set 3", due - dt.timedelta(days=1), source="manual")
    dl.add("Linear Algebra: Problem set 5", due.replace(hour=17, minute=0), source="classroom")
    dl.add("LA problem set 5", due - dt.timedelta(days=2), source="manual")
    for i, it in list(dl.items().items()):
        if it["title"] == "LA problem set 3":
            dl.move(i, due)
        if it["title"] == "LA problem set 5":
            dl.move(i, due)  # same day, another time: only listed
    n = sent(env)
    app.modules["retro"].records()
    assert sent(env) == n
    assert len(dl.items()) == 3
    assert sorted(it["due"][11:16] for it in dl.items().values()) == ["17:00", "23:59", "23:59"]
    rows = tidy.rows(app)
    assert len(rows) == 2
    merged = next(r for r in rows if r["undo"])
    app.modules["retro"].records()
    assert len(tidy.rows(app)) == 2  # the mismatch isn't listed again
    later(monkeypatch, 29)
    assert tidy.reverse(app, merged["id"]) == "Undone: both copies are back."
    assert len(dl.items()) == 4
    app.modules["retro"].records()
    assert len(dl.items()) == 4  # undone: stays apart


# ------------------------------------------------------------------------------------------------------- the list
def test_tidied_in_the_chat_for_the_ai_and_on_the_dashboard(world):
    env = world
    from kurooto.web.api import Api

    assert env.say("/tidied").startswith("Nothing tidied")
    pair(env)
    graphmerge.night(env.integrate)
    said = env.say("/tidied")
    assert "What I tidied" in said and "Merged " in said
    md = (reserve.folder(env.app) / "tidied.md").read_text()
    assert "Merged " in md and "zettel/wiener-process.md" in md
    assert "tidied.md" in reserve.guide_md(env.app)
    api = Api(env.app)
    code, got = api.get("tidied", {})
    assert code == 200 and got["on"] and got["rows"][0]["undo"] is True
    rid = got["rows"][0]["id"]
    assert env.press(f"tdy:{rid}:undo").startswith("Merge undone")
    assert api.post("tidied/undo", {"id": rid}) == (200, {"ok": True, "message": "Undone already."})
    events = [e for e in env.app.events.tail(500) if e["kind"].startswith("tidy")]
    assert events and "wiener" not in json.dumps(events).lower()
