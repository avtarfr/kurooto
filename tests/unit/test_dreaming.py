"""Dreaming (modules/dreaming.py): the night's work in one morning message, with the loose ends; nothing when
nothing happened; the concept graph's own morning line folds into it."""

import datetime as dt

from kurooto.core.state import jload, jsave


def test_the_night_in_one_message_with_the_loose_ends(env):
    app = env.app
    env.on("dreaming")
    ev = app.events
    ev.emit("integrate_batch", book="x/y", batch="1-12", new=5, links=9)
    ev.emit("integrate_batch", book="x/y", batch="13-24", new=2, links=4)
    ev.emit("book_read", pages=120)
    ev.emit("integrate_pruned", links=3)
    ev.emit("handwritten_linked", concepts=4, lecture=True, doubts=1)
    ev.emit("call_reviewed", lessons=2)
    ev.emit("learning_skill_learned", name="lab-report")
    ev.emit("learning_remembered", n=1)
    ev.emit("inferred", kind="project", via="journal")
    ev.emit("job_failed", key="x", outcome="error", error="boom")
    hw = app.workspace / "handwritten"
    hw.mkdir(parents=True, exist_ok=True)
    (hw / "n.md").write_text(
        "# Notes\n\n## Doubts\n- What is a component? (page 1)\n- Conditions for droplet formation (page 5)\n"
    )
    text = app.modules["dreaming"].morning()
    assert text.startswith("While you slept:")
    for bit in ("2 stretches of your books", "7 new concept notes, 13 links", "1 new book (120 pages)",
                "Tidied 3 links", "Linked 1 handwritten note", "2 lessons for calls", "1 skill", "Kept 1 thing",
                "Set up 1 thing", "Loose ends:", "What is a component?", "1 AI request failed"):  # fmt: skip
        assert bit in text, bit
    assert "Dreaming" in str(env.fake.sent[-1]) or "While you slept" in env.fake.texts()[-1]
    # the next morning covers only what's new since: nothing happened, no doubts edited lately -> no message
    (hw / "n.md").write_text("# Notes\n")
    n = len(env.fake.texts())
    assert app.modules["dreaming"].morning() == "" and len(env.fake.texts()) == n


def test_the_graphs_own_morning_line_folds_into_dreaming(env):
    app = env.app
    ig = app.modules["integrate"]
    ig.save("ledger.json", {"books": {}, "nights": {dt.date.today().isoformat(): {"batches": 3, "new": 2, "links": 5}}})
    env.on("dreaming")
    n = len(env.fake.texts())
    line = ig.summary()
    assert line.startswith("Concept graph: 3 batches") and len(env.fake.texts()) == n  # not sent on its own


def test_the_self_check_says_which_test_cases_went_wrong_since_yesterday(env, monkeypatch):
    app = env.app
    env.on("deadlines", "cases", "dreaming")
    cases = app.modules["cases"]

    def put(d):
        d["cases"]["c1"] = {"id": "c1", "text": "whats on my plate", "expect": "show_due", "status": "test"}

    cases.store.change(put)
    from kurooto.modules import cases as cmod

    monkeypatch.setattr(cmod, "route", lambda app, text, learned=None: "show_due")
    dream = app.modules["dreaming"]
    dream.morning()  # goes right: remembered, nothing to say about it
    st = jload(dream.state_file, {})
    jsave(dream.state_file, {**st, "at": (dt.datetime.now() - dt.timedelta(hours=8)).isoformat()})  # last night's
    monkeypatch.setattr(cmod, "route", lambda app, text, learned=None: "ai")  # an update broke it
    app.events.emit("case_kept", kind="missed", did="ai", wrong=False)
    text = dream.report(send=False)
    assert 'Went wrong since yesterday (1 test case): "whats on my plate" should be show_due, got ai' in text
    assert "1 request I didn't understand" in text


def test_a_features_own_loose_end_comes_in_the_morning_message(env):
    """dreaming_lines() (core/overlay.py's extension point, e.g. Night performance's "couldn't switch"): at most two
    lines a feature, among the loose ends, and a failing one never costs the message."""
    from kurooto.modules.base import Module

    class Loose(Module):
        id, title = "loose_test", "Loose"

        def dreaming_lines(self):
            return ["Line one.", "Line two.", "Line three."]

    class Broken(Module):
        id, title = "broken_test", "Broken"

        def dreaming_lines(self):
            raise RuntimeError("boom")

    app = env.app
    for cls in (Loose, Broken):
        app.modules[cls.id] = cls(app)
    env.on("dreaming", "loose_test", "broken_test")
    text = app.modules["dreaming"].report(send=False)
    assert "Loose ends:" in text and "Line one." in text and "Line two." in text and "Line three." not in text
    app.disable("loose_test")
    assert "Line one." not in app.modules["dreaming"].report(send=False)


def test_a_book_finished_again_is_not_a_new_book(env):
    d = env.app.modules["dreaming"]
    say = lambda *ev: d.night([{"kind": k, **kw} for k, kw in ev])  # noqa: E731
    assert say(("book_read", {"pages": 300, "new": False, "read": 0})) == []
    assert say(("book_read", {"pages": 300, "new": False, "read": 4})) == ["Read 4 more pages of books it already had."]
    assert say(("book_read", {"pages": 300, "new": True, "read": 300})) == ["Took in 1 new book (300 pages)."]
