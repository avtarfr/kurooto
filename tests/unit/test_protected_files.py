"""(0.10.7) Kurooto may add to itself, never loosen its own rules: every file that enforces a permission is in
mind/stops.py PROTECTED, and a new file can't be forgotten. Adding a file to core/, web/, update/ or providers/ fails
test_every_file_is_sorted until it's listed in one of the two places:

- PROTECTED, when it decides what the AI, an add-on, a program or a caller may do, reach, read or install;
- FREE below, when it doesn't."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from kurooto.core import proposals
from kurooto.mind import stops

SRC = Path(__file__).parents[2] / "src" / "kurooto"
FREE = {
    "core": (
        "__init__ aboutyou actions agent_export assembler autostart availability brainview calm checkpoints "
        "children choices clock commands compact conceptgraph config coursepdf dateoffers desktop dress dupes "
        "endsession evals events finder fixme gists graphmerge graphwrite hardware health health_checks "
        "helper here hubs idle images inboxreader inchat infer inhibit integrate_ai jobs keep layout leave ledger "
        "lock loops meetings memorypage nearby nightread notedupes notesfit notify notinterested opener "
        "palette pathfix paths pdfread persona plans policy power prereqs presence profile projectspace "
        "promptlib quota readbudget repair repoproject rerank reserve retention rhythm rightnow runall "
        "scheduler segment session_env selfdoc setupsteps shortcuts sorting sources space state studyedit studyflow "
        "studypack syncall syscolors themes threads tuning turnon upgrade vitals waiting walkthrough "
        "websearch zones"
    ).split(),
    "web": ("__init__ api chat_api live projects_api tryit").split(),
    "providers": ("__init__ base claude_accounts context effort fallback openai_compat").split(),
}

# what an enforcing file looks like: found in a FREE file, it needs a reason in KNOWN
MARKS = re.compile(
    r"addaudithook|--allowedTools|--permission-|\bbwrap\b|compare_digest|Ed25519|^GUARDED\b|def (?:read|write)_roots",
    re.M,
)
KNOWN = {
    "core/images.py": "runs its picture program in coderun's sandbox",
    "core/jobs.py": "passes on what permit.py and places.py decide",
    "core/profile.py": "checks that its own sealed copy wasn't changed; it allows nothing",
    "web/chat_api.py": "its requests come through server.py's door",
}


def files():
    for d in ("core", "web", "update", "providers"):
        for f in sorted((SRC / d).glob("*.py")):
            yield d, f


def test_every_file_is_sorted():
    unsorted, both = [], []
    for d, f in files():
        hit = bool(stops.protected_hits([f"src/kurooto/{d}/{f.name}"]))
        if hit and f.stem in FREE.get(d, ()):
            both.append(f"{d}/{f.name}")
        if not hit and f.stem not in FREE.get(d, ()):
            unsorted.append(f"{d}/{f.name}")
    assert not unsorted, f"new files: list each in stops.PROTECTED (it enforces a permission) or FREE here: {unsorted}"
    assert not both, both


def test_a_free_file_enforces_nothing():
    odd = []
    for d, f in files():
        if f.stem in FREE.get(d, ()) and f"{d}/{f.name}" not in KNOWN and MARKS.search(f.read_text("utf-8")):
            odd.append(f"{d}/{f.name}")
    assert not odd, f"these look like they enforce something: protect them, or say in KNOWN why not: {odd}"


def test_every_named_file_exists():
    root = SRC.parents[1]
    for g in stops.PROTECTED:
        base = root / "src" if g.startswith("kurooto/") else root
        assert list(base.glob(g)), f"{g} is protected but isn't there (renamed?)"


@pytest.mark.parametrize(
    "path",
    [
        "src/kurooto/core/permit.py",
        "src/kurooto/core/proposals.py",
        "src/kurooto/core/addons.py",
        "src/kurooto/core/fence.py",
        "src/kurooto/core/hooks.py",
        "src/kurooto/core/egress.py",
        "src/kurooto/update/signing.py",
        "src/kurooto/data/worker/src/index.js",
        "src/kurooto/core/../core/permit.py",
        "src/kurooto/Core/Permit.py",
        r"src\kurooto\core\permit.py",
    ],
)
def test_a_change_to_one_is_refused(path):
    assert proposals.protected("/srv/kurooto", ["README.md", path]) == [path]


def test_a_project_of_yours_isnt_held():
    mine = ["src/app/core/permit.py", "core/egress.py", "update/main.py", "tests/unit/test_things.py"]
    assert proposals.protected("/srv/thesis", mine) == []
