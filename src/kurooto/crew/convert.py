"""An existing project into threads, and back (0.13.0).

Converting adds a main chat and calls the project's chats threads. Nothing is copied, moved or deleted: they are the
same chats, with everything said in them, and the instructions, files and memory aren't touched. Back is the same the
other way: the threads are plain chats again, the main chat stays as one of them, and converting again picks up where
it was."""

from __future__ import annotations

from typing import TYPE_CHECKING

from kurooto import crew

if TYPE_CHECKING:
    from kurooto.app import App

NEEDS = "Threads are off: turn on Project threads on the Features page (it needs Phone calls, whose chats they are)."


def preview(app: App, slug: str) -> dict:
    """What converting would do, before it's done."""
    from kurooto.core import projectspace

    ss = app.modules["calls"].sessions
    st = projectspace.read(app, slug)
    main = crew.load(app, slug)["main"]
    chats = [r for r in ss._load()["sessions"].values()
             if str(r.get("project") or "") == slug and not r.get("fresh") and r["id"] != main]  # fmt: skip
    return {
        "slug": slug, "title": crew.title(app, slug), "on": crew.load(app, slug)["on"],
        "chats": [str(r.get("title") or "Chat") for r in chats],
        "files": len(st["files"]), "links": len(st["links"]),
        "instructions": bool(projectspace.instructions(app, slug)),
    }  # fmt: skip


def text(app: App, slug: str) -> str:
    p = preview(app, slug)
    n = len(p["chats"])
    names = ", ".join(p["chats"][:6]) + (f" and {n - 6} more" if n > 6 else "")
    chats = f"Its {n} chat{'s' if n != 1 else ''} become{'s a thread' if n == 1 else ' threads'} with " \
            f"everything in {'them' if n != 1 else 'it'}: {names}." if n else "It has no chats yet."  # fmt: skip
    return (
        f"{p['title']} with threads:\n- It gets a main chat, which answers you, passes messages to threads and starts "
        f"new ones.\n- {chats}\n- Its instructions, memory and {p['files']} file{'s' if p['files'] != 1 else ''} stay "
        "as they are.\n\nThe old way is one tap back, with everything in it."
    )


def buttons(slug: str) -> list:
    return [[("Convert", f"ptc:{slug}:go"), ("Not now", f"ptc:{slug}:no")]]


def do(app: App, slug: str) -> str:
    from kurooto.core import projectspace
    from kurooto.crew import threads

    if not crew.on(app):
        return NEEDS
    rec = projectspace.projects(app).get(slug)
    if rec is None:
        return "There's no such project."
    if crew.load(app, slug)["on"]:
        return f"{rec['title']} has threads already."
    projectspace.ensure(app, rec)
    crew.change(app, slug, lambda d: d.update(on=True))
    if not threads.main(app, slug):
        crew.change(app, slug, lambda d: d.update(on=False))
        return "There's no room for its main chat: delete a chat first."
    crew.change(app, slug, lambda d: [d["threads"].setdefault(k, threads.blank()) for k in crew.sessions(app, slug)])
    app.events.emit("project_converted", threads=len(crew.sessions(app, slug)))
    _tell(app)
    n = len(crew.sessions(app, slug))
    return f"{rec['title']} has a main chat now" + (f", and its {n} chat{'s are threads' if n > 1 else ' is a thread'}."
                                                    if n else ".")  # fmt: skip


def back(app: App, slug: str) -> str:
    name = crew.title(app, slug)
    if not crew.load(app, slug)["on"]:
        return f"{name} is the old way already."
    crew.change(app, slug, lambda d: d.update(on=False))
    app.events.emit("project_converted_back")
    _tell(app)
    return f"{name} is the old way again: every thread is a chat, with everything in it."


def every(app: App) -> str:
    from kurooto.core import projectspace

    if not crew.on(app):
        return NEEDS
    todo = [s for s in projectspace.projects(app) if not crew.load(app, s)["on"]]
    if not todo:
        return "Every project has threads already."
    names = [crew.title(app, s) for s in todo if "main chat now" in do(app, s)]
    return f"Converted {len(names)}: {', '.join(names)}." if names else "None could be converted."


def _tell(app: App) -> None:
    calls = app.modules["calls"]
    calls.chat.live("threads")
    calls.sessions.push()
