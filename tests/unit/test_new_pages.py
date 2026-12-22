"""The Features, Plugins and Settings pages of static/pages.js (0.10.9): every feature has its place and says where its
data goes, everything a tooltip needs is there, a setting knows its default, and Reset puts it back."""

from __future__ import annotations

import json
import re
from pathlib import Path

import kurooto
from kurooto.core import config
from kurooto.web import server  # noqa: F401 (registers the look.* defaults)
from kurooto.web.api import Api

STATIC = Path(kurooto.__file__).parent / "web" / "static"
JS = (STATIC / "pages.js").read_text(encoding="utf-8")
ELSEWHERE = {"overlay"}  # your own plugins folder: a switch on the Plugins page, not a row on Features


def block(name: str, end: str) -> str:
    return JS.split(f"const {name} = ", 1)[1].split(end, 1)[0]


def purposes() -> list[str]:
    return [
        i for ids in re.findall(r'", \[([^\]]*)\]\]', block("PURPOSE", "\n  ];")) for i in re.findall(r'"(\w+)"', ids)
    ]


def goes() -> set[str]:
    return set(re.findall(r'(\w+): "', block("GOES", "\n  };")))


def guide() -> dict:
    text = (STATIC / "settings-guide.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{") : text.rindex("}") + 1])


def test_every_feature_has_one_place(env):
    ids = purposes()
    assert len(ids) == len(set(ids)), "a feature is listed twice"
    missing = set(env.app.modules) - set(ids) - ELSEWHERE
    assert not missing, f"add these to PURPOSE in static/pages.js: {sorted(missing)}"
    assert not set(ids) - set(env.app.modules), "PURPOSE names a feature that doesn't exist"


def test_a_feature_never_says_stays_here_without_reason(env):
    """The row says "See details" for a feature GOES doesn't know, unless its own privacy line says it stays."""
    known = goes()
    for i, m in env.app.modules.items():
        assert m.title and m.description and m.privacy, (
            f"{i}: its tooltip needs a title, a description and a privacy line"
        )
        stays = re.match(r"(stays|runs entirely|runs on this)", m.privacy, re.I)
        assert i in known or stays, f"add {i} to GOES in static/pages.js: {m.privacy}"
    assert not known - set(env.app.modules), "GOES names a feature that doesn't exist"


def test_every_setting_shown_has_a_whole_tooltip(env):
    g, shown = guide(), block("SHOWN", "\n  };")
    for s in Api(env.app)._settings()["sections"]:
        if s["section"] in ("quick_ask", "claude_accounts"):  # something to read, not a setting: pages.js SHOWN
            line = re.search(rf"^    {s['section']}: (.*)$", shown, re.M).group(1)
            assert all(f'{p}: "' in line for p in ("values", "default", "when", "cost", "needs"))
            continue
        for key in s["values"]:
            full = f"{s['section']}.{key}"
            e = g["settings"].get(full)
            if e is None:  # a group of settings: its own line, and an entry for each inside it
                p = g["parents"].get(full)
                assert p and p["tip"] and p["children"], f"{full} has no tooltip"
                continue
            for part in ("tip", "values", "default", "when", "cost", "needs"):
                assert str(e.get(part) or "").strip(), f"{full}: its tooltip has no '{part}'"


def test_what_needs_a_format_says_it(env):
    """Times, dates, schedules, numbers, lists and JSON: "Format" says how to write one."""
    g = guide()["settings"]
    for s in Api(env.app)._settings()["sections"]:
        picks = s.get("choices") or {}
        for key, v in s["values"].items():
            full = f"{s['section']}.{key}"
            e = g.get(full)
            if (
                e is None
                or isinstance(v, bool)
                or key in picks
                or e.get("options")
                or e["values"].startswith("One of:")
            ):
                continue
            shaped = isinstance(v, (int, float, list, dict)) or re.match(r"(\d\d:\d\d|daily |weekly |every )", str(v))
            assert e.get("format") or not shaped, f"{full} doesn't say its format"
            assert e["values"] not in ("Text.", "A number.", "A whole number."), f"{full}: say what it takes"
    assert g["availability.night.from"]["format"] == "`HH:MM`, 24-hour, such as `23:30`."
    assert g["quiz.links_per_day"]["values"] == "0 to 5."


def test_the_lists_order_is_a_setting(env):
    api = Api(env.app)
    look = next(s for s in api._settings()["sections"] if s["section"] == "look")
    assert look["values"]["sort"] == "az" and [c for c, _ in look["choices"]["sort"]] == ["az", "topic"]
    assert api.post("settings", {"key": "look.sort", "value": "topic"})[0] == 200


def test_sections_carry_their_defaults_and_reset_puts_one_back(env):
    api = Api(env.app)
    look = next(s for s in api._settings()["sections"] if s["section"] == "look")
    assert look["defaults"]["new_pages"] is True and set(look["defaults"]) <= set(look["values"])
    assert api.post("settings", {"key": "look.new_pages", "value": False})[0] == 200
    look = next(s for s in api._settings()["sections"] if s["section"] == "look")
    assert look["values"]["new_pages"] is False and look["defaults"]["new_pages"] is True
    assert api.post("settings", {"key": "look.new_pages", "reset": True}) == (200, {"ok": True, "value": True})
    assert "new_pages" not in env.app.settings.user().get("look", {})


def test_reset_only_touches_what_can_be_changed_here(env):
    api = Api(env.app)
    for key in ("", "look", "nosuch.thing", "privacy.x"):
        assert api.post("settings", {"key": key, "reset": True})[0] == 400, key


def test_defaults_are_a_copy():
    config.defaults("look")["palette"] = "changed"
    assert config.defaults("look")["palette"] != "changed"


def test_the_pages_are_loaded_before_the_dashboard():
    html = (STATIC / "home.html").read_text(encoding="utf-8")
    assert html.index("/static/pages.js") < html.index("/static/home.js") and "/static/pages.css" in html
