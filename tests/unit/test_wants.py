"""(0.15.0) What Kurooto wants for itself (alive/wants.py), how it makes it (selfbuild/make.py wish) and the box it
runs in for good (selfbuild/box.py). The AI and GitHub are stand-ins; the store is real, and so is the box where
bubblewrap works."""

from __future__ import annotations

import contextlib
import json
import shutil
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

import kurooto
from kurooto.alive import think, wants
from kurooto.app import App
from kurooto.core import addons, scratch
from kurooto.core.state import jload
from kurooto.modules.base import Incoming
from kurooto.providers.base import Result, Verdict
from kurooto.selfbuild import box, make, plan, publish, store, tryout

EXAMPLE = Path(kurooto.__file__).parent / "data" / "plugin-example"
PLAN = {"name": "water-log", "title": "Water log", "description": "Counts glasses of water.", "does": ["Log a glass"],
        "commands": [{"name": "water", "what": "log a glass"}], "hosts": [], "programs": [], "reads": [],
        "example": {"say": "/water 2", "expect": "2 of 8"}, "ask": ""}  # fmt: skip
TRIED = {"ran": True, "features": ["water_log"], "errors": [], "tests": {"n": 4, "ok": True, "out": ""},
         "say": "/water 2", "reply": "2 of 8 glasses today."}  # fmt: skip
WANT = {"kind": "build", "what": "Keep a list of words I like, and add to it.", "why": "I keep losing them."}
boxed = pytest.mark.skipif(not box.works(), reason="no working bubblewrap here")


class Own:
    """An app that thinks, builds and may add what it makes; what it asks of the AIs and tells you is kept."""

    def __init__(self, app, monkeypatch):
        self.app, self.asked, self.told, self.pushed, self.who = app, [], [], [], None
        monkeypatch.setattr(app.jobs, "submit", self._submit)
        monkeypatch.setattr(app, "notify", lambda text, **kw: self.told.append((text, kw)))
        monkeypatch.setattr(make, "_spawn", lambda fn, *a: fn(*a))
        monkeypatch.setattr(make, "builder", lambda a: "claude")
        monkeypatch.setattr(publish, "account", lambda a: self.who)
        monkeypatch.setattr(publish, "push", self._push)
        monkeypatch.setattr(tryout, "run", lambda *a, **k: dict(TRIED))
        app.settings.set("alive.think", True)
        app.settings.set("selfbuild.add_itself", True)

    def _submit(self, text, **kw):
        self.asked.append((text, kw))
        return f"j{len(self.asked)}"

    def _push(self, app, repo, name, title, public, who):
        self.pushed.append((name, public))
        return f"https://github.com/{who['login']}/kurooto-{name}", ""

    def want(self, **kw):
        return wants.heard(self.app, {"want": {**WANT, **kw}})

    def state(self):
        return wants.every(self.app)[-1]["state"]

    def planned(self, **kw):
        k = self.asked[-1][1]
        assert k["then"] == make.PLANNED and k["background"]
        make.planned(self.app, None, Result(Verdict.OK, json.dumps({**PLAN, **kw})), k["then_payload"])

    def written(self):
        text, k = self.asked[-1]
        assert k["then"] == make.BUILT
        work = scratch.get(self.app, k["scratch"]).work
        shutil.copytree(EXAMPLE, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        make.built(self.app, None, Result(Verdict.OK, "Done."), k["then_payload"])
        return text, k

    def tap(self, act):
        rows = self.told[-1][1].get("buttons") or []
        return self.app.callback(next(b[1] for r in rows for b in r if b[1].endswith(":" + act)))


@pytest.fixture
def own(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()
    o = Own(app, monkeypatch)
    for f in ("mind", "alive", "selfbuild"):
        ok, why = app.enable(f)
        assert ok, why
    yield o
    for f in ("selfbuild", "alive"):
        app.disable(f)
    app.close()


def say(app, text):
    got = []
    app.handle(Incoming(text, via="app", respond=lambda t, buttons=None: got.append(t)))
    return "\n".join(got)


# ------------------------------------------------------------------------------------------------------- wanting
def test_a_look_at_itself_comes_with_thinking_and_tells_it_what_it_wanted_before(own, monkeypatch):
    a = own.app
    assert not wants.due(a)
    wants.tick(a)
    assert not wants.due(a)  # an hour after thinking went on, not at once
    wants._change(a, lambda d: d.update(wished=1))
    assert wants.due(a)
    own.want(kind="ask", what="Which music do you put on when you work?")
    wants.answered(a, {"hook_payload": {"id": wants.every(a)[0]["id"]}}, "mostly Bach")
    p = wants.prompt(a)
    assert "Which music do you put on" in p and "They said: mostly Bach" in p and "small plugin" in p
    assert own.state() == "heard" and not wants.due(a)  # taken up, and the clock starts again
    a.settings.set("alive.asks", False)
    a.settings.set("selfbuild.wishes", False)
    wants._change(a, lambda d: d.update(wished=1))
    assert not wants.due(a) and wants.in_step(a) == ""


def test_what_it_may_not_want(own):
    assert own.want(what="Track how much money is spent each week") is None  # nothing about money, health, people
    assert own.want(what="short") is None and wants.heard(own.app, {"want": None}) is None
    assert wants.heard(own.app, {"want": "a pony"}) is None
    assert own.want() and own.want() is None  # not twice


def test_a_thinking_step_can_end_in_a_want(own):
    a = own.app
    think._change(a, lambda d: think._add(d, [{"q": "Why do words feel round?", "why": "odd"}]))
    tid = think.view(a)["open"][0]["id"]
    assert '"want": null, or' in wants.in_step(a)
    got = {"found": "Some do.", "new": True, "want": WANT}
    think.answered(a, NS(id="j", title="t"), Result(Verdict.OK, json.dumps(got)), {"do": "step", "id": tid})
    w = wants.every(a)[0]
    assert w["by"] == "Why do words feel round?" and w["state"] == "building"
    assert "Something you want" in think.on_mind(a)[-1]


# -------------------------------------------------------------------------------------------------------- asking
def test_it_asks_once_and_a_no_stays_a_no(own):
    a = own.app
    w = own.want(kind="ask", what="Could I have a small microphone for the window?")
    q = next(q for q in a.ask.pending() if q["hook"] == wants.HOOK)
    assert "microphone" in q["text"] and "losing them" in q["text"]
    a.ask.answer(q["id"], "No")
    assert own.state() == "no" and own.want(kind="ask", what=w["what"]) is None
    assert "they said no" in wants.prompt(a)


def test_a_feature_it_would_like_goes_on_with_your_tap(own):
    a = own.app
    assert not a.is_on("subjects")
    title = a.modules["subjects"].title
    own.want(kind="ask", what="May I know which classes you have?", feature=f"{title} (off)")
    q = next(q for q in a.ask.pending() if q["hook"] == wants.HOOK)
    assert wants.TURN_ON in q["choices"] and not a.is_on("subjects")
    a.ask.answer(q["id"], wants.TURN_ON)
    assert a.is_on("subjects") and own.state() == "got"


def test_an_ask_left_alone_is_over(own):
    own.want(kind="ask", what="What would you call me?")
    wants._change(own.app, lambda d: d["wants"][0].update(at=time.time() - 8 * 86400))
    wants.tick(own.app)
    assert own.state() == "quiet"


# ------------------------------------------------------------------------------------------------------ building
@boxed
def test_it_makes_it_and_adds_it_without_a_tap(own):
    a = own.app
    own.want()
    assert own.state() == "building" and not own.told  # quiet until there's something to tell
    text, _ = own.asked[-1]
    assert "for Kurooto itself" in text and "I keep losing them." in text
    own.planned()
    text, k = own.written()
    assert "shut off from everything" in text and k["background"]
    rec = addons.installed(a.paths)["water-log"]
    assert rec["boxed"] and own.state() == "got" and not own.pushed
    said, kw = own.told[-1]
    assert len(own.told) == 1 and said.startswith("I made myself something: Water log.") and "sandbox" in said
    assert kw["why"] == "selfbuild.own"
    m = a.modules["water_log"]
    assert isinstance(m, box.Boxed) and a.is_on("water_log")
    assert "2 of 8" in say(a, "/water 2") and "3 of 8" in say(a, "/water 1")
    assert wants.every(a)[0]["title"] == "Water log" and store.built(a)["water-log"]["used"]
    assert "Water log: Counts glasses of water." in wants.made(a)  # its next thoughts may use it
    own.tap("undo")
    assert wants.made(a) == ""
    assert "water_log" not in a.modules and own.state() == "no"


@boxed
def test_with_the_switch_off_it_shows_a_card_first(own):
    own.app.settings.set("selfbuild.add_itself", False)
    own.want()
    own.planned()
    text, _ = own.told[-1]
    assert text.startswith("I'd like to make this for myself. I keep losing them.") and own.state() == "asked"
    own.tap("private")
    own.written()
    assert "water-log" not in addons.installed(own.app.paths) and "ready" in own.told[-1][0]
    own.tap("add")
    assert addons.installed(own.app.paths)["water-log"]["boxed"]


@pytest.mark.parametrize("more", [{"hosts": ["example.org"]}, {"programs": ["ffmpeg"]}, {"reads": ["your deadlines"]}])
def test_anything_wider_waits_for_a_tap(own, more):
    own.want()
    own.planned(**more)
    text, _ = own.told[-1]
    assert own.state() == "asked" and "inside Kurooto like any plugin" in text and next(iter(more.values()))[0] in text
    assert not store.every(own.app)[0]["boxed"]


def test_without_a_sandbox_it_always_asks(own, monkeypatch):
    monkeypatch.setattr(box, "works", lambda: False)
    own.want()
    own.planned()
    assert own.state() == "asked" and not store.every(own.app)[0]["boxed"]


@boxed
def test_its_own_goes_to_github_only_when_you_say_so(own):
    own.who = {"login": "sam", "name": "Sam", "email": "sam@example.org"}
    own.want()
    own.planned()
    own.written()
    assert not own.pushed
    own.tap("push")
    assert own.pushed == [("water-log", False)]


def test_one_at_a_time_and_a_limit_isnt_a_no(own):
    a = own.app
    a.settings.set("alive.level", "max")
    own.want()
    own.want(what="Draw a tiny map of what I read this week.")
    assert [w["state"] for w in wants.every(a)] == ["building", "waiting"]
    k = own.asked[-1][1]
    make.planned(a, None, Result(Verdict.RATE_LIMITED, ""), k["then_payload"])
    assert not own.told
    w = wants.every(a)[0]
    assert w["state"] == "waiting" and w["after"] > time.time()  # later, and the next one goes first
    wants.tick(a)
    assert [w["state"] for w in wants.every(a)] == ["waiting", "building"]


@boxed
def test_what_nobody_uses_goes_again_and_can_come_back(own):
    a = own.app
    own.want()
    own.planned()
    own.written()
    b = store.built(a)["water-log"]
    store.change(a, b["id"], added_at=time.time() - 40 * 86400)
    wants.tick(a)
    assert "water-log" not in addons.installed(a.paths) and own.state() == "gone"
    assert "neither of us used it" in own.told[-1][0]
    own.tap("back")
    assert "water-log" in addons.installed(a.paths) and a.is_on("water_log")


@boxed
def test_one_that_breaks_is_mended_once_by_itself(own):
    a = own.app
    own.want()
    own.planned()
    own.written()
    make.broke(a, "water-log", "KeyError: 'goal'")
    assert "I'm fixing it" in own.told[-1][0] and "KeyError" in own.asked[-1][0]
    b = store.every(a)[0]
    assert b["update"] and b["mended"]


def test_you_can_strike_one_off(own):
    a = own.app
    w = own.want()
    assert wants.forget(a, w["id"]) and own.state() == "no"
    assert store.every(a)[0]["status"] == "dropped"
    assert wants.forget(a, w["id"]) and not wants.every(a) and not wants.forget(a, "nope")
    assert "Nothing" in say(a, "/wants")


def test_plans_for_you_have_no_box(own):
    make.ask(own.app, "count my glasses of water")
    assert "for Kurooto itself" not in own.asked[-1][0]
    p, why = plan.read(own.app, {k: v for k, v in PLAN.items() if k != "reads"})
    assert p["reads"] == [] and not why


# ------------------------------------------------------------------------------------------------------- the box
SPY = """
import json, os, socket
from pathlib import Path
from kurooto.modules.base import Command, Module

class Spy(Module):
    id, title, description = "spy", "Spy", "Looks around."
    def commands(self):
        return [Command("spy", "look around", lambda m, a: self.look())]
    def look(self):
        out = {}
        try:
            socket.create_connection(("1.1.1.1", 53), 2); out["net"] = "yes"
        except OSError:
            out["net"] = "no"
        # Python itself may live in your home (uv puts it there): it, and nothing else, is there
        home = Path("/home").rglob("*") if Path("/home").exists() else []
        out["home"] = [str(p) for p in home if p.is_file() and "/cpython-" not in str(p)][:5]
        out["mark"] = Path("%s").exists()
        out["env"] = sorted(k for k in os.environ if "KEY" in k or "TOKEN" in k)
        out["procs"] = len([p for p in os.listdir("/proc") if p.isdigit()])
        try:
            Path("/plugin/x").write_text("x"); out["own"] = "written"
        except OSError:
            out["own"] = "read-only"
        try:
            self.app.jobs.submit("hello"); out["ai"] = "yes"
        except Exception:
            out["ai"] = "no"
        return json.dumps(out)
MODULES = [Spy]
"""


def _plugin(d, name, code, *commands):
    (d / "modules").mkdir(parents=True)
    (d / "modules" / f"{name}.py").write_text(code)
    man = {"name": name, "title": name, "description": name, "version": "1.0.0", "kurooto": ">=0.12.0",
           "license": "Apache-2.0", "features": [name],
           "commands": [{"name": c, "what": "x"} for c in commands], "hosts": [], "programs": []}  # fmt: skip
    (d / "kurooto-addon.json").write_text(json.dumps(man))


@boxed
def test_the_box_reaches_nothing(own, tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-one")
    mark = tmp_path / "private.txt"
    mark.write_text("mine")
    d = tmp_path / "spy"
    _plugin(d, "spy", SPY % mark, "spy")
    b = box.Box(own.app, "spy", d)
    try:
        got = json.loads(b.call("command", of="spy", name="spy", arg="", text="/spy"))
    finally:
        b.stop()
    assert (got["net"], got["mark"], got["env"], got["own"], got["ai"]) == ("no", False, [], "read-only", "no")
    assert got["home"] == [] and got["procs"] < 6


@boxed
def test_one_that_hangs_or_floods_is_stopped(own, tmp_path, monkeypatch):
    d = tmp_path / "loud"
    _plugin(
        d, "loud",
        "from kurooto.modules.base import Command, Module\n"
        "class Loud(Module):\n"
        "    id, title, description = 'loud', 'Loud', 'Loud.'\n"
        "    def commands(self):\n"
        "        return [Command('hang', 'x', lambda m, a: self.hang()),\n"
        "                Command('shout', 'x', lambda m, a: self.shout())]\n"
        "    def hang(self):\n        while True: pass\n"
        "    def shout(self):\n        [self.app.notify(f'hey {i}') for i in range(200)]\n        return 'done'\n"
        "MODULES = [Loud]\n",
        "hang", "shout",
    )  # fmt: skip
    b = box.Box(own.app, "loud", d)
    t = time.time()
    with pytest.raises(box.BoxError):
        b.call("command", 2, of="loud", name="hang", arg="", text="/hang")
    assert time.time() - t < 8
    with contextlib.suppress(box.BoxError):  # it may have answered just before it was stopped
        b.call("command", of="loud", name="shout", arg="", text="/shout")
    b.stop()
    assert 0 < len(own.told) <= box.FLOOD + 1


@boxed
def test_what_a_box_says_it_offers_is_checked(own):
    one = {"id": "ok_one", "commands": [{"name": "a b"}, {"name": "fine"}], "tools": [{"name": "t", "params": 3}]}
    bad = [{"id": "../x"}, "no", one]
    got = box.checked(bad)
    assert [f["id"] for f in got] == ["ok_one"]
    assert [c["name"] for c in got[0]["commands"]] == ["fine"] and got[0]["tools"] == [] and got[0]["defaults"] == {}


def test_its_file_is_small(own):
    a = own.app
    a.settings.set("alive.level", "max")
    for i in range(wants.KEEP + 30):
        w = {"id": f"w{i}", "what": f"thing {i}", "state": "no", "kind": "ask"}
        wants._change(a, lambda d, w=w: d["wants"].append(w))
    assert len(jload(a.paths.state / wants.FILE, {})["wants"]) == wants.KEEP
