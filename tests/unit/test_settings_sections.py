"""Every settings section can be changed somewhere (0.10.4, a fix: 0.10.3's code, mcp, hooks and images sections
couldn't be changed from Settings): a section is a feature's own (changed while it's on), editable on the dashboard
(web/api.py EDITABLE), or one of the few set elsewhere on purpose (their own pages and commands)."""

from __future__ import annotations

from kurooto.core import config
from kurooto.web.api import Api

ELSEWHERE = {  # set by their own pages, commands or setup, not the Settings page
    "autostart", "keep", "meetings", "memory", "modules", "notinterested", "persona", "phone", "presence", "privacy",
    "proposals", "repo_projects", "runall", "studypack", "tools",
}  # fmt: skip


def test_every_section_is_a_features_editable_or_set_elsewhere_on_purpose(env):
    left = set(config._DEFAULTS) - set(env.app.modules) - set(Api.EDITABLE)
    assert left == ELSEWHERE, f"decide where these are changed: {sorted(left - ELSEWHERE)}"


def test_the_0103_sections_can_be_set(env):
    api = Api(env.app)
    for key, value in (("code.on", True), ("code.python", "/usr/bin/python3"), ("mcp.on", False),
                       ("hooks.on", False), ("images.on", True)):  # fmt: skip
        assert api.post("settings", {"key": key, "value": value}) == (200, {"ok": True}), key
        assert env.app.settings.get(key) == value
