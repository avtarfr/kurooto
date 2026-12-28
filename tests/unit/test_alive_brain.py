"""(0.16.10, alive.brain) Its own time on one AI: every step of it, and no other AI steps in when that one can't."""

from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from kurooto.alive import think
from kurooto.app import App
from kurooto.modules.base import Incoming
from kurooto.selfbuild import make
from tests.fakes.openai import FakeOpenAI


@pytest.fixture
def two(tmp_path, monkeypatch):
    """Two AIs that count what they're asked: "custom" is the main one, "ollama" takes over for it."""
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    mine, other = FakeOpenAI(), FakeOpenAI(key="sk-other")
    app = App()
    app.secrets.set("custom.api_key", mine.key)
    app.secrets.set("ollama.api_key", other.key)
    app.settings.set("brain.base_urls", {"custom": mine.base, "ollama": other.base})
    app.settings.set("brain.models", {"custom": {"medium": "a"}, "ollama": {"medium": "b"}})
    app.settings.set("brain.main", "custom")
    app.settings.set("brain.fallback", "custom")
    yield NS(app=app, mine=mine, other=other)
    mine.close()
    other.close()
    app.close()


@pytest.mark.parametrize("mode", ["429", "401"])
def test_no_other_ai_steps_in(two, mode):
    two.other.mode = mode
    jid = two.app.jobs.submit("hello", effort="medium", brain="ollama", alone=True)
    two.app.jobs.run_next()
    assert two.other.requests and not two.mine.requests
    assert two.app.jobs.get(jid).status != "done"


def test_an_ai_that_is_gone_is_not_replaced(two):
    two.app.jobs.submit("hello", effort="medium", brain="nobody", alone=True)
    two.app.jobs.run_next()
    assert not two.mine.requests and not two.other.requests


def test_without_it_the_other_still_steps_in(two):
    two.other.mode = "429"
    two.app.jobs.submit("hello", effort="medium", brain="ollama")
    two.app.jobs.submit("hello", effort="medium")
    two.app.jobs.run_next()
    two.app.jobs.run_next()
    assert two.mine.requests


def test_every_step_goes_to_the_one_you_picked(two, monkeypatch):
    out = []
    monkeypatch.setattr(two.app.jobs, "submit", lambda p, **kw: out.append(kw) or "j1")
    think.submit(two.app, "p", "t", {"do": "read"}, "claude")
    assert out[-1]["brain"] == "claude" and "alone" not in out[-1]
    two.app.settings.set("alive.brain", "agy")
    assert think.brains(two.app) == ["agy"]
    for begun_on in ("claude", ""):  # a walk begun on another AI, and "whichever isn't that one"
        think.submit(two.app, "p", "t", {"do": "read"}, begun_on)
        assert out[-1]["brain"] == "agy" and out[-1]["alone"]


def test_a_plugin_it_wants_too_but_not_one_you_asked_for(two):
    two.app.settings.set("alive.brain", "agy")
    assert make._on(two.app, {"want": "w1"}, "claude") == {"brain": "agy", "alone": True}
    assert make._on(two.app, {}, "claude") == {"brain": "claude"}
    two.app.settings.set("alive.brain", "")
    assert make._on(two.app, {"want": "w1"}, "claude") == {"brain": "claude"}


def test_from_chat(two):
    alive, msg = two.app.modules["alive"], Incoming(text="", via="web")
    assert "in turns" in alive._cmd(msg, "ai")
    assert "Antigravity" in alive._cmd(msg, "ai agy") and two.app.settings.get("alive.brain") == "agy"
    assert "or all" in alive._cmd(msg, "ai nonsense") and two.app.settings.get("alive.brain") == "agy"
    alive._cmd(msg, "ai all")
    assert two.app.settings.get("alive.brain") == ""
