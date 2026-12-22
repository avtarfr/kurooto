"""The dashboard's Projects page (0.10.0, projects.chat.on; static/projects.js): each project's instructions, files,
linked folders, memory, chats and switches (core/projectspace.py), the same as /project does in a chat.

Everything here is behind the dashboard's key and Host check like the rest of /api; nothing leaves this computer. A
file dropped on the page goes up first in parts through the Chat page's own upload (chat_api.upload: at most 4 MB a
request, 20 MB a file, kept in <state>/chat-files under a name made there), then projects/file/add files it into the
project (a text file in your notes, the rest in the files folder: see core/projectspace.py) and takes that temporary
copy away. Removing a file or a project goes to a trash for 30 days and answers with the id its Undo needs.

GET projects: {on, name, projects: [{slug, title, folder, files, links, memory, instructions, chats}], attach, chats}.
GET projects/one?project=SLUG: {project: {slug, title, folder, instructions, instructions_file, instructions_cap,
files, links, memory, locked, settings, chats, trash}}.
POST projects/new {name}, projects/instructions {project, text}, projects/upload {part, parts, size, name, data, id?},
projects/file/add {project, id, pin?}, projects/file/remove {project, name}, projects/file/restore {project, id},
projects/file/pin {project, name, on}, projects/link {project, path}, projects/unlink {project, path},
projects/memory/add {project, text}, projects/memory/edit {project, id, text}, projects/memory/forget {project, id},
projects/settings {project, key, value}, projects/delete {project}, projects/undelete {ref},
projects/chat {project}: a new chat in the project (the phone app's chat, so Phone calls must be on)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from kurooto import crew
from kurooto.core import layout, ledger
from kurooto.core import projectspace as ps
from kurooto.web import chat_api

if TYPE_CHECKING:
    from kurooto.app import App

GETS = ("projects", "projects/one")
POSTS = (
    "projects/new",
    "projects/instructions",
    "projects/upload",
    "projects/file/add",
    "projects/file/remove",
    "projects/file/restore",
    "projects/file/pin",
    "projects/link",
    "projects/unlink",
    "projects/memory/add",
    "projects/memory/edit",
    "projects/memory/forget",
    "projects/settings",
    "projects/delete",
    "projects/undelete",
    "projects/chat",
    "projects/threads",  # (0.13.0) threads: {act, project, ...} (crew/acts.py)
)
OFF = "Projects with their own context are off (Settings: projects.chat.on)."
NO_CHATS = "A chat in a project is the phone app's chat on this computer: turn on Phone calls in Features first."


def _sessions(app: App):
    calls = app.modules.get("calls")
    if calls is None or not app.is_on("calls") or not hasattr(calls, "sessions") or not calls.sessions.on():
        return None
    return calls.sessions


def _chats(app: App, slug: str) -> list[dict]:
    ss = _sessions(app)
    if ss is None:
        return []
    try:
        return [
            {"id": r["id"], "title": r.get("title") or "New chat", "updated": r.get("updated") or 0}
            for r in ss.listing()
            if r.get("project") == slug
        ]
    except Exception:
        return []


def _row(app: App, rec: dict) -> dict:
    st = ps.read(app, rec["slug"])
    return {
        "slug": rec["slug"],
        "title": rec["title"],
        "folder": rec.get("folder") or "",
        "files": len(st["files"]),
        "links": len(st["links"]),
        "memory": len(ps.memory(app, rec["slug"])) if ps.memory_on(app) else 0,
        "instructions": bool(ps.instructions(app, rec["slug"])),
        "chats": len(_chats(app, rec["slug"])),
        "threads": crew.active(app, rec["slug"]),  # (0.13.0) a main chat and threads
    }


def _one(app: App, rec: dict) -> dict:
    slug = rec["slug"]
    st = ps.read(app, slug)
    mem = ps.memory(app, slug) if ps.memory_on(app) else []
    return {
        "slug": slug,
        "title": rec["title"],
        "folder": rec.get("folder") or "",
        "instructions": ps.instructions(app, slug),
        "instructions_file": layout.shown(app, ps.instructions_file(app, slug)),
        "instructions_cap": ps.instructions_cap(app),
        "files": [
            {
                "name": e["name"],
                "where": e.get("where") or "files",
                "size": int(e.get("size") or 0),
                "kind": e.get("kind") or "file",
                "summary": e.get("summary") or "",
                "pinned": bool(e.get("pinned")),
                "sensitive": bool(e.get("sensitive")),
                "added": str(e.get("added") or "")[:10],
            }
            for e in st["files"]
        ],
        "links": [{"label": x["label"], "path": x["path"]} for x in st["links"]],
        "memory": [{"id": r["id"], "text": r["text"], "at": r["at"], "via": r.get("via") or ""} for r in mem],
        "memory_on": ps.memory_on(app),
        "locked": ledger.locked(app),
        "settings": st["settings"],
        "chats": _chats(app, slug),
        "threads": _threads(app, slug),
        "trash": [{"id": t["id"], "name": t["entry"]["name"]} for t in st["trash"]],
    }


def _threads(app: App, slug: str) -> dict:
    """(0.13.0) The overview of a project with threads, or what converting it would do; {} with them off."""
    from kurooto.crew import convert, view

    if not crew.on(app):
        return {}
    if crew.active(app, slug):
        return view.page(app, slug)
    return {"on": False, "preview": convert.text(app, slug)}


def _rec(app: App, b: dict) -> dict | None:
    return ps.find(app, str(b.get("project") or ""))


def get(app: App, path: str, q: dict) -> tuple[int, dict]:
    if not ps.on(app):
        return 200, {"ok": True, "on": False, "note": OFF}
    if path == "projects/one":
        rec = ps.find(app, str(q.get("project") or ""))
        if rec is None:
            return 404, {"ok": False, "note": "There's no such project."}
        ps.purge_trash(app, rec["slug"])
        return 200, {"ok": True, "project": _one(app, rec)}
    rows = sorted(ps.projects(app).values(), key=lambda r: r["title"].lower())
    return 200, {
        "ok": True,
        "on": True,
        "name": app.name or "Kurooto",
        "projects": [_row(app, r) for r in rows],
        "attach": {"on": chat_api.attach_on(app), "max": chat_api.FILE_MAX, "part": chat_api.PART},
        "chats": _sessions(app) is not None,
        "threads": {
            "on": crew.on(app),
            "left": sum(not crew.active(app, r["slug"]) for r in rows) if crew.on(app) else 0,
        },
    }


def post(app: App, path: str, b: dict) -> tuple[int, dict]:
    if not ps.on(app):
        return 403, {"ok": False, "off": True, "note": OFF}
    if path == "projects/new":
        rec, said = ps.create(app, str(b.get("name") or ""))
        return (200, {"ok": True, "project": rec["slug"], "note": said}) if rec else (400, {"ok": False, "note": said})
    if path == "projects/upload":  # the Chat page's chunked upload: kept for a moment in <state>/chat-files
        return chat_api.upload(app, b)
    if path == "projects/undelete":
        return 200, {"ok": True, "note": ps.undelete_project(app, str(b.get("ref") or ""))}
    if path == "projects/threads":
        from kurooto.crew import acts

        return 200, acts.act(app, b)
    rec = _rec(app, b)
    if rec is None:
        return 404, {"ok": False, "note": "There's no such project."}
    slug = rec["slug"]
    if path == "projects/instructions":
        ok, said = ps.set_instructions(app, rec, str(b.get("text") or ""))
        return (200 if ok else 400), {"ok": ok, "note": said}
    if path == "projects/file/add":
        files, no = chat_api.attached(app, [str(b.get("id") or "")])
        if no:
            return no
        f, card = files[0]
        r = ps.add_file(app, rec, f, name=card.get("name") or f.name, pin=bool(b.get("pin")))
        if r.get("ok"):
            f.unlink(missing_ok=True)  # the upload's temporary copy; the project has its own
        return (200 if r["ok"] else 400), {"ok": r["ok"], "note": r["note"], "name": r.get("name", "")}
    if path == "projects/file/remove":
        ok, said, ref = ps.remove_file(app, rec, str(b.get("name") or ""))
        return (200 if ok else 404), {"ok": ok, "note": said, "undo": ref}
    if path == "projects/file/restore":
        return 200, {"ok": True, "note": ps.restore_file(app, slug, str(b.get("id") or ""))}
    if path == "projects/file/pin":
        ok, said = ps.pin_file(app, rec, str(b.get("name") or ""), bool(b.get("on")))
        return (200 if ok else 404), {"ok": ok, "note": said}
    if path == "projects/link":
        ok, said = ps.link_folder(app, rec, str(b.get("path") or ""))
        return (200 if ok else 400), {"ok": ok, "note": said}
    if path == "projects/unlink":
        ok, said = ps.unlink_folder(app, rec, str(b.get("path") or ""))
        return (200 if ok else 404), {"ok": ok, "note": said}
    if path == "projects/memory/add":
        rid, said = ps.remember(app, rec, str(b.get("text") or ""), via="you")
        return (200 if rid else 400), {"ok": bool(rid), "note": said, "id": rid}
    if path in ("projects/memory/edit", "projects/memory/forget"):
        try:
            rid = int(b.get("id"))
        except (TypeError, ValueError):
            return 400, {"ok": False, "note": "Which line?"}
        if path.endswith("forget"):
            ok, said = ps.forget_memory(app, slug, rid)
        else:
            ok, said = ps.edit_memory(app, slug, rid, str(b.get("text") or ""))
        return (200 if ok else 400), {"ok": ok, "note": said}
    if path == "projects/settings":
        key = str(b.get("key") or "")
        if key not in ps.SETTINGS:
            return 400, {"ok": False, "note": "That isn't a project setting."}
        ps.set_setting(app, rec, key, bool(b.get("value")))
        return 200, {"ok": True, "settings": ps.read(app, slug)["settings"]}
    if path == "projects/delete":
        said, undo = ps.delete_project(app, rec)
        return 200, {"ok": True, "note": said, "undo": undo}
    if path == "projects/chat":
        ss = _sessions(app)
        if ss is None:
            return 200, {"ok": False, "note": NO_CHATS}
        sid = uuid.uuid4().hex[:16]
        ok, note = ss.new(sid, "", project=slug)
        return (200 if ok else 400), {"ok": ok, "note": note, "session": sid if ok else ""}
    return 404, {"error": "not found"}
