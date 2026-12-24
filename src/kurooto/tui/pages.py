"""What each page of the screen shows, worked out from the dashboard's own data: plain functions from what the API said
to rows (a list on the left) with their details and buttons (on the right). Nothing here draws or asks for anything."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

# key, what it says, the letter Alt opens it with (the dashboard's own letters)
PAGES = (
    ("chat", "chat", "h"),
    ("today", "today", "t"),
    ("activity", "activity", "a"),
    ("jobs", "jobs", "j"),
    ("schedule", "schedule", "c"),
    ("features", "features", "f"),
    ("plugins", "plugins", "l"),
    ("settings", "settings", "s"),
    ("projects", "projects", "o"),
    ("memory", "memory", "m"),
    ("waiting", "waiting", "w"),
)
AWAY = "Kurooto isn't running, so there's nothing to show here."
EMPTY = {
    "activity": "Nothing has happened yet.",
    "jobs": "No AI requests yet. Ask something in chat.",
    "schedule": "Nothing is planned.",
    "features": "No features found.",
    "plugins": "No plugins yet. In chat: /build a dice roller into yourself",
    "settings": "No settings to show.",
    "projects": "No projects yet. In chat: /project new Thesis",
    "memory": "Nothing kept about you yet.",
    "waiting": "Nothing waits for you.",
}


@dataclass
class Act:
    """A button: what it says and what it posts. ask: a question first, its answer in body[into]; pick: a list to
    choose that answer from; sure: a yes or no first. go: a page, a chat or a link, instead of a post."""

    label: str
    path: str = ""
    body: dict = field(default_factory=dict)
    ask: str = ""
    into: str = ""
    value: object = ""
    pick: list = field(default_factory=list)
    sure: str = ""
    go: tuple = ()
    kind: str = "text"  # what the typed answer is: text, number or json


@dataclass
class Row:
    id: str
    title: str
    note: str = ""
    mark: str = ""
    tone: str = "dim"  # the mark's colour, by palette name
    detail: str = ""  # Markdown
    acts: list[Act] = field(default_factory=list)
    head: bool = False  # a heading in the list: nothing to pick


def plain(s) -> str:
    """Text of someone's own, safe inside Markdown."""
    out = str(s or "")
    for c in ("\\", chr(96), "*", "_", "[", "]", "<", ">", "#", "|"):
        out = out.replace(c, "\\" + c)
    return out


def clip(s, n: int) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def words(kind: str) -> str:
    return str(kind or "").replace("_", " ").replace(".", " ").strip()


def ago(at: float, now: float | None = None) -> str:
    s = max(0, (time.time() if now is None else now) - (at or 0))
    for size, unit in ((86400, "d"), (3600, "h"), (60, "min")):
        if s >= size:
            return f"{int(s // size)} {unit} ago"
    return "just now"


def clock(at: float) -> str:
    """14:05 today, Tue 14:05 this week, 3 Jan 14:05 otherwise."""
    if not at:
        return ""
    t, n = time.localtime(at), time.localtime()
    hm = time.strftime("%H:%M", t)
    if t[:3] == n[:3]:
        return hm
    if abs(at - time.time()) < 6 * 86400:
        return time.strftime("%a ", t) + hm
    return f"{t.tm_mday} " + time.strftime("%b ", t) + hm


FIGURES = {
    "0": "█▀█ █ █ ▀▀▀", "1": "▀█   █  ▀▀▀", "2": "▀▀█ █▀▀ ▀▀▀", "3": "▀▀█  ▀█ ▀▀▀", "4": "█ █ ▀▀█   ▀",
    "5": "█▀▀ ▀▀█ ▀▀▀", "6": "█▀▀ █▀█ ▀▀▀", "7": "▀▀█   █   ▀", "8": "█▀█ █▀█ ▀▀▀", "9": "█▀█ ▀▀█ ▀▀▀",
}  # fmt: skip


def figures(hm: str) -> list[str]:
    """14:05 in figures three lines high."""
    rows = []
    for i in range(3):
        rows.append(" ".join(FIGURES[c][i * 4 : i * 4 + 3] if c in FIGURES else "▄▄ "[i] for c in hm))
    return rows


def match(rows: list[Row], q: str) -> list[Row]:
    """The rows with every word of q somewhere in them; headings go while you search."""
    ws = q.lower().split()
    if not ws:
        return rows
    hits = [r for r in rows if not r.head and all(w in f"{r.title} {r.note} {r.id} {r.detail}".lower() for w in ws)]
    return sorted(hits, key=lambda r: not all(w in r.title.lower() for w in ws))  # those named so come first


# --------------------------------------------------------------------------------------------------- the pages
def features(state: dict) -> list[Row]:
    out = []
    for m in sorted(state.get("modules") or [], key=lambda m: str(m.get("title") or "").lower()):
        on, ready = bool(m.get("on")), bool(m.get("ready"))
        lines = [f"## {plain(m['title'])}", plain(m.get("description")), f"**Your data.** {plain(m.get('privacy'))}"]
        if m.get("why"):
            lines.append(f"**Before it can run.** {plain(m['why'])}")
        if m.get("requires"):
            names = {x["id"]: x["title"] for x in state.get("modules") or []}
            lines.append("**Needs.** " + plain(", ".join(names.get(r) or words(r) for r in m["requires"])))
        acts = [
            Act("Turn off", "modules/disable", {"id": m["id"]})
            if on
            else Act("Turn on", "modules/enable", {"ids": [m["id"]]})
        ]
        if m.get("setup") and not ready:
            acts.append(Act("Set up", "modules/setup", {"id": m["id"]}))
        note = "on" if on else "off"
        if on and not ready:
            note = "on, needs setting up"
        tone = "ok" if on and ready else "warn" if on else "dim"
        out.append(Row(m["id"], m["title"], note, "●" if on else "○", tone, "\n\n".join(lines), acts))
    return out


def plugins(addons: dict, builds: dict) -> list[Row]:
    out = []
    linked = addons.get("linked") or []
    if linked:
        out.append(Row("h-yours", "Yours", head=True))
    kept = {k.get("name") for k in addons.get("kept") or []}
    for a in sorted(linked, key=lambda a: str(a.get("title") or a["name"]).lower()):
        c = a.get("card") or {}
        lines = [
            f"## {plain(a.get('title') or a['name'])}",
            plain(c.get("description")),
            f"**Version** {plain(c.get('version'))}, updated {ago(a.get('updated') or 0)}",
        ]
        if a.get("problem"):
            lines.append(f"**Problem.** {plain(a['problem'])}")
        if c.get("hosts"):
            lines.append("**Reaches** " + plain(", ".join(map(str, c["hosts"]))))
        lines.append(f"**From** {plain(a.get('url'))}")
        acts = [Act("Remove", "addons/remove", {"name": a["name"]}, sure=f"Remove {a.get('title') or a['name']}?")]
        if a["name"] in kept:
            acts.append(Act("Undo last update", "addons/undo", {"name": a["name"]}))
        bad = bool(a.get("problem"))
        out.append(
            Row(
                "p-" + a["name"],
                a.get("title") or a["name"],
                "has a problem" if bad else str(c.get("version") or ""),
                "●",
                "bad" if bad else "ok",
                "\n\n".join(lines),
                acts,
            )
        )
    making = [b for b in builds.get("builds") or [] if b.get("state") != "added"]
    if making:
        out.append(Row("h-making", "Being built", head=True))
    for b in making:
        detail = f"## {plain(b.get('title'))}\n\n{plain(b.get('text') or b.get('status'))}"
        out.append(
            Row("b-" + b["id"], b.get("title") or b.get("name") or "", str(b.get("status") or ""), "◐", "warn", detail)
        )
    more = [o for o in addons.get("official") or [] if not o.get("have")]
    if more:
        out.append(Row("h-more", "Official, not added", head=True))
    for o in more:
        lines = [f"## {plain(o['title'])}", plain(o.get("line"))]
        if o.get("needs"):
            lines.append(f"**Needs.** {plain(o['needs'])}")
        lines.append("Adding one shows its card first: what it runs and what it can reach.")
        out.append(
            Row(
                "o-" + o["name"],
                o["title"],
                "",
                "○",
                "dim",
                "\n\n".join(lines),
                [Act("Add on the dashboard", go=("web",))],
            )
        )
    return out


def _flat(values: dict, known: dict, at: str) -> list[tuple[str, object]]:
    """The settings in a section as dotted names; a group of settings the guide knows one by one is opened up."""
    out = []
    for k, v in values.items():
        name = f"{at}.{k}"
        if isinstance(v, dict) and name not in known and any(x.startswith(name + ".") for x in known):
            out += _flat(v, known, name)
        else:
            out.append((name, v))
    return out


def shown(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if v in ("", None, [], {}):
        return "empty"
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def settings(sections: list[dict], guide: dict) -> list[Row]:
    """Every setting, A to Z, each with what it does, the values it takes and the format to type them in."""
    known, out = guide.get("settings") or {}, []
    for s in sections:
        choices = s.get("choices") or {}
        for key, v in _flat(s.get("values") or {}, known, s["section"]):
            g = known.get(key) or {}
            if not g:  # nothing explains it: not a setting to change by hand
                continue
            name, pick = g.get("name") or words(key), choices.get(key.partition(".")[2]) or []
            lines = [f"## {plain(name)}", g.get("tip") or "", f"**Now** {plain(shown(v))}"]
            for label, part in (
                ("What it does", "what"),
                ("Values", "values"),
                ("Format", "format"),
                ("Usually", "default"),
                ("When to change it", "when"),
                ("Cost", "cost"),
                ("Needs", "needs"),
            ):
                if g.get(part):
                    lines.append(f"**{label}** {g[part]}")
            lines.append(chr(96) + key + chr(96))
            hint = g.get("format") or g.get("values") or g.get("tip") or ""
            if isinstance(v, bool):
                acts = [Act("Turn off" if v else "Turn on", "settings", {"key": key, "value": not v})]
            elif pick:
                acts = [Act("Change", "settings", {"key": key}, ask=name, into="value", value=v, pick=pick)]
            else:
                kind = "number" if isinstance(v, int | float) else "text" if isinstance(v, str) else "json"
                now = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
                acts = [
                    Act("Change", "settings", {"key": key}, ask=f"{name}\n{hint}", into="value", value=now, kind=kind)
                ]
            if key.partition(".")[2] in (s.get("defaults") or {}):
                acts.append(Act("Reset", "settings", {"key": key, "reset": True}))
            tone = ("ok" if v else "dim") if isinstance(v, bool) else "accent-text"
            mark = ("●" if v else "○") if isinstance(v, bool) else "·"
            out.append(Row(key, name, clip(shown(v), 26), mark, tone, "\n\n".join(x for x in lines if x), acts))
    return sorted(out, key=lambda r: r.title.lower())


STATUS = {
    "queued": ("◌", "dim"),
    "running": ("◐", "warn"),
    "done": ("●", "ok"),
    "failed": ("●", "bad"),
    "cancelled": ("○", "dim"),
}


def step(s) -> str:
    """One thing a running request did, in a line."""
    if isinstance(s, dict):
        args = s.get("args")
        first = next((str(v) for v in args.values() if v), "") if isinstance(args, dict) else str(args or "")
        return clip(f"{words(s.get('name'))} {first}", 90)
    return clip(s, 90)


def jobs(body: dict) -> list[Row]:
    out = []
    for j in body.get("jobs") or []:
        mark, tone = STATUS.get(j.get("status"), ("●", "dim"))
        lines = [
            f"## {plain(j.get('title'))}",
            f"**{str(j.get('status') or '').capitalize()}** {clock(j.get('created') or 0)}",
        ]
        who = " ".join(x for x in (j.get("brain"), j.get("model"), j.get("effort")) if x)
        if who:
            lines.append(f"**Answered by** {plain(who)}")
        if j.get("seconds"):
            lines.append(f"**Took** {round(j['seconds'])} s")
        if j.get("verdict"):
            lines.append(plain(j["verdict"]))
        if j.get("receipt"):
            lines.append(plain(j["receipt"]))
        steps = [step(s) for s in j.get("steps") or []]
        if steps:
            lines.append("**So far**\n\n" + "\n".join(f"- {plain(s)}" for s in steps if s))
        acts = []
        if j.get("status") in ("queued", "running"):
            acts.append(Act("Stop it", "jobs/cancel", {"id": str(j["id"])}))
        if j.get("status") == "queued":
            acts.append(Act("Run next", "jobs/first", {"id": str(j["id"])}))
        out.append(
            Row(
                f"j-{j['id']}",
                clip(j.get("title"), 80),
                clock(j.get("created") or 0),
                mark,
                tone,
                "\n\n".join(lines),
                acts,
            )
        )
    return out


def schedule(body: dict) -> list[Row]:
    out = []
    for i, s in enumerate(sorted(body.get("schedule") or [], key=lambda s: s.get("when") or 0)):
        detail = f"## {plain(s.get('what'))}\n\n**Next** {clock(s.get('when') or 0)}"
        detail += f"\n\n**From** {plain(words(s.get('module')))}" if s.get("module") else ""
        out.append(Row(f"s-{i}", str(s.get("what") or ""), clock(s.get("when") or 0), "·", "accent-text", detail))
    return out


SKIP = {"t", "ts", "kind", "cell", "pid"}


def event_line(e: dict) -> str:
    more = next(
        (e[k] for k in ("title", "what", "name", "text", "key", "reason") if isinstance(e.get(k), str) and e[k]), ""
    )
    return clip(words(e.get("kind")) + (f": {more}" if more else ""), 90)


def activity(events: list[dict]) -> list[Row]:
    out = []
    for i, e in enumerate(reversed(events)):
        facts = [
            f"- **{plain(words(k))}** {plain(clip(v, 300))}"
            for k, v in e.items()
            if k not in SKIP and v not in ("", None)
        ]
        detail = (
            f"## {plain(words(e.get('kind')))}\n\n{plain(str(e.get('ts') or '').replace('T', ' '))}\n\n"
            + "\n".join(facts)
        )
        out.append(Row(f"e-{i}", event_line(e), str(e.get("ts") or "")[11:16], "·", "accent-text", detail))
    return out


def projects(got: dict, sessions: list[dict]) -> list[Row]:
    out = []
    for p in got.get("projects") or []:
        mine = [s for s in sessions if s.get("project") == p["slug"]]
        lines = [f"## {plain(p['title'])}"]
        counts = [
            (p.get("files"), "file"),
            (p.get("links"), "link"),
            (p.get("memory"), "thing remembered"),
            (len(mine), "chat"),
        ]
        said = [
            f"{n} {w if n == 1 else w.replace('thing ', 'things ') if 'thing' in w else w + 's'}"
            for n, w in counts
            if n
        ]
        lines.append(", ".join(said) or "Empty so far.")
        if p.get("folder"):
            lines.append(f"**Folder** {plain(p['folder'])}")
        if mine:
            lines.append("**Chats**\n\n" + "\n".join(f"- {plain(s.get('title') or 'New chat')}" for s in mine))
        if p.get("threads"):
            acts = [
                Act("Open its main chat", "projects/threads", {"act": "main", "project": p["slug"]}, go=("answer",))
            ]
        else:
            acts = [Act("New chat in it", go=("new", p["slug"]))]
        out.append(
            Row(
                "p-" + p["slug"],
                p["title"],
                "threads" if p.get("threads") else "",
                "●",
                "accent-text",
                "\n\n".join(lines),
                acts,
            )
        )
    return out


def memory(got: dict) -> list[Row]:
    out: list[Row] = []

    def group(name: str, rows: list) -> None:
        if rows:
            out.append(Row("h-" + name, f"{name} ({len(rows)})", head=True))
        for i, r in enumerate(rows):
            r = r if isinstance(r, dict) else {"text": r}
            text = str(r.get("text") or r.get("title") or r.get("name") or "")
            detail = plain(text) + (f"\n\n**From** {plain(r['from'])}" if r.get("from") else "")
            out.append(Row(f"{name}-{i}", clip(text, 120), "", "·", "accent-text", detail))

    group("What you told it", (got.get("ledger") or {}).get("rows") or [])
    group("Open threads", got.get("threads") or [])
    group("Worked out", got.get("inferred") or [])
    group("Learned", got.get("learned") or [])
    group("Not interested", got.get("not_interested") or [])
    group("Its model of you", (got.get("model") or {}).get("rows") or [])
    return out


def waiting(chat: dict, held: dict) -> list[Row]:
    """What waits for you: questions and buttons from the chat, the AI's changes, and what's being held back."""
    out = []
    for it in chat.get("waiting") or []:
        acts = [
            Act(b["label"], go=("web", b["url"]))
            if b.get("url")
            else Act(b["label"], "chat/answer", {"item": it["id"], "button": i})
            for i, b in enumerate(it.get("buttons") or [])
        ]
        if it.get("reply"):
            acts.append(Act("Reply", "chat/answer", {"item": it["id"]}, ask=clip(it.get("text"), 300), into="answer"))
        acts.append(Act("Dismiss", "chat/answer", {"item": it["id"], "dismiss": True}))
        name = it.get("title") if it.get("title") not in ("", None, "Kurooto") else it.get("text")
        out.append(
            Row("w-" + it["id"], clip(name, 90), clock(it.get("at") or 0), "●", "warn", str(it.get("text") or ""), acts)
        )
    if held.get("proposals"):
        n = held["proposals"]
        s = "change" if n == 1 else "changes"
        said = f"## {n} {s} to look at\n\nThe AI made them; nothing is applied until you say so."
        out.append(
            Row("proposals", f"{n} {s} to look at", "", "●", "warn", said,
                [Act("Open them on the dashboard", go=("web", "proposals"))])
        )  # fmt: skip
    for i, h in enumerate(held.get("held") or []):
        h = h if isinstance(h, dict) else {"text": h}
        out.append(
            Row(
                f"h-{i}",
                clip(h.get("text") or h.get("title"), 90),
                "held",
                "○",
                "dim",
                plain(h.get("text") or h.get("title")),
            )
        )
    return out


def coming(board: dict) -> list[dict]:
    """What's still to come today; Kurooto's own housekeeping ("health: daily") stays on the Schedule page."""
    items = (board.get("today") or {}).get("items") or []
    chore = [i for i in items if i.get("kind") == "job" and ": " in str(i.get("what"))]
    return [i for i in items if i not in chore and i.get("state") != "done"]


def today(got: dict, board: dict) -> str:
    """The day, as Markdown."""
    out = [f"## {plain(got.get('day') or time.strftime('%A %d %B'))}"]
    items = coming(board)
    if items:
        rows = [f"- **{plain(i.get('at'))}** {plain(i.get('what'))}" for i in items]
        out.append("\n".join(rows))
    else:
        out.append("Nothing is planned for today.")
    if got.get("plan"):
        out += ["### The plan", str(got["plan"])]
    due = board.get("deadlines") or []
    if due:
        out += [
            "### Due",
            "\n".join(
                f"- {plain(d.get('what') or d.get('title'))} {plain(d.get('when') or d.get('due'))}" for d in due
            ),
        ]
    asks = got.get("questions_full") or []
    if asks:
        out += [
            "### It would like to know",
            "\n".join(f"- {plain(q.get('text') if isinstance(q, dict) else q)}" for q in asks),
        ]
    if got.get("journal"):
        out += [
            "### Journal",
            "\n".join(f"- {plain(j.get('text') if isinstance(j, dict) else j)}" for j in got["journal"]),
        ]
    out.append("*Add to it from chat: a reminder, a deadline or a journal line, in your own words.*")
    return "\n\n".join(out)


# ----------------------------------------------------------------------------------------------- the chats list
STATE = {
    "working": ("◐", "warn"),
    "waiting": ("●", "warn"),
    "ready": ("●", "ok"),
    "idle": ("○", "dim"),
    "done": ("○", "dim"),
}


def chats(lst: dict) -> list[Row]:
    """The chats, grouped as the dashboard has them: the Agent chat, projects with their threads, then the rest."""
    ses, tools, busy = lst.get("sessions") or [], lst.get("tools") or {}, set(lst.get("working") or [])
    out, used = [], set()

    def one(r: dict, name: str = "", thread: bool = False) -> Row:
        used.add(r["id"])
        mark, tone = STATE.get(r.get("state") or "idle", ("○", "dim")) if thread else ("", "dim")
        if r["id"] in busy:
            mark, tone = "◐", "warn"
        note = str(min(r.get("unread") or 0, 99) or "")
        return Row(r["id"], name or r.get("title") or "New chat", note, mark, tone)

    if tools.get("agent"):
        boss = next((r for r in ses if r.get("role") == "agent"), None)
        out.append(one(boss, "Agent") if boss else Row("boss:", "Agent"))
        out += [
            one(r, thread=True)
            for r in ses
            if r.get("role") == "thread" and not r.get("project") and r.get("state") != "done"
        ]
    for p in lst.get("projects") or []:
        if not p.get("threads"):
            continue
        mine = [r for r in ses if r.get("project") == p["slug"] and r.get("role")]
        used |= {r["id"] for r in mine}
        out.append(Row("h-" + p["slug"], p["title"], head=True))
        boss = next((r for r in mine if r["role"] == "main"), None)
        out.append(one(boss, "Main chat") if boss else Row("boss:" + p["slug"], "Main chat"))
        out += [one(r, thread=True) for r in mine if r["role"] == "thread" and r.get("state") != "done"]
    rest = [r for r in ses if r["id"] not in used and not r.get("archived") and r.get("role") != "thread"]
    if out and rest:
        out.append(Row("h-chats", "Chats", head=True))
    return out + [one(r) for r in rest]
