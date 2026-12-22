"""Copies among your notes (0.8.0): the garden's pass over all of them, and the questions both it and the notes sorter
ask.

The garden (core/graphmerge.py) already asks about concept notes that look like one concept (by name, alias or
meaning). This is the
text side, over *all* your notes, old ones too (every night it compares everything, a few pairs asked at a time): two
notes that say
the same thing (exact) or nearly the same (near, core/dupes.py). No AI.

    scan(app)              the copy pairs not asked about yet, exact first: [Pair]
    ask(app, pairs)        one question per pair: Keep both / Merge / Add nothing, with Undo after a merge
    merge(app, pid)        exact copy: the second note gets a redirect line at the top and keeps its text; near copy:
    the lines the
                           second has that the first doesn't go into the first under "Merged from [[...]]", and the
                           second gets the
                           redirect line. Nothing is deleted; each file's before-copy is kept for Undo.
    undo(app, pid)         both files back as they were (a file you changed since stays as it is, and it says so)
    incoming(app, rel, text)   for the sorter: the notes already in your folders that a note in the scratch folder
    copies

Nothing here moves or deletes anything. With tidy.by_itself on (the default since 0.10.7) nothing is asked either:
settle() decides each pair and lists it (/tidied, with Undo), and a note you wrote is never merged or edited. With it
off, merging takes your tap. State: `<state>/notedupes.json`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import dupes, notesfit, tidy
from kurooto.core.clock import now
from kurooto.core.sources import split_front
from kurooto.core.state import jload, jsave
from kurooto.core.tools import write_note_file

if TYPE_CHECKING:
    from kurooto.app import App

FILE = "notedupes.json"
READ_MAX = 300_000  # characters read of one note
NOTES_MAX = 20_000
REASK_DAYS = 14
DONE = ("keep", "merge")
SETTLED = ("noted",)  # (0.10.7, tidy.by_itself) left as they are for good; "linked" comes back after tidy.RETRY_DAYS
REDIRECT = "<!-- kurooto:merged-into [[{to}]] -->"
WHY = {"exact": "the same words", "near": "almost the same words ({pct}% alike)"}


def _load(app: App) -> dict:
    d = jload(app.paths.state / FILE, {}) or {}
    d.setdefault("pairs", {})
    d.setdefault("sorter", {})
    return d


def _save(app: App, d: dict) -> None:
    jsave(app.paths.state / FILE, d)


def pid_of(a: str, b: str) -> str:
    return "n" + hashlib.sha1("|".join(sorted((a, b))).encode(), usedforsecurity=False).hexdigest()[:8]  # noqa: S324


def skip_dirs(app: App) -> set[str]:
    from kurooto.core import sorting

    return (
        set(notesfit.SKIP)
        | {"about-me", "prompts", "skills", "journal", "dailies", "Daily Notes"}
        | {sorting.scratch_rel(app).split("/")[0]}
    )


def notes(app: App, limit: int = NOTES_MAX) -> dict[str, str]:
    """Every note of yours (relative path -> text), except Kurooto's own folders and the scratch folder."""
    root = Path(app.workspace)
    if not root.is_dir():
        return {}
    rels, _dirs, _cut = notesfit.walk(root, limit)
    skip = skip_dirs(app)
    out = {}
    for rel in rels:
        if rel.split("/")[0] in skip or not rel.lower().endswith(".md"):
            continue
        text = notesfit._read(root / rel, READ_MAX)  # noqa: SLF001
        if text is not None:
            out[rel] = text
    return out


def redirected(text: str) -> bool:
    return "kurooto:merged-into" in text


def scan(app: App, per_day: int | None = None, again: bool = False) -> list[dupes.Pair]:
    """The copy pairs that haven't been asked or answered (or were asked more than REASK_DAYS ago), exact first."""
    st = _load(app)
    today = now().date()
    skip = set()
    itself = tidy.by_itself(app)
    for rec in st["pairs"].values():
        key = "|".join(sorted((rec["a"], rec["b"])))
        state = rec.get("state")
        if state in (*DONE, *SETTLED, "skip"):
            skip.add(key)
        elif state == "linked" and str(rec.get("until") or "9") > today.isoformat():
            skip.add(key)
        elif itself and state in ("open", "queued", "asking"):  # settle() takes these from the state itself
            skip.add(key)
        elif not again and rec.get("asked"):
            try:
                if (today - dt.date.fromisoformat(rec["asked"])).days < REASK_DAYS:
                    skip.add(key)
            except ValueError:
                pass
    all_notes = {r: t for r, t in notes(app).items() if not redirected(t)}
    pairs = [p for p in dupes.scan(all_notes) if p.key not in skip]
    most = per_day if per_day is not None else int(app.settings.get("integrate.duplicates_per_day") or 3)
    return pairs[: max(1, most)]


def _first(a: str, b: str) -> tuple[str, str]:
    """Which note keeps (the older name by path order is arbitrary; prefer the shorter path, then the one that sorts
    first)."""
    return (a, b) if (len(a), a) <= (len(b), b) else (b, a)


def ask(app: App, pairs: list[dupes.Pair]) -> tuple[str, list]:
    """The question and its buttons; the pairs are recorded as asked."""
    st = _load(app)
    lines, buttons = ["Notes that look like copies of each other:"], []
    for i, p in enumerate(pairs, 1):
        keep, other = _first(p.a, p.b)
        pid = pid_of(p.a, p.b)
        st["pairs"][pid] = {
            "a": keep,
            "b": other,
            "kind": p.kind,
            "score": p.score,
            "asked": now().date().isoformat(),
            "state": "open",
        }
        why = WHY[p.kind].format(pct=round(p.score * 100))
        lines.append(f"{i}. {keep} and {other}: {why}.")
        buttons.append([(f"{i} Merge", f"ndup:{pid}:merge"), (f"{i} Keep both", f"ndup:{pid}:keep")])
    _save(app, st)
    lines.append(
        "Merge keeps the first and points the second at it; nothing is deleted, and Undo puts both back. "
        "Keep both: never asked again."
    )
    return "\n".join(lines), buttons


def _unique_lines(keep_text: str, other_text: str) -> list[str]:
    have = {" ".join(dupes.WORD.findall(x.lower())) for x in keep_text.splitlines()}
    out = []
    for ln in other_text.splitlines():
        key = " ".join(dupes.WORD.findall(ln.lower()))
        if key and key not in have and not ln.startswith(("---", "<!--")):
            out.append(ln)
            have.add(key)
    return out


def merge_texts(keep_rel: str, keep_text: str, other_rel: str, other_text: str, kind: str) -> tuple[str, str]:
    """(the kept note's new text, the other note's new text)."""
    stem = Path(other_rel).with_suffix("").as_posix()
    new_keep = keep_text
    front, body = split_front(other_text)
    head = other_text[: len(other_text) - len(body)] if front else ""  # its header stays first, or it isn't one
    if kind == "near":
        extra = _unique_lines(keep_text, body if front else other_text)
        if extra:
            new_keep = keep_text.rstrip("\n") + f"\n\n## Merged from [[{stem}]]\n\n" + "\n".join(extra) + "\n"
    redirect = REDIRECT.format(to=Path(keep_rel).with_suffix("").as_posix()) + "\n\n"
    return new_keep, head + redirect + (body if front else other_text)


def merge_pair(app: App, keep_rel: str, other_rel: str, kind: str) -> tuple[bool, dict | str]:
    """Merge `other_rel` into `keep_rel`. (True, {rel: [before, after]}) for Undo, or (False, why)."""
    root = Path(app.workspace)
    ka, kb = root / keep_rel, root / other_rel
    ta, tb = notesfit._read(ka), notesfit._read(kb)  # noqa: SLF001
    if ta is None or tb is None:
        return False, "one of those notes is gone"
    if redirected(ta) or redirected(tb):
        return False, "one of them is merged already"
    na, nb = merge_texts(keep_rel, ta, other_rel, tb, kind)
    write_note_file(ka, na)
    write_note_file(kb, nb)
    return True, {keep_rel: [ta, na], other_rel: [tb, nb]}


def restore(app: App, before: dict) -> list[str]:
    """Put the files back as they were; the ones you changed since stay as they are (their paths are returned)."""
    root, changed = Path(app.workspace), []
    for rel, (old, new) in before.items():
        if notesfit._read(root / rel) == new:  # noqa: SLF001
            write_note_file(root / rel, old)
        else:
            changed.append(rel)
    return changed


# ------------------------------------------------------------------------------- sorting out by itself (0.10.7)
def settle(app: App) -> dict:
    """tidy.by_itself: copies among your notes, those asked about before too, decided without asking and listed
    (core/tidy.py). Two notes Kurooto wrote: the same words merge through merge_pair (at most
    integrate.duplicates_per_day a day), almost the same go to your AI. A note you wrote is never merged or edited:
    Kurooto's note, if there is one, links to it; two of yours are only listed. Nothing is deleted."""
    out = {"merged": 0, "linked": 0, "recorded": 0}
    for pid, rec in list(_load(app)["pairs"].items()):
        if rec.get("state") == "asking" and tidy.lost(app, rec):
            answer(app, pid, "error", out=out)
    st = _load(app)
    waiting = [
        dupes.Pair(r["a"], r["b"], r.get("kind") or "near", r.get("score") or 0)
        for r in st["pairs"].values()
        if r.get("state") in ("open", "queued")
    ]
    graph = _graph_pairs(app)  # concept notes the graph has settled, or waits for, are its own
    new = [p for p in scan(app) if p.key not in graph]
    for p in [*waiting, *new]:
        a, b = (p.a, p.b) if p in waiting else _first(p.a, p.b)
        _decide(app, a, b, p.kind, p.score, out)
    if any(out.values()):
        app.events.emit("tidy_pass", **out)
    return out


def _graph_pairs(app: App) -> set[str]:
    ig = app.modules.get("integrate")
    if ig is None:
        return set()
    pairs = (ig.load("dupes.json", {}) or {}).get("pairs") or {}
    return {"|".join(sorted((f"{r['a']}.md", f"{r['b']}.md"))) for r in pairs.values()}


def _texts(app: App, a: str, b: str) -> tuple[str, str] | None:
    root = Path(app.workspace)
    ta, tb = notesfit._read(root / a), notesfit._read(root / b)  # noqa: SLF001
    if ta is None or tb is None or redirected(ta) or redirected(tb):
        return None
    return ta, tb


def _private(app: App, a: str, b: str) -> bool:
    root = Path(app.workspace)
    got = _texts(app, a, b)
    return got is None or not all(tidy.may_ask_ai(app, root / r, t) for r, t in zip((a, b), got, strict=True))


def _put(app: App, pid: str, rec: dict) -> None:
    st = _load(app)
    st["pairs"][pid] = rec
    _save(app, st)


def _decide(app: App, a: str, b: str, kind: str, score: float, out: dict) -> None:
    pid = pid_of(a, b)
    old = _load(app)["pairs"].get(pid) or {}
    rec = {"a": a, "b": b, "kind": kind, "score": score}
    if old.get("state") == "asking":
        return
    if _texts(app, a, b) is None:  # one is gone, or merged since
        _put(app, pid, {**rec, "state": "skip"})
        return
    mine = [r for r in (a, b) if _kurootos(app, r)]
    if len(mine) < 2:
        _leave(app, pid, rec, mine, out)
    elif kind == "exact" or old.get("answer") == "same":
        _same(app, pid, rec, out)
    elif _private(app, a, b):
        _both(app, pid, rec, "one is marked private, so your AI wasn't asked", out)
    else:
        _put(app, pid, {**rec, "state": "queued"})


def _kurootos(app: App, rel: str) -> bool:
    from kurooto.core.graphmerge import kurootos

    return kurootos(Path(app.workspace) / rel)


def _why(rec: dict) -> str:
    return WHY[rec["kind"]].format(pct=round(rec["score"] * 100))


def _row(app: App, pid: str, rec: dict, what: str, why: str, undo: bool, private: bool | None = None) -> None:
    private = _private(app, rec["a"], rec["b"]) if private is None else private
    tidy.record(app, what, [rec["a"], rec["b"]], why, {"kind": "copy", "pid": pid} if undo else None, private=private)


def _same(app: App, pid: str, rec: dict, out: dict) -> None:
    """Both Kurooto's and saying one thing: merged, within the day's cap."""
    today = now().date().isoformat()
    done = sum(
        1
        for r in _load(app)["pairs"].values()
        if r.get("auto") and r.get("state") == "merge" and str(r.get("at") or "").startswith(today)
    )
    if done >= max(1, int(app.settings.get("integrate.duplicates_per_day") or 3)):
        _put(app, pid, {**rec, "state": "queued", "answer": "same"})
        return
    private = _private(app, rec["a"], rec["b"])  # read before the merge changes the notes
    ok, got = merge_pair(app, rec["a"], rec["b"], rec["kind"])
    if not ok:
        _put(app, pid, {**rec, "state": "skip"})
        return
    _put(app, pid, {**rec, "state": "merge", "auto": True, "at": now().isoformat(timespec="seconds"), "before": got})
    _row(app, pid, rec, f"Merged {rec['b']} into {rec['a']}", f"two notes of mine with {_why(rec)}", True, private)
    out["merged"] += 1


def _both(app: App, pid: str, rec: dict, why: str, out: dict) -> None:
    """Both stay and link each other; looked at again after tidy.RETRY_DAYS."""
    root = Path(app.workspace)
    before = {}
    for rel, other in ((rec["a"], rec["b"]), (rec["b"], rec["a"])):
        target = Path(other).with_suffix("").as_posix()
        got = tidy.link(app, root / rel, target, "these may say the same thing; not sure")
        if got:
            before[rel] = got
    _put(app, pid, {**rec, "state": "linked", "until": tidy.retry_after(), "before": before})
    what = f"Kept both {rec['a']} and {rec['b']}" + (" and linked them" if before else "")
    _row(app, pid, rec, what, why, bool(before))
    out["linked" if before else "recorded"] += 1


def _leave(app: App, pid: str, rec: dict, mine: list, out: dict) -> None:
    """A note you wrote is in the pair: it isn't touched."""
    a, b = rec["a"], rec["b"]
    before = {}
    if mine:
        other = b if mine[0] == a else a
        target = Path(other).with_suffix("").as_posix()
        got = tidy.link(app, Path(app.workspace) / mine[0], target, "may say the same as your note")
        if got:
            before[mine[0]] = got
    _put(app, pid, {**rec, "state": "noted", "before": before})
    if before:
        what, why = f"{a} and {b} look alike: linked them from mine", f"you wrote one of them ({_why(rec)})"
    else:
        what = f"{a} and {b} are copies: left both as they are"
        why = f"{_why(rec)}; you wrote one or both, so they're yours to change"
    _row(app, pid, rec, what, why, bool(before))
    out["linked" if before else "recorded"] += 1


def queued(app: App) -> list[tuple[str, Path, Path]]:
    """The pairs waiting for your AI: (pid, note a, note b)."""
    if not app.settings.get("integrate.duplicates_all"):
        return []
    root = Path(app.workspace)
    return [
        (pid, root / r["a"], root / r["b"])
        for pid, r in _load(app)["pairs"].items()
        if r.get("state") == "queued" and r.get("answer") != "same"
    ]


def asking(app: App, pid: str, job: str) -> None:
    rec = _load(app)["pairs"].get(pid)
    if rec and rec.get("state") in ("queued", "asking"):
        _put(app, pid, {**rec, "state": "asking", "job": job, "asked_ai": tidy.today()})


def answer(app: App, pid: str, verdict: str, asked: bool = True, out: dict | None = None) -> None:
    """What your AI said of a pair (same | different | unsure | error | private)."""
    out = {"merged": 0, "linked": 0, "recorded": 0} if out is None else out
    old = _load(app)["pairs"].get(pid)
    if not old or old.get("state") != ("asking" if asked else "queued"):
        return  # you answered it, or it was settled, meanwhile
    rec = {k: old[k] for k in ("a", "b", "kind", "score") if k in old}
    if _texts(app, rec["a"], rec["b"]) is None:
        _put(app, pid, {**rec, "state": "skip"})
        return
    mine = [r for r in (rec["a"], rec["b"]) if _kurootos(app, r)]
    if len(mine) < 2:
        _leave(app, pid, rec, mine, out)
    elif verdict == "same":
        _same(app, pid, rec, out)
    elif verdict == "different":
        _put(app, pid, {**rec, "state": "keep", "at": now().isoformat(timespec="seconds")})
        _row(app, pid, rec, f"Kept both {rec['a']} and {rec['b']}", "your AI says they're different things", False)
        out["recorded"] += 1
    else:
        why = {
            "unsure": "your AI couldn't tell whether they're one thing",
            "private": "one is marked private, so your AI wasn't asked",
        }.get(verdict, "your AI didn't answer")
        _both(app, pid, rec, why, out)


def merge(app: App, pid: str) -> str:
    st = _load(app)
    rec = st["pairs"].get(pid)
    if rec is None:
        return "That question is gone."
    ok, got = merge_pair(app, rec["a"], rec["b"], rec["kind"])
    if not ok:
        return f"Not merged: {got}."
    rec.update(state="merge", at=now().isoformat(timespec="seconds"), before=got)
    _save(app, st)
    app.events.emit("notedupes_merged", kind=rec["kind"])
    return f"Merged: {rec['b']} now points at {rec['a']} and keeps its own text."


def keep(app: App, pid: str) -> str:
    st = _load(app)
    rec = st["pairs"].get(pid)
    if rec is None:
        return "That question is gone."
    rec.update(state="keep", at=now().isoformat(timespec="seconds"))
    _save(app, st)
    return "Kept both; that pair won't be asked about again."


def undo(app: App, pid: str) -> str:
    st = _load(app)
    rec = st["pairs"].get(pid)
    if rec is None or rec.get("state") not in ("merge", "linked", "noted") or not rec.get("before"):
        return "There's nothing to undo there."
    changed = restore(app, rec.get("before") or {})
    if not changed:
        rec.update(state="keep", undone=True)  # an undone merge: not asked again
        rec.pop("before", None)
    _save(app, st)
    return (
        "Put back."
        if not changed
        else f"Put back, except {', '.join(changed)}: you changed it since, so it stays as it is."
    )


def button(app: App, pid: str, act: str) -> str:
    state = (_load(app)["pairs"].get(pid) or {}).get("state")
    if act in ("merge", "keep") and state in ("linked", "noted"):
        return "Already sorted out: /tidied has it."
    if act == "merge":
        said = merge(app, pid)
    elif act == "keep":
        said = keep(app, pid)
    elif act == "undo":
        return undo(app, pid)
    else:
        return "There's no such button."
    if said.startswith("Merged"):
        app.notify(said, kind="result", buttons=[[("Undo", f"ndup:{pid}:undo")]], why="asked")
    return said[:190]


def night(app: App, payload: dict | None = None) -> str:
    """The nightly question: up to `integrate.duplicates_per_day` pairs (none if none, or one went today). With
    tidy.by_itself on nothing is asked: settle()."""
    if not app.settings.get("integrate.duplicates_all"):
        return ""
    if tidy.by_itself(app):
        settle(app)
        return ""
    st = _load(app)
    if st.get("sent") == now().date().isoformat():
        return ""
    pairs = scan(app)
    if not pairs:
        return ""
    text, buttons = ask(app, pairs)
    st = _load(app)
    st["sent"] = now().date().isoformat()
    _save(app, st)
    app.notify(text, kind="question", buttons=buttons, why="integrate.duplicates", about=f"{len(pairs)} pairs")
    app.events.emit("notedupes_asked", pairs=len(pairs))
    return text


# ------------------------------------------------------------------------------------------------- the sorter
def incoming(app: App, rel: str, text: str) -> list[tuple[str, str, float]]:
    """The notes in your folders that this scratch note copies: [(their path, kind, score)], best first."""
    if dupes.words(text) < dupes.MIN_WORDS:
        return []
    ix = dupes.Index()
    for r, t in notes(app).items():
        if r != rel and not redirected(t):
            ix.add(r, t)
    return ix.near(text, exclude=rel)
