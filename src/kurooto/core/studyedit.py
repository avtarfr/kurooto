"""Deleting study times (0.10.7, study.edit): what the Study tracker counted, taken out again by subject, by day, over a
range, or all of it, and single sessions from the list of what was logged.

    scope(st, text)      what a request names: {"days": [iso] | None (all of them), "slug", "entry", "said"}
    preview(st, scope)   what would go, in words, and how many seconds; nothing changes
    offer(st, text)      (answer, buttons): the preview with Delete it / Keep it
    delete(st, scope)    takes it out and keeps it study.undo_days (7) for Undo
    undo(st, id)         puts it back, added to what was counted since, so nothing counted meanwhile is lost
    record(st, ...)      one logged session (its subject, day and seconds), so it can be deleted on its own

Only your own tap or typed command deletes (core/tap.py "data.delete"): the AI's tool only puts the question. The
tracker keeps minutes per subject and day, not each window it counted, so a single session can only be picked from what
was logged since 0.10.7 (sessions, focuses and /studied). A session that's running isn't touched. The "Study hours"
line already written in a past day's note stays: it's in your notes, which are yours to change.
State: <state>/study-edits.json (subjects, days and seconds only).
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import TYPE_CHECKING

from kurooto.core.clock import now
from kurooto.core.lock import Lock
from kurooto.core.state import jload, jsave

if TYPE_CHECKING:
    from kurooto.modules.study import Study

ENTRY_DAYS = 90  # a logged session can be picked by itself this long
ENTRIES_SHOWN = 8
OFFER_H = 24  # a question's buttons work this long
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY = (
    r"(?:\d{4}-\d{2}-\d{2}|today|yesterday|\d{1,2}(?:st|nd|rd|th)?\s+(?:" + "|".join(MONTHS) + r")[a-z]*|"
    r"(?:"
    + "|".join(MONTHS)
    + r")[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?|(?:last\s+)?(?:"
    + "|".join(WEEKDAYS)
    + r")(?:[a-z]*day)?)"
)
ALL = r"\b(?:everything|all of it|all(?: my| the)? study (?:time|times|hours|data)|all time|all)\b"


def _file(st: Study):
    return st.app.paths.state / "study-edits.json"


def _load(st: Study) -> dict:
    d = jload(_file(st), {}) or {}
    for k in ("entries", "undo", "offers"):
        d.setdefault(k, [])
    return d


def _prune(st: Study, d: dict) -> dict:
    t = now()
    try:
        keep = max(1, int(st.setting("undo_days") or 7))
    except (TypeError, ValueError):
        keep = 7
    since = (t.date() - dt.timedelta(days=ENTRY_DAYS)).isoformat()
    d["entries"] = [e for e in d["entries"] if e["day"] >= since][-500:]
    d["undo"] = [u for u in d["undo"] if t - dt.datetime.fromisoformat(u["at"]) < dt.timedelta(days=keep)]
    d["offers"] = [o for o in d["offers"] if t - dt.datetime.fromisoformat(o["at"]) < dt.timedelta(hours=OFFER_H)]
    return d


def record(st: Study, slug: str, seconds: float, kind: str, day: dt.date | None = None) -> None:
    """One logged session ("session", "focus" or "logged"). Called after its time was added."""
    if seconds < 1:
        return
    with Lock(st.app.paths.state, "study-edits"):
        d = _prune(st, _load(st))
        d["entries"].append(
            {
                "id": uuid.uuid4().hex[:8],
                "at": now().isoformat(timespec="seconds"),
                "day": (day or now().date()).isoformat(),
                "slug": slug,
                "seconds": round(seconds),
                "kind": kind,
            }
        )
        jsave(_file(st), d)


def entries(st: Study, n: int = ENTRIES_SHOWN) -> list[dict]:
    """The last logged sessions, newest first."""
    return list(reversed(_prune(st, _load(st))["entries"]))[:n]


# ------------------------------------------------------------------------------------------------ what's meant
def a_past_day(word: str) -> dt.date | None:
    """ "today", "yesterday", "2026-12-20", "20 dec", "dec 20", "tuesday": the last one that isn't in the future."""
    w, today = word.strip().lower(), now().date()
    if w == "today":
        return today
    if w == "yesterday":
        return today - dt.timedelta(days=1)
    try:
        return dt.date.fromisoformat(w)
    except ValueError:
        pass
    m = re.search(r"\d{1,2}", w)
    mon = next((i for i, x in enumerate(MONTHS, 1) if re.search(rf"\b{x}", w)), None)
    if m and mon:
        try:
            d = dt.date(today.year, mon, int(m.group()))
            return d if d <= today else d.replace(year=today.year - 1)
        except ValueError:
            return None
    wd = next((i for i, x in enumerate(WEEKDAYS) if re.search(rf"\b{x}", w)), None)
    if wd is not None:
        back = (today.weekday() - wd) % 7
        return today - dt.timedelta(days=back or (7 if w.startswith("last") else 0))
    return None


def _span(first: dt.date, last: dt.date) -> list[str]:
    return [(first + dt.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


def scope(st: Study, text: str) -> dict | str:
    """What the words name, or a sentence saying what's missing. No day named: a subject's time today."""
    low = re.sub(r"\s+", " ", text.strip().lower())
    today = now().date()
    if re.search(r"\blast (?:session|entry|one)\b|^last$", low):
        last = entries(st, 1)
        if not last:
            return "No single session is kept to delete (they're listed from 0.10.7 on)."
        return {"entry": last[0]["id"]}
    days: list[str] | None = [today.isoformat()]
    rest, named = low, True
    if m := re.search(rf"\b(?:from |between )?({DAY})\s*(?:to|until|till|and|-|–|\.\.)\s*({DAY})\b", low):
        a, b = a_past_day(m.group(1)), a_past_day(m.group(2))
        if a is None or b is None:
            return "I couldn't read those days. Say them like 2026-12-01 to 2026-12-07."
        if a > b:
            return "The first day is after the last one: say the earlier day first."
        if (b - a).days > 3660:
            return "That's more than ten years. Say everything to delete all of it."
        days, rest = _span(a, min(b, today)), low.replace(m.group(0), " ")
    elif m := re.search(r"\b(?:the )?(?:last|past) (\d{1,3}) days?\b", low):
        n = max(1, int(m.group(1)))
        days, rest = _span(today - dt.timedelta(days=n - 1), today), low.replace(m.group(0), " ")
    elif m := re.search(r"\bthis week(?:'s)?\b", low):
        days, rest = _span(today - dt.timedelta(days=today.weekday()), today), low.replace(m.group(0), " ")
    elif m := re.search(r"\blast week(?:'s)?\b", low):
        mon = today - dt.timedelta(days=today.weekday() + 7)
        days, rest = _span(mon, mon + dt.timedelta(days=6)), low.replace(m.group(0), " ")
    elif m := re.search(rf"\b{DAY}(?:'s)?\b", low):
        d = a_past_day(m.group(0).removesuffix("'s"))
        if d is None:
            return "I couldn't read that day. Say it like 2026-12-20."
        if d > today:
            return "That day hasn't come yet."
        days, rest = [d.isoformat()], low.replace(m.group(0), " ")
    elif m := re.search(ALL, low):
        days, rest = None, low.replace(m.group(0), " ")
    else:
        named = False
    rest = re.sub(r"\b(?:study|studying|times?|hours|minutes|for|of|on|in|the|my|from|sessions?|reset|delete)\b",
                  " ", rest)  # fmt: skip
    rest = re.sub(r"[^\w &+-]", " ", rest).strip()
    slug = None
    if rest:
        subj = st.app.modules["subjects"]
        slug = subj.resolve(rest) or (subj.find_in(rest) or [None])[0]
        if not slug:  # a subject since removed, or research: by the name its time is kept under
            slug = next((k for k in known(st) if rest in (k, st.name_of(k).lower())), None)
        if not slug:
            return f"I don't know the subject {rest!r} (Subjects lists them), so nothing was picked."
    elif not named:
        return USAGE
    return {"days": days, "slug": slug}


USAGE = (
    "Say what to delete: /study delete la (today's), /study delete la yesterday, "
    "/study delete 2026-12-01 to 2026-12-07, "
    "/study delete last session, or /study delete everything. You see what goes before anything does."
)


def _files(st: Study) -> list[dt.date]:
    out = []
    folder = st.app.paths.state / "study"
    for f in folder.glob("????-??-??.json") if folder.is_dir() else []:
        try:
            out.append(dt.date.fromisoformat(f.stem))
        except ValueError:
            continue
    return sorted(out)


def known(st: Study) -> set[str]:
    return {k.split("|")[0] for d in _files(st) for k in st.day(d)}


def _picked(st: Study, sc: dict) -> dict[str, dict[str, float]]:
    """{day: {key: seconds}} the scope covers now."""
    if sc.get("entry"):
        e = next((x for x in _load(st)["entries"] if x["id"] == sc["entry"]), None)
        if e is None:
            return {}
        key = f"{e['slug']}|manual"
        have = float(st.day(dt.date.fromisoformat(e["day"])).get(key, 0))
        n = min(have, float(e["seconds"]))
        return {e["day"]: {key: n}} if n > 0 else {}
    want = None if sc.get("days") is None else set(sc["days"])
    out: dict[str, dict[str, float]] = {}
    for d in _files(st):
        if want is not None and d.isoformat() not in want:
            continue
        rows = {
            k: float(v) for k, v in st.day(d).items() if v and (not sc.get("slug") or k.split("|")[0] == sc["slug"])
        }
        if rows:
            out[d.isoformat()] = rows
    return out


# ------------------------------------------------------------------------------------------------ in words
def _hm(seconds: float) -> str:
    m = round(seconds / 60)
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min" if m % 60 else f"{m // 60} h"


def _day(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d:%a} {d.day} {d:%b}" + (f" {d.year}" if d.year != now().year else "")


def preview(st: Study, sc: dict) -> tuple[str, float]:
    picked = _picked(st, sc)
    total = sum(v for rows in picked.values() for v in rows.values())
    if not total:
        return "There's no study time there, so there's nothing to delete.", 0
    per: dict[str, float] = {}
    for rows in picked.values():
        for k, v in rows.items():
            per[k.split("|")[0]] = per.get(k.split("|")[0], 0) + v
    days = sorted(picked)
    when = _day(days[0]) if len(days) == 1 else f"{len(days)} days, {_day(days[0])} to {_day(days[-1])}"
    top = sorted(per.items(), key=lambda kv: -kv[1])
    lines = [f"{st.name_of(k)}: {_hm(v)}" for k, v in top[:8]]
    if len(top) > 8:
        lines.append(f"and {len(top) - 8} more subjects")
    return f"{_hm(total)} of study time ({when}):\n" + "\n".join(lines), total


def offer(st: Study, text: str) -> tuple[str, list | None]:
    """The question under /study delete, the plain-English request and the AI's tool: (text, buttons)."""
    if st.setting("edit") is False:
        return "Deleting study times is off (Settings: study.edit).", None
    sc = scope(st, text)
    if isinstance(sc, str):
        return sc, None
    said, total = preview(st, sc)
    if not total:
        return said, None
    oid = uuid.uuid4().hex[:8]
    with Lock(st.app.paths.state, "study-edits"):
        d = _prune(st, _load(st))
        d["offers"] = [*d["offers"][-19:], {"id": oid, "at": now().isoformat(timespec="seconds"), "scope": sc}]
        jsave(_file(st), d)
    return f"Delete {said}", [[("Delete it", f"std:{oid}:yes"), ("Keep it", f"std:{oid}:no")]]


# ------------------------------------------------------------------------------------------------ doing it
def delete(st: Study, sc: dict) -> dict:
    """{"message", "undo" (its id, "" when nothing went)}. Only from the user's own tap or typed command."""
    with Lock(st.app.paths.state, "study-edits"):
        d = _prune(st, _load(st))
        with Lock(st.app.paths.state, "study"):  # the tracker adds under this one
            picked = _picked(st, sc)
            total = sum(v for rows in picked.values() for v in rows.values())
            if not total:
                return {"message": "There's no study time there any more, so nothing was deleted.", "undo": ""}
            gone = []
            for e in d["entries"]:
                if sc.get("entry"):
                    hit = e["id"] == sc["entry"]
                else:
                    hit = e["day"] in picked and f"{e['slug']}|manual" in picked[e["day"]]
                if hit:
                    gone.append(e)
            uid = uuid.uuid4().hex[:8]
            d["entries"] = [e for e in d["entries"] if e not in gone]
            d["undo"].append({"id": uid, "at": now().isoformat(timespec="seconds"), "removed": picked, "entries": gone})
            jsave(_file(st), d)  # the undo is kept before anything goes
            for iso, rows in picked.items():
                day = dt.date.fromisoformat(iso)
                have = st.day(day)
                for k, v in rows.items():
                    left = round(float(have.get(k, 0)) - v)
                    if left > 0:
                        have[k] = left
                    else:
                        have.pop(k, None)
                jsave(st._file(day), have)
    st.app.events.emit("study_deleted", days=len(picked), minutes=round(total / 60))
    try:
        keep = max(1, int(st.setting("undo_days") or 7))
    except (TypeError, ValueError):
        keep = 7
    return {"message": f"Deleted {_hm(total)} of study time. Undo works for {keep} days.", "undo": uid}


def undo(st: Study, uid: str) -> str:
    with Lock(st.app.paths.state, "study-edits"):
        d = _prune(st, _load(st))
        u = next((x for x in d["undo"] if x["id"] == uid), None)
        if u is None:
            return "That can't be undone any more."
        with Lock(st.app.paths.state, "study"):
            for iso, rows in u["removed"].items():
                day = dt.date.fromisoformat(iso)
                have = st.day(day)
                for k, v in rows.items():
                    have[k] = round(float(have.get(k, 0)) + v)
                jsave(st._file(day), have)
        d["undo"].remove(u)
        d["entries"] = sorted([*d["entries"], *u["entries"]], key=lambda e: e["at"])
        jsave(_file(st), d)
    total = sum(v for rows in u["removed"].values() for v in rows.values())
    st.app.events.emit("study_delete_undone", minutes=round(total / 60))
    return f"Put back {_hm(total)} of study time."


def button(st: Study, ref: str, act: str) -> str:
    """Under the question (yes, no) and under the answer (undo)."""
    if act == "undo":
        return undo(st, ref)
    if st.setting("edit") is False:
        return "Deleting study times is off (Settings: study.edit)."
    if act == "one":  # a numbered session under /study sessions: gone at once, with Undo
        return _told(st, delete(st, {"entry": ref}))
    with Lock(st.app.paths.state, "study-edits"):
        d = _prune(st, _load(st))
        o = next((x for x in d["offers"] if x["id"] == ref), None)
        if o is not None:
            d["offers"].remove(o)
            jsave(_file(st), d)
    if o is None:
        return "That question was answered already, or is too old. Ask again."
    if act != "yes":
        return "Kept; nothing was deleted."
    return _told(st, delete(st, o["scope"]))


def _told(st: Study, r: dict) -> str:
    if r["undo"]:
        st.app.notify(r["message"], kind="result", buttons=[[("Undo", f"std:{r['undo']}:undo")]], why="asked")
    return r["message"]


def listing(st: Study) -> tuple[str, list | None]:
    """/study sessions: the last logged ones, each with a button that asks before it goes."""
    rows = entries(st)
    if not rows:
        return "No sessions logged yet (they're listed from 0.10.7 on). Window time is kept per subject and day.", None
    lines = [f"{i}. {_day(e['day'])}: {st.name_of(e['slug'])}, {_hm(e['seconds'])}" for i, e in enumerate(rows, 1)]
    if st.setting("edit") is False:
        return "Logged sessions:\n" + "\n".join(lines), None
    btn = [(f"Delete {i}", f"std:{e['id']}:one") for i, e in enumerate(rows, 1)]
    return "Logged sessions:\n" + "\n".join(lines), [btn[i : i + 4] for i in range(0, len(btn), 4)]
