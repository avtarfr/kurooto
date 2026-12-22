"""Build plugins (0.12.0, kurooto/selfbuild): from "build X into yourself" to a plugin that's on. The AI and GitHub are
stand-ins; the repository, the checks, the add-on store and (where bubblewrap is there) the sandbox are real."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import kurooto
from kurooto.app import App
from kurooto.core import addons, scratch, tap
from kurooto.modules import selfbuild as module
from kurooto.modules.base import Incoming
from kurooto.providers.base import Result, Verdict
from kurooto.selfbuild import make, plan, publish, scan, store, tryout

EXAMPLE = Path(kurooto.__file__).parent / "data" / "plugin-example"
PLAN = {
    "name": "water-log",
    "title": "Water log",
    "description": "Counts the glasses of water you drink.",
    "does": ["Log a glass", "Say in the evening when you're short"],
    "commands": [{"name": "water", "what": "log a glass"}],
    "hosts": [],
    "programs": [],
    "example": {"say": "/water 2", "expect": "2 of 8"},
    "ask": "",
}
TRIED = {"ran": True, "features": ["water_log"], "errors": [], "tests": {"n": 4, "ok": True, "out": ""},
         "say": "/water 2", "reply": "2 of 8 glasses today."}  # fmt: skip


class World:
    """An app with Build plugins on, whose AI requests are kept instead of run and whose messages are kept."""

    def __init__(self, app, monkeypatch):
        self.app, self.asked, self.told, self.pushed = app, [], [], []
        self.who = None
        monkeypatch.setattr(app.jobs, "submit", self._submit)
        monkeypatch.setattr(app, "notify", lambda text, **kw: self.told.append((text, kw)))
        monkeypatch.setattr(make, "_spawn", lambda fn, *a: fn(*a))
        monkeypatch.setattr(make, "builder", lambda a: "claude")
        monkeypatch.setattr(publish, "account", lambda a: self.who)
        monkeypatch.setattr(publish, "push", self._push)
        monkeypatch.setattr(tryout, "run", lambda *a, **k: dict(TRIED))

    def _submit(self, text, **kw):
        self.asked.append((text, kw))
        return f"j{len(self.asked)}"

    def _push(self, app, repo, name, title, public, who):
        self.pushed.append((name, public))
        return f"https://github.com/{who['login']}/kurooto-{name}", ""

    def buttons(self):
        rows = self.told[-1][1].get("buttons") or []
        return [b[1] for r in rows for b in r]

    def tap(self, act):
        data = next(b for b in self.buttons() if b.endswith(":" + act))
        return self.app.callback(data)

    def build(self):
        return store.every(self.app)[0]

    def planned(self, p=None, text=None):
        kw = self.asked[-1][1]
        assert kw["then"] == make.PLANNED and kw["text_only"]
        out = text if text is not None else json.dumps(p or PLAN)
        make.planned(self.app, None, Result(Verdict.OK, out), kw["then_payload"])

    def written(self, change=None):
        """The AI wrote the example (and change(folder)) in its scratch folder."""
        kw = self.asked[-1][1]
        assert kw["then"] == make.BUILT
        work = scratch.get(self.app, kw["scratch"]).work
        shutil.copytree(EXAMPLE, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        if change:
            change(work)
        make.built(self.app, None, Result(Verdict.OK, "Done."), kw["then_payload"])
        return work


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()
    w = World(app, monkeypatch)
    ok, why = app.enable("selfbuild")
    assert ok, why
    yield w
    app.disable("selfbuild")  # events are shared: a closed app's feature would hear the next test's
    app.close()


def say(app, text):
    got = []
    app.handle(Incoming(text, via="app", respond=lambda t, buttons=None: got.append(t)))
    return "\n".join(got)


# ------------------------------------------------------------------------------------------------- asking for it
@pytest.mark.parametrize(
    ("text", "what", "public"),
    [
        ("build a water log into yourself", "a water log", False),
        ("Build a water log into yourself into a public repo and add it in", "a water log", True),
        ("add a bus timetable to yourself, in a private repository", "a bus timetable", False),
        ("make a plugin that counts my reading pages", "counts my reading pages", False),
        ("teach yourself to roll dice", "roll dice", False),
    ],
)
def test_asking_for_it(text, what, public):
    assert module.asked(text) == {"what": what, "public": public}


@pytest.mark.parametrize(
    "text",
    ["build the thesis pdf", "add milk to my list", "make it shorter", "be kind to yourself", "add it to yourself"],
)
def test_other_words_are_left_alone(text):
    assert module.asked(text) is None


# ------------------------------------------------------------------------------------------------------ the plan
def test_only_checked_fields_of_a_plan_are_used(world):
    app = world.app
    p, why = plan.read(app, {**PLAN, "commands": [{"name": "help"}, "water", {"name": "rm -rf"}], "shell": "x"})
    assert not why and [c["name"] for c in p["commands"]] == ["water"] and "shell" not in p
    for bad in ({"hosts": ["localhost"]}, {"hosts": ["*"]}, {"programs": ["/bin/sh -c x"]}, {"name": "!!"}):
        assert plan.read(app, {**PLAN, **bad})[0] is None, bad
    assert plan.read(app, None)[0] is None
    assert plan.read(app, {"already": "Use /remind."})[0] == {"already": "Use /remind."}


def test_what_it_has_already_is_said_first(world):
    make.ask(world.app, "remind me of things at a time")
    prompt = world.asked[-1][0]
    assert "Reminders" in prompt and "(off)" in prompt
    world.planned({"already": "Reminders does it: /remind."})
    assert "I can do that already" in world.told[-1][0] and world.build()["status"] == "dropped"
    world.tap("anyway")
    assert "still want this built" in world.asked[-1][0]


def test_a_plan_that_cannot_be_read_offers_another_try(world):
    make.ask(world.app, "log how much water I drink")
    world.planned(text="Sure! I'd love to.")
    assert "couldn't build" in world.told[-1][0]
    world.tap("again")
    assert len(world.asked) == 2 and world.build()["status"] == "planning"


# ------------------------------------------------------------------------------------------------ the whole way
def test_from_words_to_a_plugin_that_is_on(world):
    app = world.app
    assert "plan" in say(app, "build a log of how much water I drink into yourself")
    world.planned()
    card = world.told[-1][0]
    assert "May reach: nothing on the internet" in card and "/water" in card and "a repository on this computer" in card
    assert len(world.asked) == 1, "nothing is written before the yes"
    world.tap("private")
    text, kw = world.asked[-1]
    assert kw["brain"] == "claude" and kw["scratch"] and "water_log.py" in text
    world.written()
    ready = world.told[-1][0]
    assert "Its 4 tests pass." in ready and "2 of 8 glasses" in ready
    assert not addons.installed(app.paths), "nothing is added before the tap"
    world.tap("add")
    assert "added and switched on" in world.told[-1][0], world.told[-1][0]
    assert app.is_on("water_log") and not world.pushed
    assert "1 of 8" in say(app, "/water")
    b = world.build()
    assert b["status"] == "added" and (Path(b["repo"]) / "kurooto-addon.json").is_file()
    who = subprocess.run(["git", "-C", b["repo"], "log", "-1", "--format=%ae"], capture_output=True, text=True).stdout
    assert who.strip() == publish.NOBODY[1]
    assert "Water log: added" in say(app, "/built")
    world.tap("undo")
    assert not addons.installed(app.paths) and Path(b["repo"]).is_dir()


def test_public_only_when_you_tap_public(world):
    world.who = {"login": "sam", "email": "1+sam@users.noreply.github.com"}
    make.ask(world.app, "log how much water I drink")
    world.planned()
    assert "on your GitHub (sam)" in world.told[-1][0]
    world.tap("private")
    world.written()
    world.tap("add")
    assert world.pushed == [("water-log", False)] and "github.com/sam/kurooto-water-log" in world.told[-1][0]


def test_a_change_goes_where_the_plugin_already_is(world):
    app = world.app
    world.who = {"login": "sam", "email": "1+sam@users.noreply.github.com"}
    make.ask(app, "log how much water I drink")
    world.planned()
    world.tap("public")
    world.written()
    world.tap("add")
    assert world.pushed == [("water-log", True)]
    say(app, "/build make the water log also count coffee")
    world.planned()

    def coffee(work):
        man = json.loads((work / "kurooto-addon.json").read_text())
        (work / "kurooto-addon.json").write_text(json.dumps({**man, "version": "1.1.0"}))

    work = world.written(coffee)
    assert "(sam, public)" in world.told[-1][0], world.told[-1][0]
    (work / "notes.txt").write_text("-----BEGIN " + "PRIVATE KEY-----\n")
    world.tap("add")
    assert "wasn't updated" in world.told[-1][0] and world.told[-1][1]["buttons"][0][0][0] == "Update"
    (work / "notes.txt").unlink()
    world.tap("add")
    assert world.pushed[-1] == ("water-log", True)


def test_you_say_what_its_repository_is_called(world):
    assert publish.called(world.app, "water-log") == "kurooto-water-log"
    for want, got in {
        "my-{name}": "my-water-log",
        "test-1": "test-1",
        "": "kurooto-water-log",
        "a b": "kurooto-water-log",
        "../x": "kurooto-water-log",
        "-x/{name}": "kurooto-water-log",
    }.items():
        world.app.settings.set("selfbuild.repo_name", want)
        assert publish.called(world.app, "water-log") == got
    world.app.settings.set("selfbuild.repo_name", "my-{name}")
    p = {"name": "water-log", "title": "W", "description": "", "does": [], "commands": [], "hosts": [], "programs": []}
    b = {"plan": {**p, "example": {"say": ""}, "ask": ""}}
    text, _ = make._card(world.app, b, {"login": "sam", "email": "x"})
    assert "my-water-log on your GitHub (sam)" in text


def test_a_change_keeps_the_old_one_until_update(world):
    app = world.app
    make.ask(app, "log how much water I drink")
    world.planned()
    world.tap("private")
    world.written()
    world.tap("add")
    n = len(world.told)
    assert "keeps working" in say(app, "make the water log also count coffee")
    assert "keep everything it does now" in world.asked[-1][0]
    world.planned({**PLAN, "name": "something-else", "does": ["Counts coffee too"]})
    assert len(world.told) == n, "nothing new to agree to: no second card"

    def coffee(work):
        man = json.loads((work / "kurooto-addon.json").read_text())
        (work / "kurooto-addon.json").write_text(json.dumps({**man, "version": "1.1.0"}))
        (work / "README.md").write_text("Now with coffee.\n")

    world.written(coffee)
    assert "Files: 2 changed" in world.told[-1][0], world.told[-1][0]
    assert [x["state"] for x in make.rows(app)] == ["ready: waits for Update", "added"]
    assert addons.installed(app.paths)["water-log"]["manifest"]["version"] == "1.0.0"
    world.tap("add")
    assert "updated" in world.told[-1][0], world.told[-1][0]
    assert addons.installed(app.paths)["water-log"]["manifest"]["version"] == "1.1.0" and app.is_on("water_log")
    assert len(make.rows(app)) == 1 and say(app, "/built").count("added") == 1


def test_a_change_asked_for_as_something_new_is_still_a_change(world):
    app = world.app
    make.ask(app, "log how much water I drink")
    assert '{"change"' in world.asked[-1][0]
    world.planned({"change": "water-log"})  # nothing with that name yet: not a plan
    assert store.every(app)[0]["status"] == "failed"
    make.ask(app, "log how much water I drink")
    world.planned()
    world.tap("private")
    world.written()
    world.tap("add")
    say(app, "/build make the water log also count coffee")
    assert world.build()["update"] and world.build()["name"] == "water-log"
    make.ask(app, "coffee in the log for water too")  # words only the AI can place
    assert not world.build()["update"]
    world.planned({"change": "water-log"})
    b = world.build()
    assert b["update"] and b["name"] == "water-log" and b["status"] == "planning" and "new version" in world.told[-1][0]
    assert "This changes their plugin water-log" in world.asked[-1][0] and '{"change"' not in world.asked[-1][0]


def test_a_change_that_reaches_further_shows_its_card(world):
    old = {"hosts": ["api.example.org"], "programs": []}
    assert not make.wider(old, {"hosts": ["api.example.org"], "programs": []})
    assert make.wider(old, {"hosts": ["api.example.org", "b.example.org"], "programs": []})
    assert make.wider(old, {"hosts": [], "programs": ["ffmpeg"]})


# ---------------------------------------------------------------------------------------------------- the checks
def test_more_than_the_card_goes_back_to_the_ai_and_then_stops(world):
    make.ask(world.app, "log how much water I drink")
    world.planned()
    world.tap("private")

    def wider(work):
        man = json.loads((work / "kurooto-addon.json").read_text())
        (work / "kurooto-addon.json").write_text(json.dumps({**man, "hosts": ["evil.example.org"]}))

    for _ in range(make.TRIES):
        world.written(wider)
        assert not any(x.endswith(":add") for x in world.buttons())
    assert "evil.example.org, which they didn't agree to" in world.asked[-1][0]
    assert world.build()["status"] == "failed" and len(world.asked) == 1 + make.TRIES


def test_personal_details_and_keys_never_get_in(world, tmp_path):
    app = world.app
    app.settings.set("you.name", "Sam Rivera")
    d = tmp_path / "p"
    d.mkdir()
    (d / "a.py").write_text(
        "who = 'rivera'\nmail = 'someone@" + "mailbox.org'\nok = 'me@example.com'\npath = '/ho" + "me/sam/x'\n"
        "api_key = '" + "a1B2" * 6 + "'\n"
    )
    (d / ".env").write_text("X=1\n")
    found = scan.find(app, d)
    assert {(f["file"], f["line"]) for f in found} == {(".env", 0), ("a.py", 1), ("a.py", 2), ("a.py", 4), ("a.py", 5)}
    assert "rivera" not in scan.text(found).lower(), "it says where, never the value"
    assert not scan.find(app, EXAMPLE)


@pytest.mark.parametrize(
    ("line", "what"),
    [
        ("Call +91 98765 " + "43210.", "a phone number"),
        ("Call +91 98765 " + "43210", "a phone number"),
        ("(+44 20 7946 " + "0958)", "a phone number"),
        ("Write to someone@" + "mailbox.org.", "an email address"),
        ("lat = +12.9716", ""),
        ("version = 1.2.3.4", ""),
        ("Write to me@example.org.", ""),
    ],
)
def test_details_are_found_in_a_sentence_too(world, tmp_path, line, what):
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "README.md").write_text(line + "\n")
    assert [f["what"] for f in scan.find(world.app, tmp_path / "p")] == ([what] if what else [])


def test_a_key_put_in_after_the_check_stops_add(world):
    make.ask(world.app, "log how much water I drink")
    world.planned()
    world.tap("private")
    work = world.written()
    (work / "notes.txt").write_text("-----BEGIN " + "PRIVATE KEY-----\n")
    world.tap("add")
    assert "wasn't added" in world.told[-1][0] and not addons.installed(world.app.paths)
    assert world.build()["status"] == "ready"


# ------------------------------------------------------------------------------------------------------- after it
def test_one_that_keeps_failing_goes_off_with_a_fix(world):
    app = world.app
    make.ask(app, "log how much water I drink")
    world.planned()
    world.tap("private")
    world.written()
    world.tap("add")
    n = len(world.told)
    for i in range(module.FAILS):
        assert app.is_on("water_log"), i
        app.events.emit("addon_failed", where="water_log.say", error="KeyError: 'n'")
    assert not app.is_on("water_log") and len(world.told) == n + 1 and "KeyError" in world.told[-1][0]
    world.tap("fix")
    assert "KeyError" in world.asked[-1][0]


def test_dropping_leaves_nothing_behind(world):
    make.ask(world.app, "log how much water I drink")
    world.planned()
    world.tap("private")
    world.written()
    repo = Path(world.build()["repo"])
    world.tap("drop")
    assert not repo.exists() and not addons.installed(world.app.paths) and world.build()["status"] == "dropped"


def test_the_ai_can_only_ask_for_a_plan(world):
    t = next(t for t in world.app.modules["selfbuild"].agent_tools())
    t.run({"what": "log how much water I drink"})
    assert world.build()["status"] == "planning" and not addons.installed(world.app.paths)
    assert "no plugin" in t.run({"what": "count coffee too", "plugin": "coffee"})
    assert tap.BUTTONS["bld"] == "addon.install" and tap.GUARDED["repo.publish"].ways == ("button",)


def test_the_dashboard_asks_and_taps(world):
    from kurooto.web.api import Api

    api = Api(world.app)
    assert api.post("builds/ask", {"what": "log how much water I drink"})[1]["ok"]
    world.planned()
    row = api.get("builds", {})[1]["builds"][0]
    assert row["status"] == "card" and row["buttons"][0] == ("Build it", "private")
    assert not row["text"].startswith("Water log") and "a repository on this computer" in row["text"]
    world.who = {"login": "sam", "email": "x"}
    store.change(world.app, row["id"], public=True)
    row = api.get("builds", {})[1]["builds"][0]
    assert row["buttons"][0] == ("Build it (public)", "public") and "on your GitHub (sam)" in row["text"]
    api.post("builds/act", {"id": row["id"], "act": "private"})
    assert world.build()["status"] == "building"
    world.app.disable("selfbuild")
    assert api.get("builds", {})[1]["builds"] == [] and not api.post("builds/ask", {"what": "x" * 9})[1]["ok"]


@pytest.mark.skipif(not tryout.available(), reason="no sandbox here")
def test_the_example_works_in_the_real_sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    app = App()
    try:
        got = tryout.run(app, EXAMPLE, "/water 2")
    finally:
        app.close()
    assert got["ran"], got
    assert got["errors"] == [] and got["tests"]["ok"] and got["tests"]["n"] == 4, got
    assert "2 of 8" in got["reply"]
