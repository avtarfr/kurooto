"""tools/settings_guide/names.toml: the plain name and control of every setting and box, for the dashboard's Settings
page. tools/gen_settings_guide.py checks it (check_names) and puts it into the page's data."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def gen():
    spec = importlib.util.spec_from_file_location("gen_settings_guide", ROOT / "tools" / "gen_settings_guide.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def data():
    js = (ROOT / "src" / "kurooto" / "web" / "static" / "settings-guide.js").read_text(encoding="utf-8")
    return json.loads(js.split("window.KUROOTO_SETTINGS_GUIDE = ", 1)[1])


def said(gen, names, defaults, boxes=(), choices=()):
    return "\n".join(gen.check_names(names, defaults, set(boxes), dict.fromkeys(choices)))


def test_the_names_pass_their_own_rules(gen):
    _, entries, problems = gen.build()
    assert not problems, problems
    assert all(e["name"] for e in entries.values())


def test_the_page_gets_every_name_and_control(gen, data):
    _, entries, _ = gen.build()
    assert set(data["settings"]) == set(entries)
    assert all(e.get("name") for e in data["settings"].values())
    assert data["parents"] and all(p.get("name") for p in data["parents"].values())
    s = data["settings"]
    assert s["notify.desktop_kinds"]["many"] is True
    assert ["deadline", "Deadlines"] in s["notify.desktop_kinds"]["options"]
    assert s["availability.night.from"]["input"] == "time"
    assert s["availability.absence_days"]["unit"] == "days"
    assert "options" not in s["look.board"]  # core/choices.py lists it
    table = (ROOT / "docs" / "SETTINGS_GUIDE.md").read_text(encoding="utf-8")
    assert "| What pops up |" in table


def test_a_missing_or_unknown_name_fails(gen):
    assert "a.b has no name" in said(gen, {}, {"a.b": 1})
    assert "a.box has no name" in said(gen, {}, {"a.box.c": 1}, ["a.box"])
    assert "isn't a setting" in said(gen, {"a.gone": {"name": "Gone now"}}, {})
    assert "fields names don't know" in said(gen, {"a.b": {"name": "Two words", "label": "x"}}, {"a.b": 1})


@pytest.mark.parametrize(
    ("key", "name", "why"),
    [
        ("notify.desktop_kinds", "Desktop kinds", "key spelled out"),
        ("notify.desktop_kinds", "Notify desktop kinds", "key spelled out"),
        ("app.floatingBar", "Floating bar", "key spelled out"),
        ("a.b", "Considerably overlengthy descriptive names", "over 40 characters"),
        ("a.b", "Word", "2 to 5 words"),
        ("a.b", "one two three four five six", "2 to 5 words"),
        ("a.b", "Ends in a dot.", "sentence case"),
        ("a.b", "lower case start", "sentence case"),
        ("a.b", "Enable the thing", "Enable"),
    ],
)
def test_a_poor_name_fails(gen, key, name, why):
    assert why in said(gen, {key: {"name": name}}, {key: 1})


def test_names_are_unique_among_neighbours(gen):
    two = {"a.one": {"name": "Same name"}, "a.two": {"name": "Same Name"}}
    assert "has the same name" in said(gen, two, {"a.one": 1, "a.two": 1})
    apart = {"a.one": {"name": "Same name"}, "b.one": {"name": "Same name"}}
    assert not said(gen, apart, {"a.one": 1, "b.one": 1})
    boxed = {"a.x": {"name": "First box"}, "a.y": {"name": "Other box"}}
    boxed |= {"a.x.from": {"name": "Starts at"}, "a.y.from": {"name": "Starts at"}}
    assert not said(gen, boxed, {"a.x.from": "", "a.y.from": ""}, ["a.x", "a.y"])


@pytest.mark.parametrize(
    ("extra", "default", "why"),
    [
        ({"options": [["x", "X"]]}, "y", "isn't among the options"),
        ({"options": [["x", "X"]], "many": True}, ["x", "y"], "isn't among the options"),
        ({"options": [["x", "X"]]}, ["x"], "many = true"),
        ({"options": [["x", "X"]], "many": True}, "x", "many = true"),
        ({"options": [[1, "One"]]}, "1", "not of the setting's type"),
        ({"options": [["x", "X"]]}, True, "takes no options"),
        ({"options": [["x"]]}, "x", "[[value, label], ...]"),
        ({"many": True}, [], "many goes with options"),
        ({"unit": "days"}, "", "unit is the words after a number"),
        ({"input": "clock"}, "", "input is one of"),
        ({"input": "time"}, 5, "takes no input"),
        ({"input": "time"}, "daily 08:00", "isn't a time"),
    ],
)
def test_a_wrong_control_fails(gen, extra, default, why):
    assert why in said(gen, {"a.b": {"name": "Some name", **extra}}, {"a.b": default})


def test_choices_stay_in_one_place(gen):
    names = {"a.b": {"name": "Some name", "options": [["x", "X"]]}}
    assert "leave them out" in said(gen, names, {"a.b": "x"}, choices=["a.b"])


def test_a_box_takes_a_name_only(gen):
    names = {"a.x": {"name": "A box", "unit": "days"}, "a.x.y": {"name": "In it"}}
    assert "takes a name only" in said(gen, names, {"a.x.y": 1}, ["a.x"])


def test_the_options_match_what_the_code_accepts(gen):
    """Lists written out in names.toml that the code keeps too: a value added there must be offered here."""
    from kurooto.core import hardware, palette
    from kurooto.core.prereqs import Prereqs
    from kurooto.core.sources import SOURCES
    from kurooto.modules import face, gbrain, integrate
    from kurooto.modules.terminal.plan import TABS

    names = gen.load_names()

    def offered(key):
        return {v for v, _label in names[key]["options"]}

    assert offered("look.palette") == set(palette.NAMES)
    assert offered("hardware.force_profile") == {"", *hardware.PROFILES}
    manifest = Prereqs(ROOT / "nowhere", ROOT / "nowhere").items
    assert offered("hardware.extra_prereqs") == set(manifest)
    assert offered("sources.prefer") == set(SOURCES)
    assert offered("integrate.sources") == set(integrate.SOURCES)
    assert offered("face.greet.say") == set(face.SAY_PARTS)
    assert offered("gbrain.upkeep_steps") == set(gbrain.PHASES)
    assert offered("terminal.tabs") == set(TABS)
