"""The dashboard's Chat page (0.8.14, look.chat_page): the phone app's chat on this computer. The same chats
("sessions") and the same messages as the app (modules/calls/chat.py keeps them in <state>/calls/chat.json), the
questions under the app's "Waiting for you" (calls/phone.py), and a box to write in the open chat. What you write
here is handled exactly as a message typed in the app (PhoneChat.typed), a button or an answer goes the same way as a
tap in the app (PhoneChat.press, PhoneApp.act), so a question settles everywhere at once. New messages reach the open
page live as {"t": "chat", ...} on the dashboard's stream (PhoneChat.live).

Everything here is behind the dashboard's key and Host check like the rest of /api; nothing new leaves this computer
(your phones hear what you write and tap through your call line, as they do when you use the app).

Attachments (0.9.0, dashboard.chat_attach): a picture pasted or dropped on the page, or a file picked with its
paperclip, goes up first in parts (chat/upload: the dashboard takes at most 4 MB a request, web/server.py) and is kept
in Kurooto's own state (<state>/chat-files, core/places.py chat_files; never your notes) under a name made here, with
the time and a random id, never a path from the page. Then chat/send names it by that id, and it goes with the
message as a file sent from the phone does (PhoneChat._yours: Incoming.files), so the chat's AI is told where it is
and gets a picture as a picture (modules/chat.py: Task.images). Limits as Telegram's: a file up to 20 MB, at most 10 to
a message. A picture is told by its first bytes, not its name: it's saved with the suffix of what it really is, and a
file named like a picture that isn't one is refused.

GET chat: {on, name, sessions (with unread and, 0.10.0, project and project_title), working, waiting, switches,
attach, projects: [{slug, title}] (the projects a chat can be in; none with projects.chat.on off)}. GET
chat/thread?session=ID[&limit=N] [&before=MSG][&around=MSG]: {session, msgs, more} (more: older ones can be asked for
with before=). POST chat/send {session, text, reply?, files?: [id]}, chat/upload {part, parts, size, name, data
(base64), id (after the first part)}, chat/button {msg, n}, chat/answer {item, answer | button | dismiss}, chat/op
{op, ...} (the app's session and message ops: read, session.new / rename / delete / pin / project, msg.edit / delete /
pin; session.new takes `project`, session.project sets or clears one)."""

from __future__ import annotations

import base64
import binascii
import datetime as dt
import mimetypes
import re
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto import crew
from kurooto.core.clock import now
from kurooto.core.places import chat_files
from kurooto.core.state import owner_only
from kurooto.modules.calls.chat import PAGE
from kurooto.providers.openai_compat import PICTURE_TYPES

if TYPE_CHECKING:
    from kurooto.app import App

GETS = (
    "chat",
    "chat/thread",
    "chat/search",
    "chat/export",
    "chat/prompts",
    "chat/prompt",
    "chat/commands",
    "chat/inspect",
)
POSTS = (
    "chat/send",
    "chat/button",
    "chat/answer",
    "chat/op",
    "chat/upload",
    "chat/handoff",
    "chat/artifact",
    "chat/keep",
    "chat/call",
)
OFF = "The Chat page is off (Settings: look.chat_page)."
ATTACH_OFF = "Attaching files on the Chat page is off (Settings: dashboard.chat_attach)."
FILE_MAX = 20 * 2**20  # one file, at most (what Telegram lets a bot take)
FILES_MAX = 10  # files with one message, at most (a Telegram album)
PART = 2 * 2**20  # each part of an upload: in base64 it stays under the dashboard's 4 MB a request
PART_S = 3600  # an upload left unfinished this long is removed when the next one starts
UID = re.compile(r"[0-9a-f]{16}")
SAVED = re.compile(r"\d{4}-\d\d-\d\d-\d{6}-([0-9a-f]{16})-(.+)")  # how an attached file is named here
HEIF = (b"heic", b"heix", b"hevc", b"heim", b"heis")  # an iPhone's photos (HEIC), by their ftyp brand
NO_CALLS = "The phone app's chat comes with Phone calls: turn it on in Features (Alt+F), then pair the app."


def _calls(app: App):
    """(None, the refusal) or (the Phone calls module, None)."""
    if app.settings.get("look.chat_page") is False:
        return None, (403, {"ok": False, "off": True, "note": OFF})
    calls = app.modules.get("calls")
    if calls is None or not app.is_on("calls"):
        return None, (200, {"ok": False, "on": False, "note": NO_CALLS})
    return calls, None


def _projects(app: App) -> list[dict]:
    """(0.10.0) The projects a chat can be in, for the pickers: [{slug, title, threads}]; none with projects off."""
    from kurooto.core import projectspace

    if not projectspace.on(app):
        return []
    try:
        rows = sorted(projectspace.projects(app).values(), key=lambda r: r["title"].lower())
        # (0.13.0) threads: it has a main chat and threads (kurooto/crew)
        return [{"slug": r["slug"], "title": r["title"], "threads": crew.active(app, r["slug"])} for r in rows]
    except Exception:
        return []


def unread(msgs: list[dict], read: str) -> int:
    """Kurooto's messages after the last one read (the session's "read": the id the app or this page marked)."""
    ids = [m.get("id") for m in msgs]
    start = ids.index(read) + 1 if read and read in ids else 0
    return sum(1 for m in msgs[start:] if m.get("from") != "you" and not m.get("deleted"))


def get(app: App, path: str, q: dict) -> tuple[int, dict]:
    calls, no = _calls(app)
    if no:
        return no
    pc, ss = calls.chat, calls.sessions
    if path == "chat/commands":  # (0.12.1, dashboard.chat_commands) the "/" list, as the phone app has it
        return 200, {
            "ok": True,
            "commands": ss.commands() if app.settings.get("dashboard.chat_commands") is not False else [],
        }
    if path in ("chat/prompts", "chat/prompt"):  # (0.10.0, dashboard.chat_prompts) your prompts (core/promptlib.py)
        from kurooto.core import promptlib

        if not promptlib.on(app):
            return 403, {"ok": False, "message": "The prompt picker is off (Settings: dashboard.chat_prompts)."}
        if path == "chat/prompts":
            return 200, {"ok": True, "prompts": promptlib.listing(app)}
        body = promptlib.text(app, str(q.get("name") or ""), str(q.get("args") or ""))
        return (
            (200, {"ok": True, "text": body})
            if body is not None
            else (404, {"ok": False, "message": "No such prompt."})
        )
    if path == "chat/inspect":  # (0.10.0, jobs.inspect) the request behind one of Kurooto's answers
        return inspect(app, pc, str(q.get("msg") or ""))
    if path == "chat/search":
        return search(app, pc, ss, str(q.get("q") or ""))
    if path == "chat/export":
        return export(app, pc, ss, q.get("session"))
    if path == "chat/thread":
        sid = ss.norm(q.get("session"))
        if sid is None or ss.get(sid) is None:
            return 404, {"ok": False, "note": "There's no such chat."}
        # (0.16.11, dashboard.chat_history) a page at a time: before=ID for the ones before it, around=ID to one found
        try:
            limit = min(max(int(q.get("limit") or PAGE), 1), 2000)
        except ValueError:
            limit = PAGE
        msgs, more = pc.page(sid, limit, str(q.get("before") or ""), str(q.get("around") or ""))
        return 200, {"ok": True, "session": sid, "msgs": msgs, "more": more}
    by: dict[str, list[dict]] = {}
    for m in pc._load():
        by.setdefault(m.get("session") or "main", []).append(m)
    rows = [{**r, "unread": unread(by.get(r["id"], []), r.get("read") or "")} for r in ss.listing()]
    return 200, {
        "ok": True,
        "on": True,
        "name": app.name or "Kurooto",
        "sessions": rows,
        "working": sorted({sid for sid, _ in pc.working.values()}),
        "waiting": calls.phone.inbox()["items"],
        "switches": ss.message(commands=False)["switches"],
        "attach": {"on": attach_on(app), "max": FILE_MAX, "count": FILES_MAX, "part": PART},
        "markdown": app.settings.get("dashboard.chat_markdown") is not False,  # (0.10.0) formatted answers
        "projects": _projects(app),
        "brains": _brains(app),  # (0.10.0, chat.pick_brain) the AIs a chat may pick; [] with it off
        "fresh": app.settings.get("chat.fresh") is not False,  # (0.12.1) the Fresh chat button
        "tools": {
            k: app.settings.get(f"dashboard.chat_{k}") is not False
            for k in ("search", "export", "archive", "again", "branch", "compare", "artifacts", "handoff", "speak")
        }
        | {"inspect": app.settings.get("jobs.inspect") is not False}
        # (0.10.3) push-to-talk: needs Voice notes (it hears through them) and attaching files
        | {
            "voice": app.settings.get("dashboard.chat_voice") is not False
            and app.is_on("voice_notes")
            and attach_on(app)
        }
        | {"call": app.settings.get("chat.handoff") is not False}
        # (0.13.0) projects with threads (kurooto/crew), and the Agent chat for all of them
        | {"threads": crew.on(app), "agent": crew.active(app, crew.ALL)},
    }


SEARCH_MAX = 60  # (0.10.0) matches a search returns, newest first
SNIP = 160  # characters of each match shown, around its first hit


def search(app: App, pc, ss, query: str) -> tuple[int, dict]:
    """(0.10.0, dashboard.chat_search) Every chat's messages that hold all the words searched for (any case), newest
    first, each with its chat and a snippet around the first word. Read from the chat's own store on this computer;
    nothing leaves it, and deleted messages aren't searched."""
    if app.settings.get("dashboard.chat_search") is False:
        return 403, {"ok": False, "note": "Searching chats is off (Settings: dashboard.chat_search)."}
    words = [w for w in query.lower().split() if w][:8]
    if not words:
        return 200, {"ok": True, "hits": []}
    titles = {r["id"]: r.get("title") or "" for r in ss.listing()}
    hits = []
    for m in reversed(pc.everything()):
        text = str(m.get("text") or "")
        low = text.lower()
        sid = m.get("session") or "main"
        if m.get("deleted") or sid not in titles or not all(w in low for w in words):
            continue
        at = low.find(words[0])
        a = max(0, at - SNIP // 3)
        snip = ("…" if a else "") + text[a : a + SNIP].replace("\n", " ") + ("…" if a + SNIP < len(text) else "")
        hits.append({"session": sid, "title": titles[sid], "id": m.get("id"), "from": m.get("from"),
                     "at": m.get("at"), "snip": snip})  # fmt: skip
        if len(hits) >= SEARCH_MAX:
            break
    return 200, {"ok": True, "hits": hits}


def inspect(app: App, pc, mid: str) -> tuple[int, dict]:
    """(0.10.0, jobs.inspect) "context" under one of Kurooto's answers: the request that answered your message it
    answers (core/jobs.py `for_reply`, the latest made by then) and what it was sent (`inspect`)."""
    from kurooto.modules.calls.chat import PREFIX

    if app.settings.get("jobs.inspect") is False:
        return 403, {"ok": False, "message": "The context inspector is off (Settings: jobs.inspect)."}
    m = pc._find(mid)
    if m is None or m.get("from") == "you" or not m.get("re"):
        return 404, {"ok": False, "message": "That message wasn't an AI's answer to you."}
    jid = app.jobs.for_reply(PREFIX + str(m["re"]), float(m.get("at") or 0))
    got = app.jobs.inspect(jid) if jid else None
    if got is None:
        return 404, {"ok": False, "message": "No AI request answered that (a command or a quick answer, or too old)."}
    return 200, {"ok": True, **got}


ART_MAX = 2 * 2**20  # (0.10.0) an artifact saved or compiled, at most this many characters
ART_EXT = {"mermaid": "mmd",
           "python": "py", "py": "py", "javascript": "js", "js": "js", "typescript": "ts", "ts": "ts", "html": "html",
           "svg": "svg", "css": "css", "json": "json", "latex": "tex", "tex": "tex", "bash": "sh", "sh": "sh",
           "fish": "fish", "r": "R", "markdown": "md", "md": "md", "c": "c", "cpp": "cpp", "rust": "rs", "go": "go",
           "java": "java", "yaml": "yaml", "toml": "toml", "sql": "sql"}  # fmt: skip
TEX_FRAME = (
    "\\documentclass{{article}}\n\\usepackage{{amsmath,amssymb}}\n\\begin{{document}}\n{body}\n\\end{{document}}\n"
)


def artifact(app: App, action: str, lang: str, code: str) -> tuple[int, dict]:
    """(0.10.0, dashboard.chat_artifacts) An artifact from the Chat page's side panel. "save": into the files place
    for what you keep (layout's "inbox": your files folder's, else the notes'), as artifact-<time>.<ext>. "pdf" (LaTeX
    only): compiled the way skills compile (modules/skills.py compile_tex: Tectonic untrusted, or LaTeX with shell
    escape off; a bare fragment gets a minimal article around it) in a folder of its own, the PDF put in the "latex"
    place and opened in this computer's PDF viewer."""
    import shutil
    import tempfile

    from kurooto.core import layout, opener

    if app.settings.get("dashboard.chat_artifacts") is False:
        return 403, {"ok": False, "note": "Artifacts are off (Settings: dashboard.chat_artifacts)."}
    lang = lang.strip().lower()
    if not code.strip() or len(code) > ART_MAX:
        return 400, {"ok": False, "note": "Nothing to keep." if not code.strip() else "That's too big to keep here."}
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    if action == "save":
        folder = layout.file_dir(app, "inbox")
        folder.mkdir(parents=True, exist_ok=True)
        f = folder / f"artifact-{stamp}.{ART_EXT.get(lang, 'txt')}"
        f.write_text(code, encoding="utf-8")
        app.events.emit("artifact_saved", kind=lang[:12])
        return 200, {"ok": True, "note": f"Saved: {layout.shown(app, f)}"}
    if action != "pdf" or lang not in ("latex", "tex"):
        return 400, {"ok": False, "note": "Only LaTeX becomes a PDF."}
    from kurooto.modules.skills import compile_tex

    body = code if "\\documentclass" in code else TEX_FRAME.format(body=code)
    with tempfile.TemporaryDirectory(prefix="kurooto-art-", dir=str(app.paths.cache)) as tmp:
        tex = Path(tmp) / f"artifact-{stamp}.tex"
        tex.write_text(body, encoding="utf-8")
        ok, said = compile_tex(app, tex, timeout=300)
        pdf = tex.with_suffix(".pdf")
        if not ok or not pdf.exists():
            return 400, {"ok": False, "note": f"The PDF wasn't made: {said}"[:600]}
        folder = layout.file_dir(app, "latex")
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / pdf.name
        shutil.copy2(pdf, dest)
        shutil.copy2(tex, folder / tex.name)
    opened = opener.open_default(dest)
    app.events.emit("artifact_pdf", opened=opened)
    return 200, {
        "ok": True,
        "note": f"PDF made: {layout.shown(app, dest)}" + ("" if opened else " (open it from there)"),
    }


def keep(app: App, pc, ss, session: str) -> tuple[int, dict]:
    """(0.10.1, dashboard.chat_export) "keep": the chat as export makes it, saved in the files place for what you keep
    (layout's "inbox": your files folder's, else the notes'), never over a file that's there."""
    from kurooto.core import layout

    code, out = export(app, pc, ss, session)
    if code != 200:
        return code, out
    folder = layout.file_dir(app, "inbox")
    folder.mkdir(parents=True, exist_ok=True)
    f, n = folder / out["name"], 2
    while f.exists():
        f, n = folder / f"{Path(out['name']).stem}-{n}.md", n + 1
    f.write_text(out["text"], encoding="utf-8")
    app.events.emit("chat_kept")
    return 200, {"ok": True, "note": f"Kept: {layout.shown(app, f)}"}


def handoff(app: App, pc, ss, session: str) -> tuple[int, dict]:
    """(0.10.0, dashboard.chat_handoff) Continue a chat in a terminal: the chat so far (as export makes it) goes to
    <state>/handoff/<chat>.md, and a terminal tab starts the chat's AI program (agy or Claude Code: the chat's own when
    it's one of those, else the one you use first) told to read it and carry on, with that folder readable and, in a
    project, its instructions named. The page then opens that tab (modules/terminals.py handoff)."""
    from kurooto import providers

    if app.settings.get("dashboard.chat_handoff") is False:
        return 403, {"ok": False, "note": "Continuing in a terminal is off (Settings: dashboard.chat_handoff)."}
    terms = app.modules.get("terminals")
    if terms is None or not app.is_on("terminals"):
        return 400, {
            "ok": False,
            "note": "Turn on Terminals in Features first (only on a computer that's yours alone).",
        }
    have = terms.programs()
    if not have:
        return 400, {"ok": False, "note": "Neither agy nor Claude Code is installed here."}
    code, out = export(app, pc, ss, session)
    if code != 200:
        return code, out
    sid = ss.norm(session) or "main"
    row = ss.get(sid) or {}
    want = str(row.get("brain") or app.settings.get("brain.main") or "")
    program = want if want in have and want in providers.AGENT_PROGRAMS else have[0]
    folder = app.paths.state / "handoff"
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{sid}.md"
    f.write_text(out["text"], encoding="utf-8")
    extra = ""
    if row.get("project"):
        from kurooto.core import projectspace

        rec = projectspace.find(app, str(row["project"]))
        if rec is not None:
            extra = (
                f" It was in my project {rec.get('title') or rec['slug']}; its instructions are in "
                f"{projectspace.instructions_file(app, rec['slug'])}."
            )
    prompt = (
        f"Read {f}: it's our conversation so far, from my Kurooto chat.{extra} Carry on from its last message; if "
        "what I want next isn't clear, ask me."
    )
    name = terms.handoff(program, prompt, [folder])
    if name is None:
        return 400, {"ok": False, "note": f"{providers.label(program, program)} has no terminal here."}
    app.events.emit("chat_handed_off", program=program)
    return 200, {"ok": True, "term": name, "program": program, "note": f"Opening {providers.label(program, program)}…"}


def export(app: App, pc, ss, session) -> tuple[int, dict]:
    """(0.10.0, dashboard.chat_export) One chat as Markdown for the page to download (written nowhere here): its title,
    then each message with who and when; files by name; deleted messages left out."""
    if app.settings.get("dashboard.chat_export") is False:
        return 403, {"ok": False, "note": "Exporting chats is off (Settings: dashboard.chat_export)."}
    sid = ss.norm(session)
    row = ss.get(sid) if sid else None
    if row is None:
        return 404, {"ok": False, "note": "There's no such chat."}
    title = row.get("title") or (app.name or "Kurooto")
    out = [f"# {title}", ""]
    for m in pc.history(sid):
        if m.get("deleted"):
            continue
        who = "You" if m.get("from") == "you" else (app.name or "Kurooto")
        when = dt.datetime.fromtimestamp(int(m.get("at") or 0)).strftime("%Y-%m-%d %H:%M")
        out += [f"**{who}** · {when}", "", str(m.get("text") or "").strip()]
        out += [f"*(file: {f.get('name')})*" for f in (m.get("files") or ([m["file"]] if m.get("file") else []))]
        out.append("")
    safe = re.sub(r"[^\w.-]+", "-", title).strip("-")[:60] or "chat"
    app.events.emit("chat_exported", messages=len(out))
    return 200, {"ok": True, "name": f"{safe}.md", "text": "\n".join(out).rstrip() + "\n"}


def _models(brain) -> list[str]:
    """(0.10.1) The models this AI is set up with (its efforts' models, brain.models), for the chat's model list; any
    other name can be typed."""
    seen: list[str] = []
    levels = getattr(brain, "levels", None)  # agy: effort -> (model, its effort)
    picks = (
        [v[0] for v in levels.values()]
        if isinstance(levels, dict)
        else list((getattr(brain, "models", None) or {}).values())
    )
    if str(getattr(brain, "id", "")).split(":")[0] == "claude":  # (0.10.4, brain.claude.offer) Opus and the others
        offer = brain.app.settings.get("brain.claude.offer") if getattr(brain, "app", None) is not None else None
        picks = [*picks, *(offer if isinstance(offer, list) else [])]
    for m in picks:
        if isinstance(m, str) and m and m not in seen:
            seen.append(m)
    return seen[:12]


def _efforts(brain, app: App) -> list[str]:
    """(0.10.4) The levels this AI offers a chat: low, medium, high; Claude Code's xhigh and max too, unless
    brain.claude.efforts_extra is off."""
    from kurooto.providers.base import DEEP

    got = list(getattr(brain, "efforts", ("low", "medium", "high")))
    if app.settings.get("brain.claude.efforts_extra") is False:
        got = [e for e in got if e not in DEEP]
    return got


def _brains(app: App) -> list[dict]:
    """(0.10.0) The AIs a chat can be set to: those set up here (providers.choices, available now), main first."""
    if app.settings.get("chat.pick_brain") is False:
        return []
    from kurooto import providers

    main = str(app.settings.get("brain.main") or "")
    out = []
    for bid, label in providers.choices(app).items():
        try:
            b = providers.build(app, bid)
            ok = b is not None and b.available()[0]
        except Exception:
            ok = False
        if ok:
            row = {"id": bid, "label": label, "main": bid == main, "models": _models(b), "efforts": _efforts(b, app)}
            out.append(row)
    return sorted(out, key=lambda r: not r["main"])


def post(app: App, path: str, b: dict) -> tuple[int, dict]:
    calls, no = _calls(app)
    if no:
        return no
    pc = calls.chat
    if path == "chat/upload":
        return upload(app, b)
    if path == "chat/call":  # (0.10.1, chat.handoff) "call me about this": a call that starts from this chat
        chat = app.modules.get("chat")
        sid = calls.sessions.norm(b.get("session")) or ""
        if chat is None or not hasattr(chat, "call_about") or not sid or sid == "main":
            return 400, {"ok": False, "note": "Pick one of your own chats first."}
        ok, note = chat.call_about(sid)
        return (200 if ok else 400), {"ok": ok, "note": note}
    if path == "chat/keep":  # (0.10.1, dashboard.chat_export) the chat's Markdown kept in your files
        return keep(app, pc, calls.sessions, str(b.get("session") or ""))
    if path == "chat/artifact":  # (0.10.0, dashboard.chat_artifacts) save one, or make a PDF of LaTeX
        return artifact(app, str(b.get("action") or ""), str(b.get("lang") or ""), str(b.get("code") or ""))
    if path == "chat/handoff":  # (0.10.0, dashboard.chat_handoff) carry on in an AI program's terminal
        return handoff(app, pc, calls.sessions, str(b.get("session") or ""))
    if path == "chat/send":
        files, no = attached(app, b.get("files"))
        if no:
            return no
        voice = bool(b.get("voice")) and app.settings.get("dashboard.chat_voice") is not False  # (0.10.3) talk
        return pc.typed(str(b.get("text") or ""), str(b.get("session") or ""), str(b.get("reply") or ""), files, voice)
    if path == "chat/button":
        return pc.press(str(b.get("msg") or ""), b.get("n"))
    if path == "chat/answer":
        fields = {k: b[k] for k in ("answer", "button", "dismiss") if k in b}
        if not fields:
            return 400, {"ok": False, "note": "Which answer?"}
        return calls.phone.act(str(b.get("item") or ""), fields)
    if path == "chat/op":
        args = {k: v for k, v in b.items() if k != "op"}
        return pc.change(str(b.get("op") or ""), args)
    return 404, {"error": "not found"}


# ------------------------------------------------------------------------------------------------- attachments
def attach_on(app: App) -> bool:
    return app.settings.get("dashboard.chat_attach") is not False


def picture(head: bytes) -> str:
    """The suffix of the picture these first bytes start, or "" when they aren't one Kurooto hands an AI as a picture
    (providers/openai_compat.py PICTURE_TYPES)."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    if head[4:8] == b"ftyp" and head[8:12] in HEIF:
        return ".heic"
    return ""


def _clean(name) -> str:
    """A file's name from the page, made safe to keep: no folders, no leading dots, nothing but letters, digits, dots
    and dashes, 80 characters at most."""
    base = re.split(r"[\\/]", str(name or ""))[-1]
    return re.sub(r"[^\w.-]+", "-", base).strip("-.")[:80].strip("-.") or "file"


def _sweep(folder: Path) -> None:
    """Uploads left unfinished (the page was closed halfway) go after PART_S."""
    for f in folder.glob(".part-*"):
        try:
            if time.time() - f.stat().st_mtime > PART_S:
                f.unlink()
        except OSError:
            pass


def card(f: Path) -> dict:
    """What the page and the chat show of an attached file: {id, name, size, mime, picture}."""
    m = SAVED.fullmatch(f.name)
    uid, name = (m.group(1), m.group(2)) if m else ("", f.name)
    pic = f.suffix.lower() in PICTURE_TYPES  # only ever saved with a picture's suffix when its bytes are one
    mime = PICTURE_TYPES[f.suffix.lower()] if pic else mimetypes.guess_type(name)[0] or "application/octet-stream"
    return {"id": uid, "name": name, "size": f.stat().st_size, "mime": mime, "picture": pic}


def upload(app: App, b: dict) -> tuple[int, dict]:
    """One part of a file attached on the page, in order. The first part gets the upload's id; the last one checks
    what the file is and keeps it under its own name. (code, {ok, id, part} or {ok, file: card})."""
    if not attach_on(app):
        return 403, {"ok": False, "off": True, "note": ATTACH_OFF}
    try:
        part, parts, size = int(b.get("part") or 0), int(b.get("parts") or 0), int(b.get("size") or 0)
    except (TypeError, ValueError):
        return 400, {"ok": False, "note": "That upload didn't make sense."}
    if size <= 0:
        return 400, {"ok": False, "note": "That file is empty."}
    if size > FILE_MAX:
        return 413, {
            "ok": False,
            "note": f"That file is {size / 2**20:.1f} MB; the chat takes files up to {FILE_MAX // 2**20} MB.",
        }
    if parts != -(-size // PART) or not 0 <= part < parts:
        return 400, {"ok": False, "note": "That upload's parts don't add up."}
    try:
        data = base64.b64decode(str(b.get("data") or ""), validate=True)
    except (ValueError, binascii.Error):
        return 400, {"ok": False, "note": "That upload didn't make sense."}
    last = part == parts - 1
    if len(data) != (size - PART * (parts - 1) if last else PART):
        return 400, {"ok": False, "note": "That upload's parts don't add up."}
    folder = chat_files(app)
    folder.mkdir(parents=True, exist_ok=True)
    if part == 0:
        _sweep(folder)
        uid = uuid.uuid4().hex[:16]
    else:
        uid = str(b.get("id") or "")
        if not UID.fullmatch(uid):
            return 400, {"ok": False, "note": "That upload had no id."}
    tmp = folder / f".part-{uid}"
    if part > 0 and (not tmp.is_file() or tmp.stat().st_size != part * PART):
        return 409, {"ok": False, "note": "That upload was cut short. Attach the file again."}
    with open(tmp, "wb" if part == 0 else "ab") as f:
        f.write(data)
    if part == 0:
        owner_only(tmp)
    if not last:
        return 200, {"ok": True, "id": uid, "part": part}
    with open(tmp, "rb") as f:
        pic = picture(f.read(16))
    name = _clean(b.get("name"))
    if not pic and Path(name).suffix.lower() in PICTURE_TYPES:  # named like a picture, but its bytes aren't one
        tmp.unlink(missing_ok=True)
        return 415, {"ok": False, "note": f"{name} is named like a picture but isn't one, so it wasn't attached."}
    if pic:  # saved as what it is, whatever it was called
        name = (Path(name).stem if Path(name).suffix.lower() in PICTURE_TYPES else name)[:70] + pic
    dest = folder / f"{now():%Y-%m-%d-%H%M%S}-{uid}-{name}"
    tmp.replace(dest)
    app.events.emit("chat_attached", bytes=size, picture=bool(pic))
    return 200, {"ok": True, "file": card(dest)}


def attached(app: App, ids) -> tuple[list[tuple[Path, dict]], tuple[int, dict] | None]:
    """The files a message from the page names (their ids from chat/upload): ([(path, card)], None), or ([], the
    refusal)."""
    if not ids:
        return [], None
    if not attach_on(app):
        return [], (403, {"ok": False, "off": True, "note": ATTACH_OFF})
    if not isinstance(ids, list) or len(ids) > FILES_MAX:
        return [], (400, {"ok": False, "note": f"A message can carry at most {FILES_MAX} files."})
    folder, out = chat_files(app), []
    for i in ids:
        i = str(i)
        if not UID.fullmatch(i):
            return [], (400, {"ok": False, "note": "That file isn't one attached here."})
        f = next((p for p in folder.glob(f"*-{i}-*") if SAVED.fullmatch(p.name)), None) if folder.is_dir() else None
        if f is None or not f.is_file():
            return [], (404, {"ok": False, "note": "That file isn't on this computer any more. Attach it again."})
        out.append((f, card(f)))
    return out, None
