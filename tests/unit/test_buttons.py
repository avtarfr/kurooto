"""Every button Kurooto sends has a handler, so tapping one on an old message after a restart does something (a
feature that's off says so). Buttons are ("Label", "<prefix>:<ref>:<action>"); App.callback routes the prefix."""

import re
from pathlib import Path

import kurooto

SRC = Path(kurooto.__file__).parent
# routed by App.callback itself
CORE = {
    "calm",
    "upd",
    "ask",
    "health",
    "fixme",
    "job",
    "inf",
    "ton",
    "keep",
    "fgt",
    "rhy",
    "rpr",
    "thr",
    "mtg",
    "mnd",
    "mgt",
    "mmd",
    "aut",
}
CORE |= {"lh", "dof"}  # the offline helper's question; dates offered with a button (core/dateoffers.py)
CORE |= {"oad"}  # an official add-on's Add / Update and the answer to its card (core/official.py)
CORE |= {"rpo"}  # Set it up / Not now under "set up my project from <repository>" (core/repoproject.py)
CORE |= {"uni"}  # Remove… under /installed: asks Remove / Keep (core/uninstall.py)
CORE |= {"prop"}  # Apply / Change / Discard / Undo under a proposal (core/proposals.py)
CORE |= {"tdy"}  # Undo under /tidied (core/tidy.py)
CORE |= {"sub"}  # (0.12.1) Go / Cancel / Stop under sub-agents (arena/team.py)
CORE |= {"lop"}  # (0.10.4) Go / Edit / Cancel / Continue under a loop (core/loops.py)
CORE |= {"pln"}  # (0.10.3) Go / Cancel / Continue under a plan (core/plans.py)
CORE |= {"prj"}  # Undo / Forget under a project's memory line, Remove it / Keep it (core/projectspace.py)
CORE |= {"fce"}  # Forget / Delete my face data / Keep it (modules/face: a core button, the feature may be off by then)
NOT_BUTTONS = {
    "model",  # voice/parts.py: part keys ("model:vad"), not buttons
    "attention",  # scorekeeper table keys and the senses' daily total keys, not buttons
    "h",  # the imported past's keys in the history table (h:<batch>:<n>)
    "commits",
    "saves",
    "min",
    "project",
    "lab",
    "http",
    "https",
    "ws",
    "wss",
    "a",
    "book",
    "quick",
    "bigger",
    "calls",
    "notes_sync",
    "calendar",
    "google",
    "classroom_notes",
    "mail_digest",
    "research",
    "read",
    "answer",
    "cal",
    "forecast",
    "score",
    "cur",
    "harness",
    "s",
    "x",
    "promise",  # mind/status.py: the uneasy item's id ("promise:<id>"), not a button
    "proposal",  # mind/console.py: a decision's action ("proposal:lab"), not a button
}  # fmt: skip  (scheduler keys, log text, XML; Brain's score.db keys: read:<day>, answer:<day>, ...)


def test_every_button_prefix_has_a_handler(env):
    handlers = set(CORE)
    for m in env.app.modules.values():
        handlers |= set(m.callbacks())
    used: dict[str, set[str]] = {}
    for f in SRC.rglob("*.py"):
        for m in re.finditer(r'\(\s*"[^"\n]{1,40}"\s*,\s*f?"([a-z_]+):', f.read_text(encoding="utf-8")):
            used.setdefault(m[1], set()).add(f.name)
    missing = {p: sorted(fs) for p, fs in used.items() if p not in handlers | NOT_BUTTONS}
    assert not missing, f"buttons with no handler: {missing}"


def test_no_feature_uses_a_core_buttons_prefix_or_a_core_command(env):
    """App.callback and the core commands answer first, so a feature's own would never be reached (0.13.0: a thread's
    Start went to "what you're in the middle of")."""
    from kurooto.core import commands

    core = {c for names, _ in commands.CORE for c in names}
    seen: dict[str, str] = {}
    for m in env.app.modules.values():
        for p in m.callbacks():
            assert p not in CORE, f"{m.id}: {p} is a core button"
            assert seen.setdefault(p, m.id) == m.id, f"{p}: {seen[p]} and {m.id}"
        clash = ({c.name for c in m.commands()} & core) - {"notes"}  # /notes pdf is the core's, the rest gbrain's
        assert not clash, f"{m.id}: {clash} are core commands"


def test_a_button_from_a_feature_thats_off_says_so(env):
    assert env.app.callback("dl:d123:done") == "that button is from a feature that's off now"
