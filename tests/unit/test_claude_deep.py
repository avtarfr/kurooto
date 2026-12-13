"""(0.10.4) Opus as a choice and Claude Code's own effort levels: xhigh and max go to Claude Code as itself while the
rest of Kurooto counts the request as high; Opus is in the pickers (brain.claude.offer) and "@opus ..." sends one
message to Claude Code with that model; Opus's limit may step down to Sonnet (brain.claude.opus_step_down). The
default stays Haiku / Sonnet / Sonnet. No real Claude Code: fakes."""

from __future__ import annotations

from pathlib import Path

import pytest

from kurooto import providers
from kurooto.providers.base import Result, Task, Verdict
from kurooto.providers.claude import MODELS, ClaudeCode
from kurooto.web.api import Api
from tests.unit.test_chat_pick_brain import Up, asked  # noqa: F401
from tests.unit.test_chat_sessions import S1, chat, send  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401


@pytest.fixture
def app(tmp_path, monkeypatch):
    from kurooto.app import App

    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    a = App()
    yield a
    a.close()


def flags(c: ClaudeCode, task: Task, tmp: Path) -> dict:
    a = c.args(task, tmp)
    return {
        "effort": a[a.index("--effort") + 1] if "--effort" in a else None,
        "model": a[a.index("--model") + 1] if "--model" in a else None,
    }


def test_the_defaults_are_unchanged_haiku_then_sonnet(app, tmp_path):
    assert MODELS == {"low": "haiku", "medium": "sonnet", "high": "sonnet"}
    c = ClaudeCode(exe="claude", app=app)
    assert flags(c, Task(prompt="x", effort="low"), tmp_path) == {"effort": "low", "model": "haiku"}
    assert flags(c, Task(prompt="x", effort="medium"), tmp_path) == {"effort": "medium", "model": "sonnet"}
    assert flags(c, Task(prompt="x", effort="high"), tmp_path) == {"effort": "high", "model": "sonnet"}


def test_xhigh_and_max_are_passed_to_claude_code_and_pick_no_model_of_their_own(app, tmp_path):
    c = ClaudeCode(exe="claude", app=app)
    assert flags(c, Task(prompt="x", effort="high", deep="max"), tmp_path) == {"effort": "max", "model": "sonnet"}
    assert flags(c, Task(prompt="x", effort="high", deep="xhigh", model="opus"), tmp_path) == {
        "effort": "xhigh",
        "model": "opus",
    }


def test_haiku_has_no_levels_above_high_and_the_switch_turns_them_off(app, tmp_path):
    c = ClaudeCode(exe="claude", app=app)
    assert flags(c, Task(prompt="x", effort="high", deep="max", model="haiku"), tmp_path)["effort"] == "high"
    app.settings.set("brain.claude.efforts_extra", False)
    assert flags(c, Task(prompt="x", effort="high", deep="max"), tmp_path)["effort"] == "high"


def test_the_chat_page_lists_opus_and_the_extra_levels_for_claude_only(chat, monkeypatch):  # noqa: F811
    app = chat.app
    real = providers.build
    monkeypatch.setattr(
        providers, "build", lambda a, w: ClaudeCode(exe="claude", app=a) if w == "claude" else real(a, w)
    )
    claude = next(b for b in Api(app).get("chat")[1]["brains"] if b["id"] == "claude")
    assert "opus" in claude["models"] and "sonnet" in claude["models"]
    assert claude["efforts"] == ["low", "medium", "high", "xhigh", "max"]
    app.settings.set("brain.claude.efforts_extra", False)
    claude = next(b for b in Api(app).get("chat")[1]["brains"] if b["id"] == "claude")
    assert claude["efforts"] == ["low", "medium", "high"]
    app.settings.set("brain.claude.offer", ["sonnet"])
    claude = next(b for b in Api(app).get("chat")[1]["brains"] if b["id"] == "claude")
    assert "opus" not in claude["models"]


def test_a_chat_may_ask_claude_code_for_max_but_no_other_ai(chat):  # noqa: F811
    send(chat, op="session.new", args={"session": S1})
    ok = send(chat, op="session.brain", args={"session": S1, "brain": "claude", "effort": "max", "model": "opus"})[1]
    assert ok["ok"] and "max" in ok["note"]
    row = next(r for r in ok["sessions"] if r["id"] == S1)
    assert (row["effort"], row["model"]) == ("max", "opus")
    no = send(chat, op="session.brain", args={"session": S1, "brain": "gemini", "effort": "max"})[1]
    assert not no["ok"] and "low, medium, high" in no["note"]
    chat.app.settings.set("brain.claude.efforts_extra", False)
    assert not send(chat, op="session.brain", args={"session": S1, "brain": "claude", "effort": "xhigh"})[1]["ok"]


def test_a_chats_max_reaches_the_request_and_at_opus_names_one_message(chat):  # noqa: F811
    send(chat, op="session.new", args={"session": S1})
    send(chat, op="session.brain", args={"session": S1, "brain": "claude", "effort": "max"})
    got = asked(chat)
    send(chat, text="prove it", session=S1)
    assert got[-1][1]["brain"] == "claude" and got[-1][1]["effort"] == "max"
    send(chat, text="@opus is this compact?")
    prompt, kw = got[-1]
    assert kw["brain"] == "claude" and kw["model"] == "opus" and "@opus" not in prompt and "compact" in prompt
    send(chat, text="and now?")
    assert "model" not in got[-1][1]  # one message only


def test_submit_counts_max_as_high_and_remembers_it(app):
    jid = app.jobs.submit("hard one", brain="claude", effort="max", model="opus", background=True)
    row = app.jobs._read("select effort_req, deep, model_req from jobs where id=?", (jid,))
    assert tuple(row) == ("high", "max", "opus")
    plain = app.jobs.submit("easy", brain="claude", effort="high", background=True)
    assert tuple(app.jobs._read("select effort_req, deep from jobs where id=?", (plain,))) == ("high", None) or tuple(
        app.jobs._read("select effort_req, deep from jobs where id=?", (plain,))
    ) == ("high", "")


class Seq(ClaudeCode):
    """Claude Code with each run's answer given: the models it was asked for are kept."""

    def __init__(self, answers, **kw):
        super().__init__(exe="claude", **kw)
        self.answers, self.asked, self.counted = list(answers), [], []

    def _run(self, task, meter=True):
        self.asked.append(task.model or self.models[task.effort])
        r = self.answers.pop(0)
        if meter:
            self.counted.append(r.verdict)
        return r


LIMIT = Result(Verdict.RATE_LIMITED, "", 1.0, "Opus weekly limit reached")


def test_opus_steps_down_to_sonnet_when_its_limit_is_reached_and_only_with_the_switch(app):
    app.settings.set("brain.claude.opus_step_down", True)
    c = Seq([LIMIT, Result(Verdict.OK, "fine", 2.0, model="claude-sonnet-5")], app=app)
    r = c.run(Task(prompt="x", effort="high", model="opus"))
    assert r.ok and r.text == "fine" and r.usage["stepped_down_from"] == "opus"
    assert c.asked == ["opus", "sonnet"] and c.counted == [Verdict.OK]  # the Opus limit wasn't counted against Sonnet

    c = Seq([LIMIT, Result(Verdict.RATE_LIMITED, "", 1.0, "Sonnet limit")], app=app)
    assert c.run(Task(prompt="x", effort="high", model="opus")).verdict == Verdict.RATE_LIMITED
    assert c.counted == [Verdict.RATE_LIMITED]  # nothing answered: the first one's limit is counted as before

    app.settings.set("brain.claude.opus_step_down", False)
    c = Seq([LIMIT], app=app)
    assert c.run(Task(prompt="x", effort="high", model="opus")).verdict == Verdict.RATE_LIMITED
    assert c.asked == ["opus"]
    app.settings.set("brain.claude.opus_step_down", True)
    c = Seq([LIMIT], app=app)  # Sonnet's own limit never steps anywhere
    assert c.run(Task(prompt="x", effort="high")).verdict == Verdict.RATE_LIMITED and c.asked == ["sonnet"]
