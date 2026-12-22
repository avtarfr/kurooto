"""Every settings section can be changed somewhere (0.10.4, a fix: 0.10.3's code, mcp, hooks and images sections
couldn't be changed from Settings): a section is a feature's own (changed while it's on), editable on the dashboard
(web/api.py EDITABLE), or one of the few set elsewhere on purpose (their own pages and commands)."""

from __future__ import annotations

import importlib
import pkgutil
import re
from pathlib import Path

import kurooto
from kurooto.core import config
from kurooto.web.api import Api

ELSEWHERE = {  # set by their own pages, commands or setup, not the Settings page
    "autostart", "keep", "meetings", "memory", "modules", "notinterested", "persona", "phone", "presence", "privacy",
    "proposals", "repo_projects", "runall", "studypack", "tools",
}  # fmt: skip


def ours() -> set[str]:
    """Every section Kurooto's own code registers, with every module imported first: what other tests happened to
    import (or register for themselves) no longer decides what's checked."""
    for m in pkgutil.walk_packages(kurooto.__path__, "kurooto."):
        if not m.name.endswith("__main__"):
            importlib.import_module(m.name)
    src = "\n".join(p.read_text(encoding="utf-8") for p in Path(kurooto.__file__).parent.rglob("*.py")
                    if "plugin-example" not in p.parts)  # fmt: skip
    named = set(re.findall(r'register_defaults\(\s*"([a-z_]+)"', src))
    return {s for s in config._DEFAULTS if s in named}


def test_every_section_is_a_features_editable_or_set_elsewhere_on_purpose(env):
    left = ours() - set(env.app.modules) - set(Api.EDITABLE)
    assert left == ELSEWHERE, f"decide where these are changed: {sorted(left - ELSEWHERE)}"


def test_the_0103_sections_can_be_set(env):
    api = Api(env.app)
    for key, value in (("code.on", True), ("code.python", "/usr/bin/python3"), ("mcp.on", False),
                       ("hooks.on", False), ("images.on", True)):  # fmt: skip
        assert api.post("settings", {"key": key, "value": value}) == (200, {"ok": True}), key
        assert env.app.settings.get(key) == value
