"""Competition and Ring mode (0.12.1, kurooto/arena): who gets asked what, what's hidden until you've picked, how the
judge's two readings count, the panel's rounds and what happens when an AI drops out. The AIs are stand-ins."""

from __future__ import annotations

import json

import pytest

from kurooto import arena
from kurooto.app import App
from kurooto.arena import compete, ring
from kurooto.core.jobs import TEXT_WEB
from kurooto.modules import arena as module
from kurooto.modules.base import Incoming
from kurooto.providers.base import Result, Verdict

SEATS = {"claude": "Claude Code", "agy": "Antigravity"}


class Job:
    def __init__(self, id, brain, status="ok"):
        self.id, self.brain, self.status = id, brain, status


class World:
    def __init__(self, app, monkeypatch):
        self.app, self.asked, self.told, self.stopped = app, [], [], []
        monkeypatch.setattr(app.jobs, "submit", self._submit)
        monkeypatch.setattr(app.jobs, "cancel", lambda jid: self.stopped.append(jid) or True)
        monkeypatch.setattr(app.jobs, "get", lambda jid: Job(jid, "claude", "running"))
        monkeypatch.setattr(app, "notify", lambda text, **kw: self.told.append((text, kw)))
        monkeypatch.setattr(arena, "seat", self._seat)

    @staticmethod
    def _seat(app, text):
        spec, _, effort = text.partition("@")
        brain, _, model = spec.partition(":")
        return {"brain": brain if brain in SEATS else "", "model": model, "effort": effort or "auto"}

    def _submit(self, prompt, **kw):
        self.asked.append((prompt, kw))
        return f"j{len(self.asked)}"

    def answer(self, n, text, ok=True, brain=None):
        """The n-th request (from 0) comes back, through the action it was submitted with."""
        _, kw = self.asked[n]
        res = Result(Verdict.OK if ok else Verdict.RATE_LIMITED, text)
        job = Job(f"j{n + 1}", brain or kw.get("brain", "claude"))
        self.app.jobs.then_actions[kw["then"]](job, res, kw["then_payload"])

    def buttons(self, i=-1):
        return [b[1] for row in self.told[i][1].get("buttons") or [] for b in row]

    def tap(self, act, i=-1):
        return self.app.callback(next(b for b in self.buttons(i) if b.endswith(":" + act)))


@pytest.fixture
def w(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()
    world = World(app, monkeypatch)
    for mid in ("compete", "ring"):
        app.modules[mid].start()
        app.settings.set("modules.enabled", [*(app.settings.get("modules.enabled") or []), mid])
    yield world
    app.close()


def verdict(n, why="It's right."):
    return json.dumps({"better": n, "why": why})


def round_(w, shown=("a", "b")):
    """A round with both answers in, shown in this order."""
    compete.start(w.app, "Why is the sky blue?")
    rec = next(iter(compete.STORE.all(w.app).values()))
    compete.STORE.save(w.app, {**rec, "shown": list(shown)})
    w.answer(0, "from sonnet")
    w.answer(1, "from agy")
    return rec["id"]


# ------------------------------------------------------------------------------------------------------ competition
def test_both_get_the_same_question_and_may_only_write_text(w):
    compete.start(w.app, "Why is the sky blue?")
    (p1, k1), (p2, k2) = w.asked
    assert p1 == p2 and "Why is the sky blue?" in p1
    assert (k1["brain"], k1["model"], k2["brain"]) == ("claude", "sonnet", "agy")
    assert all(k["text_only"] == TEXT_WEB and k["quiet"] and k["lane"] == "arena" for k in (k1, k2))
    assert "audience" not in k1  # your profile goes to both unless you say no
    w.app.settings.set("compete.knows_you", False)
    compete.start(w.app, "Why is the sky blue?")
    assert w.asked[-1][1]["audience"] == "fresh"


def test_names_stay_hidden_until_you_pick(w):
    rid = round_(w, ("b", "a"))
    shown = "\n".join(t for t, _ in w.told) + json.dumps(compete.page(w.app)["rows"])
    assert "from agy" in w.told[0][0] and "from sonnet" in w.told[1][0]  # A is seat b here
    assert not any(n in shown for n in ("Claude", "Antigravity", "sonnet@", "agy@"))
    assert compete.totals(w.app) == []
    prompts = [p for p, _ in w.asked[2:]]
    assert not any("Claude" in p or "Antigravity" in p for p in prompts)
    w.answer(2, verdict(1))
    w.answer(3, verdict(2))
    assert compete.totals(w.app) == []  # the score would give the judge's pick away
    out = compete.pick(w.app, rid, "a")
    assert "A was Antigravity" in out and "You picked Antigravity" in out and "both times" in out


def test_the_judge_reads_both_orders_and_a_changed_mind_is_a_tie(w):
    rid = round_(w)
    (one, _), (two, _) = w.asked[2:4]
    assert one.index("from sonnet") < one.index("from agy") and two.index("from agy") < two.index("from sonnet")
    assert w.asked[2][1]["audience"] == "fresh"  # the judge gets nothing of yours
    w.answer(2, verdict(1))
    w.answer(3, verdict(1))  # the first place won twice: it's the place it liked
    rec = compete.STORE.get(w.app, rid)
    assert compete.judge_won(rec) == "tie" and rec["state"] == "done"
    assert "changed its mind" in compete.pick(w.app, rid, "tie")


def test_a_pick_before_the_verdict_waits_for_it(w):
    round_(w)
    assert "still being judged" in w.tap("a")
    w.answer(2, verdict(1))
    n = len(w.told)
    w.answer(3, verdict(2))
    assert len(w.told) == n + 1 and "A was Claude Sonnet" in w.told[-1][0]


def test_scores_keep_your_picks_and_the_judges_apart(w):
    rid = round_(w)
    w.answer(2, verdict(2))
    w.answer(3, verdict(1))
    compete.pick(w.app, rid, "a")
    t = compete.totals(w.app)[0]
    assert t["you"]["Claude Sonnet"] == 1 and t["judge"]["Antigravity"] == 1
    assert (t["agreed"], t["both"]) == (0, 1)
    assert "you 0 to 1, the judge 1 to 0" in compete.score(w.app)
    compete.pick(w.app, rid, "b")  # one pick counts
    assert compete.totals(w.app)[0]["you"]["Claude Sonnet"] == 1


@pytest.mark.parametrize("how", ["failed", "another AI answered"])
def test_nothing_is_compared_when_one_didnt_answer(w, how):
    compete.start(w.app, "Why is the sky blue?")
    w.answer(0, "x", ok=how != "failed", brain="agy" if how != "failed" else None)
    assert w.stopped == ["j2"] and "couldn't answer" in w.told[-1][0]
    w.answer(1, "late")
    assert len(w.asked) == 2 and compete.totals(w.app) == []


def test_without_a_judge_your_pick_is_the_verdict(w):
    w.app.settings.set("compete.judged", False)
    rid = round_(w)
    assert len(w.asked) == 2 and "judge (" not in compete.pick(w.app, rid, "a")


def test_a_round_whose_requests_were_lost_is_settled(w, monkeypatch):
    rid = round_(w)
    later = arena.now() + compete.STALE_S + 60
    monkeypatch.setattr(arena, "now", lambda: later)
    assert "no clear answer" not in compete.pick(w.app, rid, "a")
    assert compete.STORE.get(w.app, rid)["state"] == "done"


@pytest.mark.parametrize(
    "said, got", [("so: " + verdict(2), "b"), (verdict(0), "tie"), ("the first", ""), (verdict(7), "")]
)
def test_verdicts(said, got):
    assert compete.verdict(said, ["a", "b"])[0] == got


# -------------------------------------------------------------------------------------------------------- ring mode
def panel(w):
    ring.start(w.app, "Which topic should I take?")
    w.tap("go")
    return next(iter(ring.STORE.all(w.app)))


def test_nothing_runs_before_go_and_the_card_says_the_cost(w):
    ring.start(w.app, "Which topic should I take?")
    text, _ = w.told[-1]
    assert w.asked == [] and "7 requests to Claude Code and 3 requests to Antigravity" in text and "3 rounds" in text
    w.tap("no")
    assert w.asked == [] and "isn't waiting" in w.app.callback(f"ring:{next(iter(ring.STORE.all(w.app)))}:go")


def test_a_round_waits_for_everybody_and_then_reads_everybody(w):
    rid = panel(w)
    assert len(w.asked) == 3 and all(k["text_only"] == TEXT_WEB for _, k in w.asked)
    assert not any("### " in p for p, _ in w.asked)  # the first ideas are written without seeing the others'
    w.answer(0, "maker idea")
    w.answer(2, "outsider idea")
    assert len(w.asked) == 3
    w.answer(1, "skeptic idea")
    assert len(w.asked) == 6
    for p, _ in w.asked[3:]:
        assert all(x in p for x in ("maker idea", "skeptic idea", "outsider idea"))
    for i in range(3, 9):
        w.answer(i, f"post {i}")
    chair, kw = w.asked[9]
    assert (kw["brain"], kw["model"]) == ("claude", "opus") and "post 8" in chair and "maker idea" in chair
    w.answer(9, "Take the second.")
    assert w.told[-1][0] == "Take the second." and ring.STORE.get(w.app, rid)["state"] == "done"


def test_where_it_is_shows_in_one_line_that_changes(w, monkeypatch):
    lines = []
    monkeypatch.setattr(w.app, "notify", lambda text, **kw: w.told.append((text, kw)) or "app:line")
    monkeypatch.setattr(w.app.notifier, "edit", lambda ref, msg: lines.append((ref, msg.text)) or True)
    panel(w)
    n = len(w.told)
    w.answer(0, "maker idea")
    assert len(w.told) == n and lines[-1][0] == "app:line"
    assert "Maker" in lines[-1][1] and lines[-1][1].count("writing") == 2 and "round 1 of 3" in lines[-1][1]


def test_a_seat_that_fails_is_out_and_the_rest_go_on(w):
    panel(w)
    w.answer(0, "one")
    w.answer(1, "", ok=False)
    w.answer(2, "three")
    assert len(w.asked) == 5 and not any("You are Skeptic" in p for p, _ in w.asked[3:])
    w.answer(3, "", ok=False)
    w.answer(4, "alone")
    assert len(w.asked) == 5 and "fewer than two" in w.told[-1][0]


def test_stop_ends_it_and_late_posts_change_nothing(w):
    rid = panel(w)
    assert "at work already" in ring.start(w.app, "Something else entirely?")
    assert "Stopped" in ring.start(w.app, "stop") and w.stopped == ["j1", "j2", "j3"]
    w.answer(0, "late")
    assert ring.STORE.get(w.app, rid)["posts"] == []


def test_another_round_goes_on_from_what_was_said(w):
    rid = panel(w)
    for i in range(10):
        w.answer(i, f"post {i}")
    assert "8 requests" not in w.tap("more")
    assert len(w.asked) == 13 and "post 0" in w.asked[10][0]
    assert ring.STORE.get(w.app, rid)["plan"][-2:] == ["answers", "picks"]


def test_a_panel_lost_in_a_restart_isnt_at_work_for_ever(w, monkeypatch):
    rid = panel(w)
    ring.resume(w.app)
    assert ring.STORE.get(w.app, rid)["state"] == "running"  # its requests are still there
    monkeypatch.setattr(w.app.jobs, "get", lambda jid: None)
    ring.resume(w.app)
    assert ring.STORE.get(w.app, rid)["state"] == "stopped"


def test_seats_that_arent_set_up_are_left_out(w):
    w.app.settings.set("ring.seats", ["claude:sonnet", "nothere:x"])
    assert "at least two" in ring.start(w.app, "Which topic should I take?") and w.asked == []


# ----------------------------------------------------------------------------------------------------- both of them
def test_the_page_shows_what_is_on_and_takes_your_taps(w):
    assert module.act(w.app, {"what": "ring", "q": "Which topic should I take?"}).startswith("They're at it")
    d = module.page(w.app)
    assert d["on"] and d["ring"]["rows"][0]["state"] == "running" and d["compete"]["rows"] == []
    assert "spec" not in json.dumps(d["compete"])
    w.app.settings.set("ring.page", False)
    assert module.page(w.app)["ring"] is None
    w.app.settings.set("modules.enabled", [])
    assert module.page(w.app)["on"] is False and "off" in module.act(w.app, {"what": "ring", "q": "x" * 20})


def test_plain_words_start_them(w):
    said = {
        "have Claude and Antigravity compete on: explain a limit": ("compete", "explain a limit"),
        "get a panel to argue about: which topic to take": ("ring", "which topic to take"),
        "run the agent ring on which topic to take": ("ring", "which topic to take"),
        "the panel said it was fine": None,
        "ring me about the milk": None,
    }
    for text, want in said.items():
        got = [(m, s["q"]) for m in ("compete", "ring") for i in w.app.modules[m].intents() if (s := i.match(text))]
        assert got == ([want] if want else []), text
    msg = Incoming(text="", message_id=5)
    assert "No competitions yet" in w.app.modules["compete"].commands()[0].handler(msg, "")
