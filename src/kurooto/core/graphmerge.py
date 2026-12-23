"""Near-duplicate concepts in the concept graph (0.6.0): two notes that look like one concept ("Wiener process" and
"Brownian motion") come as one question a night, at most three pairs, each with Merge / Keep both / Add alias.

    found by     core/conceptgraph.py:near_duplicates: the same name, a name they share (an alias), or embeddings at
                 least 0.92 alike (the notes the night's reading touched, and a slice of the rest each night). No AI.
    Merge        the first note keeps everything: the other's typed links, its "Seen in" rows, its names (as aliases),
                 its notation, and a "Merged here" block saying what came from it. The other becomes a redirect (a
                 `merged-into` block under its title); its own text stays, unless Kurooto wrote all of it (then it
                 moved into the kept note's block). Typed link lines elsewhere that pointed at it point at the kept one.
    Keep both    they're different: never asked again.
    Add alias    both stay: the second name becomes an alias of the first, and each links the other as equivalent-to.
    Undo         every one of them: files go back to their before-copies (a file you changed since stays as it is, and
                 the message says so), and the graph's own records too.

Off: integrate.duplicates = false. /graph same asks now (also pairs asked before and not answered). State:
<state>/integrate/dupes.json; the before-copies are kept there with the pair.

It fixes itself (0.8.8, integrate.auto_merge, on by default): a pair that is clearly one concept is merged without
asking, through the same Merge (so with the same Undo), and only the unsure pairs are asked. Clear means both notes
are Kurooto's (made_by or trust_tier: agent_written in their header: a note you wrote yourself is only ever asked
about), the pair was never answered, undone or kept apart before, and either
    the same name, or a name they share     unless both have embeddings and those are less than NAME_FLOOR alike (two
                                             different things called "Kernel" in two subjects), or
    meaning                                 embeddings at least integrate.auto_merge_min alike (0.97 by default).
At most AUTO_MOST a pass. auto() runs in the nightly garden pass, before the 06:25 question and in /graph same (and
/run all); the merges are listed, each with Undo, in the morning line (Dreaming's message when Dreaming is on, else the
concept graph's summary line, else on their own with the 06:25 check): merged_section().

Nothing asked (0.10.7, tidy.by_itself, on by default): none of the above asks or announces anything. settle() decides
every pair, asked ones still open too (what, and for which notes, is in settle's own words), the unsure pairs of
Kurooto's notes go to your AI in one request a night (core/tidy.py:flush), and /tidied lists each with its Undo.

A score kept with a pair is never trusted (0.16.2, a fix): before 0.10.7 two threads could read each other's vectors
(cg.VectorStore), so questions were asked, and kept, about notes that have nothing in common, "1.00 alike"; settle()
then merged them on that number. now_alike() measures a waiting pair again, and mend() takes such merges apart.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import math
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import conceptgraph as cg
from kurooto.core import graphwrite as gw
from kurooto.core import layout, limits, tidy
from kurooto.core.clock import now
from kurooto.core.sources import agent_written, split_front
from kurooto.core.tools import write_note_file

if TYPE_CHECKING:
    from kurooto.modules.integrate import Integrate

FILE = "dupes.json"
MOST = 3  # pairs a night (two when the phone app's chat is the only channel: it shows six buttons)
SWEEP = 40  # notes compared by meaning each night besides the fresh ones (a slice of the rest, in turn)
REASK_DAYS = 14  # a pair asked and not answered comes back after this long
DONE = ("merge", "keep", "alias")
SETTLED = ("linked", "noted")  # (0.10.7, tidy.by_itself) sorted out without a question: kept both, or left as they are
AUTO_MIN = 0.97  # integrate.auto_merge_min's default: see auto_min()
NAME_FLOOR = 0.80  # a same-name pair whose texts are less alike than this (when both have embeddings) is asked
AUTO_MOST = 6  # merges a pass: each gets its Undo button in the morning line (the phone app's chat shows six)
_auto = threading.Lock()  # one auto pass at a time (the garden's and the 06:25 check's can meet)
WHY = {
    "name": "the same name",
    "alias": 'they share the name "{shared}"',
    "meaning": "their text means nearly the same ({shared})",
}


def day() -> str:
    return f"{now():%Y-%m-%d}"


def pid_of(key: str) -> str:
    return hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()[:8]


def load(ig: Integrate) -> dict:
    st = ig.load(FILE, {}) or {}
    st.setdefault("pairs", {})
    return st


def fresh(ig: Integrate, slugs: list[str]) -> None:
    """The notes a batch just wrote: compared by meaning with everything at the next check."""
    with ig.lock:
        st = load(ig)
        st["fresh"] = list(dict.fromkeys([*(st.get("fresh") or []), *slugs]))[-500:]
        ig.save(FILE, st)


# ------------------------------------------------------------------------------------------------ finding
def find(ig: Integrate, again: bool = False) -> tuple[list[cg.Pair], cg.Index]:
    """Up to MOST pairs to ask about now. again=True (/graph same): pairs asked before and not answered come too."""
    index = ig.index()
    st = load(ig)
    today = now().date()
    skip = set()
    for rec in st["pairs"].values():
        key = cg.pair_key(rec["a"], rec["b"])
        if rec.get("state") in (*DONE, *SETTLED):
            skip.add(key)
        elif not again and rec.get("asked"):
            try:
                if (today - dt.date.fromisoformat(rec["asked"])).days < REASK_DAYS:
                    skip.add(key)
            except ValueError:
                pass
    every = sorted(index.vec)
    cur = int(st.get("cursor") or 0) % max(1, len(every)) if every else 0
    focus = list(dict.fromkeys([*(st.get("fresh") or []), *every[cur : cur + SWEEP]]))
    app_main = getattr(ig.app, "app_main", None)
    most = 2 if callable(app_main) and app_main() else MOST  # the phone app's chat shows six buttons
    pairs = cg.near_duplicates(index, skip, focus)[:most]
    if again:  # /graph same: the night's slice and fresh notes stay for the night
        return pairs, index
    with ig.lock:
        st = load(ig)
        st["cursor"] = (cur + SWEEP) if every and cur + SWEEP < len(every) else 0
        st["fresh"] = []
        ig.save(FILE, st)
    return pairs, index


def message(ig: Integrate, pairs: list[cg.Pair], index: cg.Index) -> tuple[str, list]:
    """The question and its buttons; the pairs are recorded as asked."""
    lines = ["Concept notes that may be one concept:"]
    buttons = []
    with ig.lock:
        st = load(ig)
        for i, p in enumerate(pairs, 1):
            pid = pid_of(p.key)
            old = st["pairs"].get(pid) or {}
            st["pairs"][pid] = {
                **{k: v for k, v in old.items() if k in ("history",)},
                "a": p.a,
                "b": p.b,
                "why": p.why,
                "shared": p.shared,
                "score": p.score,
                "asked": day(),
                "state": "open",
            }
            ta, tb = index.notes[p.a].title, index.notes[p.b].title
            lines.append(f"{i}. {ta} and {tb}: {WHY[p.why].format(shared=p.shared)}.")
            buttons.append(
                [
                    (f"{i} Merge", f"dup:{pid}:merge"),
                    (f"{i} Keep both", f"dup:{pid}:keep"),
                    (f"{i} Add alias", f"dup:{pid}:alias"),
                ]
            )
        ig.save(FILE, st)
    lines.append(
        "Merge keeps the first and points the second at it (nothing you wrote is deleted). Keep both: never asked "
        "again. Add alias: both stay, the second name becomes an alias of the first. Each has Undo."
    )
    return "\n".join(lines), buttons


def night(ig: Integrate, payload: dict | None = None) -> str:
    """The nightly check: one message with up to MOST pairs (none when there are none, or one went today)."""
    if not ig.app.is_on(ig.id) or not ig.setting("duplicates"):
        return ""
    if tidy.by_itself(ig.app):  # (0.10.7) nothing is asked or announced: every pair is settled and listed
        settle(ig, advance=True)
        return ""
    auto(ig)  # the clear pairs first (integrate.auto_merge); only the unsure ones are asked
    if not ig.app.is_on("dreaming") and not ig.setting("summary"):  # no morning line to carry them: on their own
        said, undo = merged_section(ig)
        if said:
            ig.app.notify(said, kind="result", buttons=undo, why="integrate.duplicates", about="merged by themselves")
    if load(ig).get("sent") == day():
        return ""
    pairs, index = find(ig)
    if not pairs:
        return ""
    text, buttons = message(ig, pairs, index)
    with ig.lock:
        st = load(ig)
        st["sent"] = day()
        ig.save(FILE, st)
    ig.app.notify(text, kind="question", buttons=buttons, why="integrate.duplicates", about=f"{len(pairs)} pairs")
    ig.app.events.emit("integrate_duplicates", pairs=len(pairs))
    return text


def ask_now(ig: Integrate) -> tuple[str, list | None]:
    """/graph same: the clear pairs merged now (integrate.auto_merge), then the unsure pairs, asked before or not.
    With tidy.by_itself on, everything is settled now and nothing is asked."""
    if tidy.by_itself(ig.app):
        out = settle(ig)
        return tidy.summary(out, tidy.flush(ig) if ig.setting("duplicates") else 0), None
    auto(ig)
    said, undo = merged_section(ig)
    pairs, index = find(ig, again=True)
    if not pairs:
        if said:
            return said + " No other look-alike concept notes to ask about.", undo
        return "No concept notes look like the same concept (by name, a shared name, or meaning).", None
    text, buttons = message(ig, pairs, index)
    return (f"{said}\n\n{text}" if said else text), [*undo, *buttons]


# ------------------------------------------------------------------------------------------------ fixing itself
def auto_min(ig: Integrate) -> float:
    """How alike two notes' embeddings must be to merge by themselves (integrate.auto_merge_min). 0.97 by default:
    the question comes from 0.92 (cg.DUP_COSINE), and between 0.92 and about 0.96 sit notes on neighbouring ideas
    written by the same AI from the same pages (a process and its bridge, a theorem and its corollary); at 0.97 and
    over, the two texts say the same thing in other words. Never below the question's own 0.92."""
    try:
        v = float(ig.setting("auto_merge_min"))
    except (TypeError, ValueError):
        v = AUTO_MIN
    return min(1.0, max(cg.DUP_COSINE, v))


def _cos(index: cg.Index, a: str, b: str) -> float | None:
    va, vb = (getattr(index, "vec", {}) or {}).get(a), (getattr(index, "vec", {}) or {}).get(b)
    if not va or not vb:
        return None
    na, nb = math.sqrt(sum(x * x for x in va)) or 1.0, math.sqrt(sum(x * x for x in vb)) or 1.0
    return sum(x * y for x, y in zip(va, vb, strict=False)) / (na * nb)


def kurootos(path: Path) -> bool:
    """Did Kurooto write this note (made_by or trust_tier: agent_written in its header)? Yours are only asked about."""
    try:
        front, _ = split_front(path.read_text(encoding="utf-8"))
    except OSError:
        return False
    return agent_written(front)


def clear(ig: Integrate, p: cg.Pair, index: cg.Index) -> bool:
    """Is this pair clearly one concept, and both notes Kurooto's, so it may be merged without asking?"""
    if p.a not in index.notes or p.b not in index.notes:
        return False
    if not (kurootos(index.notes[p.a].path) and kurootos(index.notes[p.b].path)):
        return False
    if p.why in ("name", "alias"):
        cs = _cos(index, p.a, p.b)
        return cs is None or cs >= NAME_FLOOR
    cs = _cos(index, p.a, p.b) if p.why == "meaning" else None  # measured now: p.score may be an old one
    return cs is not None and cs >= auto_min(ig)


def now_alike(index: cg.Index, p: cg.Pair) -> cg.Pair | None:
    """A pair found earlier, with the score its notes have now; None: by today's texts it isn't a look-alike."""
    cs = _cos(index, p.a, p.b) if p.why == "meaning" else None
    if cs is None:  # by name, or no vectors just now (then it isn't clear, and your AI is asked)
        return p
    return cg.Pair(p.a, p.b, p.why, round(cs, 3), f"{cs:.2f}") if cs >= cg.DUP_COSINE else None


def mend(ig: Integrate, index: cg.Index) -> int:
    """Take apart the merges Kurooto made by itself "by meaning" when the two notes, as they were before it, aren't
    alike. Each merge is looked at once; one you pressed yourself is left alone. How many were taken apart."""
    st, n = load(ig), 0
    mine = {m.get("pid"): m for m in st.get("auto") or []}
    for pid, rec in list(st["pairs"].items()):
        if pid not in mine or rec.get("state") != "merge" or rec.get("why") != "meaning" or rec.get("checked"):
            continue
        docs = []
        for slug in (rec["a"], rec["b"]):
            path = Path(ig.app.workspace) / f"{slug}.md"
            was = (rec.get("journal") or {}).get(str(path))
            docs += [index.doc_text(cg.note_of(was[0], slug, path))] if was else []
        vecs = index.embedder(docs) if index.embedder and len(docs) == 2 else None
        if not vecs or len(vecs) != 2 or not all(vecs):
            continue  # nothing to measure with now: at the next pass
        if cg.cosine(*vecs) >= cg.DUP_COSINE:
            with ig.lock:
                _put(ig, pid, {**load(ig)["pairs"][pid], "checked": True})
            continue
        undo_of = {"kind": "graph", "pid": pid}
        row = next((r["id"] for r in tidy.rows(ig.app) if r.get("undo") == undo_of and not r.get("undone")), "")
        with ig.lock:
            said = tidy.reverse(ig.app, row) if row else undo(ig, pid)
        left = said.partition(" (")[2].rstrip(").")
        tidy.record(
            ig.app,
            f"Took {mine[pid].get('tb')} out of {mine[pid].get('ta')} again",
            [f"{rec['a']}.md", f"{rec['b']}.md"],
            "I had merged them on a wrong score; they're different things" + (f" ({left})" if left else ""),
            private=_private(ig, ig.index(), (rec["a"], rec["b"])),
        )
        n += 1
    return n


def auto(ig: Integrate) -> list[dict]:
    """Merge the clear pairs (at most AUTO_MOST) through merge(), each recorded for the morning line with its Undo.
    A pair answered before (Merge, Keep both, Add alias), or whose merge was undone, is never merged by itself: an
    undone one is asked instead. Returns the merges made.
    With tidy.by_itself on this is settle(), which settles the other pairs too."""
    if tidy.by_itself(ig.app):
        return settle(ig)["merged"]
    if not ig.app.is_on(ig.id) or not ig.setting("duplicates") or ig.setting("auto_merge") is False:
        return []
    if not _auto.acquire(blocking=False):
        return []
    try:
        index = ig.index()
        st = load(ig)
        done_with = (*DONE, *SETTLED, "undone")
        skip = {cg.pair_key(r["a"], r["b"]) for r in st["pairs"].values() if r.get("state") in done_with}
        every = sorted(index.vec)
        cur = int(st.get("cursor") or 0) % max(1, len(every)) if every else 0
        focus = list(dict.fromkeys([*(st.get("fresh") or []), *every[cur : cur + SWEEP]]))
        done: list[dict] = []
        gone: set[str] = set()
        for p in cg.near_duplicates(index, skip, focus):
            if len(done) >= AUTO_MOST:  # (told with an Undo each: six fit)
                break
            if p.a in gone or p.b in gone or not clear(ig, p, index):
                continue
            pid = pid_of(p.key)
            na, nb = index.notes[p.a], index.notes[p.b]
            rec = {"a": p.a, "b": p.b, "why": p.why, "shared": p.shared, "score": p.score, "auto": True}
            with ig.lock:
                said = merge(ig, pid, rec, index)
                if said.startswith("Not "):  # it would have touched text that isn't Kurooto's: asked instead
                    continue
                st = load(ig)
                st.setdefault("auto", []).append(
                    {"pid": pid, "ta": na.title, "tb": nb.title, "why": p.why, "day": day(), "told": False}
                )
                st["auto"] = st["auto"][-200:]
                ig.save(FILE, st)
            gone |= {p.a, p.b}
            done.append({"pid": pid, "a": p.a, "b": p.b, "why": p.why})
        if done:
            ig.app.events.emit("integrate_auto_merged", merged=len(done))
        return done
    finally:
        _auto.release()


def merged_section(ig: Integrate, send: bool = True) -> tuple[str, list]:
    """The merges made by themselves and not told yet: one line, and an Undo button each (send: marked told).
    With tidy.by_itself on there's nothing to tell: /tidied has them."""
    if tidy.by_itself(ig.app):
        return "", []
    with ig.lock:
        st = load(ig)
        rows = [
            m
            for m in st.get("auto") or []
            if not m.get("told") and (st["pairs"].get(m["pid"]) or {}).get("state") == "merge"
        ][:AUTO_MOST]
        if not rows:
            return "", []
        if send:
            for m in rows:
                m["told"] = True
            ig.save(FILE, st)
    n = len(rows)
    names = "; ".join(f"{i}. {m['tb']} into {m['ta']}" for i, m in enumerate(rows, 1))
    text = (
        f"Merged {n} look-alike concept note{'s' if n != 1 else ''} by themselves (clearly one concept; nothing you "
        f"wrote is deleted): {names}."
    )
    undo = [(f"{i} Undo", f"dup:{m['pid']}:undo") for i, m in enumerate(rows, 1)]
    return text, [undo[i : i + 3] for i in range(0, len(undo), 3)]


# ------------------------------------------------------------------------------- sorting out by itself (0.10.7)
def settle(ig: Integrate, advance: bool = False) -> dict:
    """tidy.by_itself: every look-alike pair, those asked before too, decided without asking and listed (core/tidy.py).

        both Kurooto's, clear      merged (integrate.auto_merge; at most AUTO_MOST a day), else kept and linked
        both Kurooto's, unsure     waits for the night's one question to your AI (tidy.flush); a note your AI may not
                                   read: kept and linked
        one you wrote              never merged or edited: a link from Kurooto's note to it
        both you wrote             only listed

    `advance`: the night's pass, which moves on to the next slice of notes. {"merged": [...], "linked", "recorded"}."""
    out: dict = {"merged": [], "linked": 0, "recorded": 0}
    if not ig.app.is_on(ig.id) or not ig.setting("duplicates") or not _auto.acquire(blocking=False):
        return out
    try:
        with ig.lock:
            for pid, rec in list(load(ig)["pairs"].items()):
                if rec.get("state") == "asking" and tidy.lost(ig.app, rec):
                    answer(ig, pid, "error", out=out)
        index = ig.index()
        if mend(ig, index):
            index = ig.index()
        st = load(ig)
        today = day()
        skip: set[str] = set()
        waiting: list[cg.Pair] = []
        unlike: list[str] = []
        for pid, rec in st["pairs"].items():
            key, state = cg.pair_key(rec["a"], rec["b"]), rec.get("state")
            if state in ("open", "queued"):  # asked or found before, and not decided yet
                skip.add(key)
                if rec["a"] in index.notes and rec["b"] in index.notes:
                    why, shared = rec.get("why") or "name", rec.get("shared") or ""
                    p = now_alike(index, cg.Pair(rec["a"], rec["b"], why, rec.get("score") or 0, shared))
                    if p:
                        waiting.append(p)
                    else:
                        unlike.append(pid)
            elif not (state == "linked" and rec.get("until") and rec["until"] <= today):
                skip.add(key)
        every = sorted(index.vec)
        cur = int(st.get("cursor") or 0) % max(1, len(every)) if every else 0
        focus = list(dict.fromkeys([*(st.get("fresh") or []), *every[cur : cur + SWEEP]]))
        found = cg.near_duplicates(index, skip, focus)
        if unlike:
            with ig.lock:
                st = load(ig)
                for pid in unlike:
                    if (st["pairs"].get(pid) or {}).get("state") in ("open", "queued"):
                        st["pairs"].pop(pid)
                ig.save(FILE, st)
        if advance:
            with ig.lock:
                st = load(ig)
                st["cursor"] = (cur + SWEEP) if every and cur + SWEEP < len(every) else 0
                st["fresh"] = []
                ig.save(FILE, st)
        gone: set[str] = set()  # notes merged or linked in this pass: their other pairs wait for the next
        for p in [*waiting, *found]:
            with ig.lock:
                _decide(ig, p, index, gone, out)
        if out["merged"] or out["linked"] or out["recorded"]:
            ig.app.events.emit("tidy_pass", merged=len(out["merged"]), linked=out["linked"], recorded=out["recorded"])
        return out
    finally:
        _auto.release()


def _rec(p: cg.Pair) -> dict:
    return {"a": p.a, "b": p.b, "why": p.why, "shared": p.shared, "score": p.score}


def _put(ig: Integrate, pid: str, rec: dict) -> None:
    st = load(ig)
    st["pairs"][pid] = rec
    ig.save(FILE, st)


def _private(ig: Integrate, index: cg.Index, slugs: tuple) -> bool:
    for s in slugs:
        try:
            text = index.notes[s].path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return True
        if not tidy.may_ask_ai(ig.app, index.notes[s].path, text):
            return True
    return False


def _decide(ig: Integrate, p: cg.Pair, index: cg.Index, gone: set, out: dict) -> None:
    """One pair (call with ig.lock held)."""
    if p.a not in index.notes or p.b not in index.notes:
        return
    pid = pid_of(p.key)
    old = load(ig)["pairs"].get(pid) or {}
    if old.get("state") == "asking":
        return
    if p.a in gone or p.b in gone:  # looked at at the next pass, with the files as they are then
        state = old["state"] if old.get("state") in ("open", "queued") else "open"
        _put(ig, pid, {**old, **_rec(p), "state": state})
        return
    mine = [s for s in (p.a, p.b) if kurootos(index.notes[s].path)]
    if len(mine) < 2:
        _leave(ig, pid, _rec(p), index, mine, out)
    elif old.get("answer") == "same" or clear(ig, p, index):
        _same(ig, pid, _rec(p), index, out)
    elif _private(ig, index, (p.a, p.b)):
        _both(ig, pid, _rec(p), index, "one is marked private, so your AI wasn't asked", out)
    else:
        _put(ig, pid, {**_rec(p), "state": "queued"})
        return
    gone |= {p.a, p.b} if len(mine) == 2 else set(mine)


def _row(ig: Integrate, pid: str, index: cg.Index, a: str, b: str, what: str, why: str, undo: bool) -> None:
    tidy.record(
        ig.app,
        what,
        [f"{a}.md", f"{b}.md"],
        why,
        {"kind": "graph", "pid": pid} if undo else None,
        private=_private(ig, index, (a, b)),
    )


def _merged_today(ig: Integrate) -> int:
    st = load(ig)
    return sum(
        1
        for m in st.get("auto") or []
        if m.get("day") == day() and (st["pairs"].get(m["pid"]) or {}).get("state") == "merge"
    )


def _same(ig: Integrate, pid: str, rec: dict, index: cg.Index, out: dict) -> None:
    """One concept, both notes Kurooto's: merged, within the day's cap (call with ig.lock held)."""
    a, b = rec["a"], rec["b"]
    if ig.setting("auto_merge") is False:
        _both(ig, pid, rec, index, "merging by itself is off (integrate.auto_merge)", out)
        return
    if _merged_today(ig) >= limits.of(ig.app, "core.graphmerge:AUTO_MOST"):
        _put(ig, pid, {**rec, "state": "queued", "answer": "same"})
        return
    na, nb = index.notes[a], index.notes[b]
    private = _private(ig, index, (a, b))  # read before the merge changes the notes
    if merge(ig, pid, dict(rec), index).startswith("Not "):
        _both(ig, pid, rec, index, "merging would have changed text that isn't Kurooto's", out)
        return
    st = load(ig)
    st.setdefault("auto", []).append(
        {"pid": pid, "ta": na.title, "tb": nb.title, "why": rec.get("why"), "day": day(), "told": True}
    )
    st["auto"] = st["auto"][-200:]
    ig.save(FILE, st)
    why = WHY[rec.get("why") or "name"].format(shared=rec.get("shared") or "")
    tidy.record(
        ig.app,
        f"Merged {nb.title} into {na.title}",
        [f"{a}.md", f"{b}.md"],
        f"one concept: {why}",
        {"kind": "graph", "pid": pid},
        private=private,
    )
    out["merged"].append({"pid": pid, "a": a, "b": b, "why": rec.get("why")})


def _both(ig: Integrate, pid: str, rec: dict, index: cg.Index, why: str, out: dict) -> None:
    """Both notes stay, each linking the other as equivalent-to; looked at again after tidy.RETRY_DAYS."""
    a, b = rec["a"], rec["b"]
    na, nb = index.notes[a], index.notes[b]
    reason = "these may be one concept; not sure"
    journal: dict[str, list[str]] = {}
    for note, other in ((na, b), (nb, a)):
        got = tidy.link(ig.app, note.path, other, reason)
        if got:
            journal[str(note.path)] = got
    _put(ig, pid, {**rec, "state": "linked", "until": tidy.retry_after(), "journal": journal})
    if journal:
        ig.commit(list(journal), f"graph: linked {Path(a).name} and {Path(b).name}")
    what = f"Kept both {na.title} and {nb.title}" + (" and linked them" if journal else "")
    _row(ig, pid, index, a, b, what, why, bool(journal))
    out["linked" if journal else "recorded"] += 1


def _leave(ig: Integrate, pid: str, rec: dict, index: cg.Index, mine: list, out: dict) -> None:
    """A note you wrote is in the pair: it isn't touched. Kurooto's note, if there is one, links to yours."""
    a, b = rec["a"], rec["b"]
    na, nb = index.notes[a], index.notes[b]
    journal: dict[str, list[str]] = {}
    if mine:
        src = index.notes[mine[0]]
        got = tidy.link(ig.app, src.path, b if mine[0] == a else a, "may be one concept with your note")
        if got:
            journal[str(src.path)] = got
    _put(ig, pid, {**rec, "state": "noted", "journal": journal})
    if journal:
        ig.commit(list(journal), f"graph: linked {Path(a).name} and {Path(b).name}")
        what, why = f"{na.title} and {nb.title} look alike: linked them from mine", "you wrote one of them"
    else:
        what = f"{na.title} and {nb.title} look like the same concept: left both as they are"
        why = "you wrote one or both, so they're yours to change"
    _row(ig, pid, index, a, b, what, why, bool(journal))
    out["linked" if journal else "recorded"] += 1


def queued(ig: Integrate) -> list[tuple[str, Path, Path]]:
    """The pairs waiting for your AI: (pid, note a, note b)."""
    root = Path(ig.app.workspace)
    return [
        (pid, root / f"{r['a']}.md", root / f"{r['b']}.md")
        for pid, r in load(ig)["pairs"].items()
        if r.get("state") == "queued" and r.get("answer") != "same" and ig.setting("duplicates")
    ]


def asking(ig: Integrate, pid: str, job: str) -> None:
    with ig.lock:
        rec = load(ig)["pairs"].get(pid)
        if rec and rec.get("state") in ("queued", "asking"):
            _put(ig, pid, {**rec, "state": "asking", "job": job, "asked_ai": tidy.today()})


def answer(ig: Integrate, pid: str, verdict: str, asked: bool = True, out: dict | None = None) -> None:
    """What your AI said of a pair (same | different | unsure | error | private)."""
    out = {"merged": [], "linked": 0, "recorded": 0} if out is None else out
    with ig.lock:
        rec = load(ig)["pairs"].get(pid)
        if not rec or rec.get("state") != ("asking" if asked else "queued"):
            return  # you answered it, or it was settled, meanwhile
        base = {k: rec[k] for k in ("a", "b", "why", "shared", "score") if k in rec}
        index = ig.index()
        a, b = base["a"], base["b"]
        if a not in index.notes or b not in index.notes:
            _put(ig, pid, {**base, "state": "gone"})
            return
        mine = [s for s in (a, b) if kurootos(index.notes[s].path)]
        if len(mine) < 2:
            _leave(ig, pid, base, index, mine, out)
        elif verdict == "same":
            _same(ig, pid, base, index, out)
        elif verdict == "different":
            _put(ig, pid, {**base, "state": "keep", "at": now().isoformat(timespec="seconds")})
            what = f"Kept both {index.notes[a].title} and {index.notes[b].title}"
            _row(ig, pid, index, a, b, what, "your AI says they're different things", False)
            out["recorded"] += 1
        else:
            why = {
                "unsure": "your AI couldn't tell whether they're one thing",
                "private": "one is marked private, so your AI wasn't asked",
            }.get(verdict, "your AI didn't answer")
            _both(ig, pid, base, index, why, out)


# ------------------------------------------------------------------------------------------------ the buttons
def button(ig: Integrate, pid: str, act: str) -> str:
    with ig.lock:
        st = load(ig)
        rec = st["pairs"].get(pid)
        if rec is None:
            return "That question is gone."
        if act == "undo":
            return undo(ig, pid)
        if rec.get("state") in SETTLED:
            return "Already sorted out: /tidied has it."
        if rec.get("state") in DONE:
            return f"Already answered ({rec['state']}). Undo is under that answer."
        if act == "keep":
            rec.update(state="keep", at=now().isoformat(timespec="seconds"))
            ig.save(FILE, st)
            said = "Kept both; that pair won't be asked about again."
        elif act in ("merge", "alias"):
            index = ig.index()
            if rec["a"] not in index.notes or rec["b"] not in index.notes:
                return "One of those notes is gone, or merged already."
            said = merge(ig, pid, rec, index) if act == "merge" else alias(ig, pid, rec, index)
            if said.startswith("Not "):
                return said
        else:
            return "There's no such button."
    ig.app.events.emit("integrate_duplicate", act=act)
    ig.app.notify(said, kind="result", buttons=[[("Undo", f"dup:{pid}:undo")]], why="asked")
    return said[:190]


def _write(journal: dict, path: Path, old: str, new: str) -> None:
    if new != old:
        write_note_file(path, new)
        journal[str(path)] = [old, new]


def merge(ig: Integrate, pid: str, rec: dict, index: cg.Index) -> str:
    """Merge b into a (call with ig.lock held). Returns what to tell the user ("Not merged: ..." when it can't)."""
    a, b = rec["a"], rec["b"]
    na, nb = index.notes[a], index.notes[b]
    ta, tb = na.path.read_text(encoding="utf-8"), nb.path.read_text(encoding="utf-8")
    made = ig.load("made.json", {}) or {}
    seen = ig.load("seen.json", {}) or {}
    notation = ig.load("notation.json", {}) or {}
    today = day()
    whole = gw.made_by_graph(tb, made.get(b))
    st = load(ig)
    lay = layout.of(ig.app)  # links in your link style (notes.links), relative to the note they're in
    ra, rb = lay.shown(na.path), lay.shown(nb.path)
    in_a = lambda target, label=None: lay.note_link(target, label, from_note=na.path)  # noqa: E731
    # the note that stays
    moved = [(t, gw.relink(ln, t, lay.note_style, ra, rb)) for t, ln in gw.link_lines(tb, rb) if t not in (a, b)]
    new_a, _ = gw.add_links(ta, moved, ra)
    rows = [*(seen.get(a) or []), *[r for r in seen.get(b) or [] if r not in (seen.get(a) or [])]]
    if rows:
        new_a = gw.put_block(new_a, "seen", ig.seen_body(rows, in_a))
    new_a = ig.add_alias(new_a, nb.title, nb.aliases)
    marks = [*(notation.get(a) or []), *[r for r in notation.get(b) or [] if r not in (notation.get(a) or [])]]
    table = ig.notation_body(marks) if ig.notation_on() else ""
    if table:
        new_a = gw.put_block(new_a, "notation", table)
    merges = st.setdefault("merges", {}).setdefault(a, [])
    merges.append({"pid": pid, "from": b, "title": nb.title, "day": today, "text": gw.own_body(tb) if whole else ""})
    new_a = gw.put_block(new_a, "merges", merges_body(merges, in_a))
    if not gw.guarded(ta, new_a).ok:
        st["merges"][a] = [m for m in merges if m["pid"] != pid]
        return "Not merged: it would have changed text in the note that stays that isn't Kurooto's."
    # the note that goes
    if whole:
        new_b = gw.redirect_note(tb, a, na.title, today, lay.note_link(a, na.title, from_note=nb.path))
    else:
        new_b = gw.drop_block(gw.drop_block(gw.drop_link_lines(tb, from_rel=rb), "seen"), "notation")
        body = (
            f"Merged into {lay.note_link(a, na.title, from_note=nb.path)} on {today}: its links and where it's seen "
            "are there now; what you wrote here stays."
        )
        new_b = gw.put_block_top(new_b, "merged-into", body)
        if not gw.guarded(tb, new_b).ok:
            st["merges"][a] = [m for m in merges if m["pid"] != pid]
            return "Not merged: it would have changed text of yours in the other note."
    journal: dict[str, list[str]] = {}
    _write(journal, na.path, ta, new_a)
    _write(journal, nb.path, tb, new_b)
    for s, n in index.notes.items():  # typed links elsewhere follow
        if s in (a, b) or b not in n.typed:
            continue
        old = n.path.read_text(encoding="utf-8")
        new = gw.retarget(old, b, a, lay.note_style, lay.shown(n.path))
        if new != old and gw.guarded(old, new).ok:
            _write(journal, n.path, old, new)
    rec.update(
        state="merge",
        at=now().isoformat(timespec="seconds"),
        journal=journal,
        before={"seen": {a: seen.get(a), b: seen.get(b)}, "notation": {a: notation.get(a), b: notation.get(b)}},
    )
    st["pairs"][pid] = rec
    for name, data, moved in (("seen", seen, rows), ("notation", notation, marks)):
        if moved:
            data[a] = moved
        data.pop(b, None)
        ig.save(f"{name}.json", data)
    ig.save(FILE, st)
    ig.commit(list(journal), f"graph: merged {Path(b).name} into {Path(a).name}")
    return f"Merged {nb.title} into {na.title}; {nb.title} now points there."


def merges_body(merges: list[dict], link=None) -> str:
    """The "Merged here" block; `link(target, label)` writes a link (default: [[wikilinks]])."""
    link = link or (lambda target, label=None: f"[[{target}|{label}]]" if label else f"[[{target}]]")
    lines = ["## Merged here"]
    for m in merges:
        lines += ["", f"### From {link(m['from'], m['title'])} ({m['day']})"]
        lines.append(m["text"] or "(what you wrote there stays in that note)")
    return "\n".join(lines)


def alias(ig: Integrate, pid: str, rec: dict, index: cg.Index) -> str:
    """Both stay: b's names become aliases of a, and each links the other as equivalent-to (call with ig.lock)."""
    a, b = rec["a"], rec["b"]
    na, nb = index.notes[a], index.notes[b]
    ta, tb = na.path.read_text(encoding="utf-8"), nb.path.read_text(encoding="utf-8")
    reason = f"{na.title} and {nb.title} name the same concept"
    lay = layout.of(ig.app)
    ra, rb, style = lay.shown(na.path), lay.shown(nb.path), lay.note_style
    new_a, _ = gw.add_links(
        ig.add_alias(ta, nb.title, nb.aliases), [(b, gw.link_line("equivalent-to", b, reason, style, ra))], ra
    )
    new_b, _ = gw.add_links(tb, [(a, gw.link_line("equivalent-to", a, reason, style, rb))], rb)
    if not (gw.guarded(ta, new_a).ok and gw.guarded(tb, new_b).ok):
        return "Not done: it would have changed text of yours."
    journal: dict[str, list[str]] = {}
    _write(journal, na.path, ta, new_a)
    _write(journal, nb.path, tb, new_b)
    st = load(ig)
    rec.update(state="alias", at=now().isoformat(timespec="seconds"), journal=journal)
    st["pairs"][pid] = rec
    ig.save(FILE, st)
    ig.commit(list(journal), f"graph: {Path(b).name} is another name for {Path(a).name}")
    return f"{nb.title} is now an alias of {na.title}; both notes stay, linked as equivalent."


def undo(ig: Integrate, pid: str) -> str:
    """Undo a Merge, Keep both or Add alias (call with ig.lock held)."""
    st = load(ig)
    rec = st["pairs"].get(pid)
    if rec is None or rec.get("state") not in (*DONE, *SETTLED):
        return "Nothing to undo there."
    kept: list[str] = []
    back: list[str] = []
    for path, (old, new) in (rec.get("journal") or {}).items():
        f = Path(path)
        try:
            cur = f.read_text(encoding="utf-8")
        except OSError:
            kept.append(f.name)
            continue
        if cur != new:
            kept.append(f.name)  # changed since: yours now
            continue
        write_note_file(f, old)
        back.append(path)
    if rec["state"] == "merge":
        for name in ("seen", "notation"):
            data = ig.load(f"{name}.json", {}) or {}
            for slug, rows in ((rec.get("before") or {}).get(name) or {}).items():
                if rows:
                    data[slug] = rows
                else:
                    data.pop(slug, None)
            ig.save(f"{name}.json", data)
        st.setdefault("merges", {})[rec["a"]] = [m for m in st.get("merges", {}).get(rec["a"], []) if m["pid"] != pid]
    was = rec["state"]
    rec.update(state="undone", journal={}, before={})
    ig.save(FILE, st)
    if back:
        ig.commit(back, f"graph: undid {was} of {Path(rec['b']).name}")
    said = {
        "merge": "Merge undone",
        "keep": "Undone: that pair can be asked about again",
        "alias": "Alias undone",
        "linked": "Link taken out",
        "noted": "Link taken out",
    }[was]
    if kept:
        said += f" (left as they are, changed since: {', '.join(kept)})"
    return said + "."
