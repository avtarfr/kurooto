"""Your projects, and help with them: the /project command family (one for all of it, App.handle sends it here), and
the feature "Help with your project": the AI works on a project of yours (a thesis in LaTeX, code, a report) in a
scratch folder of its own, and what it did comes back as a proposal you apply, change or discard (core/scratch.py,
core/proposals.py).

    /project                         your projects, from every source, and which ones the AI may help with
    /project add <github address | folder> [as <name>]
                                     set a project up from its repository (core/repoproject.py: its project note, its
                                     commits in the Log, its docs in the concept graph; a typed command or a button
                                     only: core/tap.py repo.attach); adding it again updates it
    /project update <name>           read a project's repository again (core/repoproject.py)
    /project help on|off <name>      let the AI help with that project (off for every project until you say so)
    /project help <name> <what>      "/project help thesis add footnotes to chapter 2 citing refs.bib"
    /project checks <name> <command> run that (its tests, a LaTeX build) in the scratch folder after the AI's changes,
                                     with a time limit and no network; /project checks <name> off; /project checks
                                     <name> shows it and what Kurooto would suggest
help and checks need this feature on; the rest works without it. `kurooto project ...` types the same (cli.py).

Projects with their own context (0.10.0, projects.chat.on, core/projectspace.py): a project also holds instructions (its
system prompt), files, memory and chats, like the "Projects" of the AI chat apps; a repository is optional.

    /project new <name>              an empty project
    /project instructions <name> [text]
                                     show them; with text, replace them (Undo; "clear" empties them)
    /project files <name>            its files and linked folders
    /project add <name>              reply to a file with it (or send the file with it as its caption): the file is
                                     filed in the project (a text file in your notes, the rest in the files folder);
                                     /project add <github address | folder> still sets a repository up
    /project pin|unpin <name> <file> a pinned file goes in full with every request
    /project remove <name> <file>    take a file out (it waits in a trash for 30 days: Undo)
    /project link <name> <folder>    read a folder in place, never copied (only inside what the AI may read)
    /project unlink <name> <folder>
    /project memory <name>           what was kept for it, each with Forget
    /project use <name>              this chat (Telegram, the app's own chat) works in that project until /project use
                                     none, or 2 hours without a message; every reply says (project: <name>)
    /project settings <name> [inherit on|off] [memory on|off]
                                     whether it also gets everything Kurooto tells your AI (inherit), and whether the
                                     AI may keep lines for it by itself (memory)
    /project convert <name> | all     (0.13.0, kurooto/crew) a main chat and threads for it; /project back <name>
    /project threads <name> [<switch> on|off], /project agent <name> on|off
    /project delete <name>           remove the project (a tap: Remove it / Keep it; files wait in the trash, Undo)
Plain words work too: "in my thesis add footnotes to chapter 2 citing refs.bib", "help with my thesis: fix the
failing test" (this feature's intent), "set up my project from github.com/owner/name" (App.handle, repoproject's).
The dashboard's Proposals page has the help part.

Where projects come from (sources(), easy to extend: SOURCES): projects.folders (Settings), the folders set up with
/project add (core/repoproject.py's records; a GitHub repository's copy there is Kurooto's own read-only one, so it's
listed but never a place the AI changes), Research's repositories (/repos, research.repos and research.projects, but
not those copies), and the LaTeX documents you attached (/latex add, the Research add-on). A git repository gets a
worktree on a new branch, and Apply makes one commit on your current branch; any other folder gets a mirror, and Apply
writes the files with Undo.

One request at a time per project. The AI's write access for the request is its scratch folder only; nothing outside
it is written, nothing is pushed or sent, and checks run only where a sandbox keeps them inside it with no network.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path

from kurooto import providers
from kurooto.core import projectspace, proposals, scratch
from kurooto.core.config import register_defaults
from kurooto.modules.base import Answer, Incoming, Intent, Module

register_defaults(
    "projects",
    {
        "folders": {},  # project name -> folder, for more projects of yours (/project add <folder> keeps its own list)
        "help": [],  # the projects the AI may help with (/project help on <name>); none until you say so
        "checks": {},  # project name -> the command that checks it (its tests, a LaTeX build); none until you set one
        "check_timeout_s": 300,  # a check is stopped after this many seconds
        "effort": "high",  # how hard the AI thinks about project work (low, medium, high, auto)
    },
)

NAME = r"(?P<name>[\w .'’-]{1,40}?)"
# "help with my thesis: fix the failing test", "in my thesis project, add ...": a project, whatever its name
ASK_SAID = re.compile(
    r"(?i)^(?:please\s+)?(?:help\s+(?:me\s+)?with\s+(?:my|the)\s+" + NAME + r"(?:\s+(?:project|repo|repository))?"
    r"\s*:|(?:in|for|on)\s+(?:my|the)\s+" + NAME.replace("name", "name2") + r"\s+(?:project|repo|repository)\s*[:,]?)"
    r"\s*(?P<what>\S.{3,})$"
)
# "in my thesis add footnotes to chapter 2 citing refs.bib": only when "thesis" is one of your projects
ASK_PLAIN = re.compile(r"(?i)^(?:please\s+)?(?:in|for|on)\s+(?:my|the)\s+" + NAME + r"\s*[:,]?\s+(?P<what>\S.{3,})$")


def _copies(app) -> Path:
    """Where core/repoproject.py keeps its read-only copies of GitHub repositories (never a project's own folder)."""
    return Path(os.path.abspath(Path(app.paths.data) / "repos"))


def research_repos(app) -> dict[str, Path]:
    out: dict[str, Path] = {}
    mapping = app.settings.get("research.projects") or {}
    copies = _copies(app)
    for repo in app.settings.get("research.repos") or []:
        p = Path(str(repo)).expanduser()
        if Path(os.path.abspath(p)).is_relative_to(copies):  # a GitHub repository's copy: Kurooto's, read only
            continue
        if not p.is_dir():  # (0.16.3) gone from this computer: no project (Research's health line says so)
            continue
        name = next((str(v) for k, v in mapping.items() if v and Path(str(k)).expanduser() == p), p.name)
        out.setdefault(name, p)
    return out


def latex_documents(app) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for r in app.settings.get("research_addon.latex_repos") or []:
        if isinstance(r, dict) and r.get("path"):
            p = Path(str(r["path"])).expanduser()
            out.setdefault(p.name, p)
    return out


def own_folders(app) -> dict[str, Path]:
    return {str(k): Path(str(v)).expanduser() for k, v in (app.settings.get("projects.folders") or {}).items() if v}


def repo_projects(app) -> dict[str, Path]:
    """The folders set up with /project add <folder> (core/repoproject.py), by their project's name. A GitHub
    repository's copy isn't one: it's Kurooto's own, read only, refreshed from GitHub (listing() still shows it)."""
    from kurooto.core import repoproject

    out: dict[str, Path] = {}
    for r in repoproject.records(app).values():
        if r.get("kind") != "github" and r.get("path"):
            out.setdefault(str(r.get("project") or r.get("label") or Path(r["path"]).name), Path(r["path"]))
    return out


# where projects come from: each fn(app) -> {name: folder}; the first source that names a project wins. An add-on or a
# feature with projects of its own appends its function here
SOURCES: list[Callable] = [own_folders, repo_projects, research_repos, latex_documents]


def sources(app) -> dict[str, Path]:
    """Every project Kurooto knows: name -> its folder (absolute)."""
    out: dict[str, Path] = {}
    gone = projectspace.removed(app)
    for fn in SOURCES:
        try:
            for name, folder in fn(app).items():
                if projectspace.slug_of(str(name)) not in gone:
                    out.setdefault(str(name), Path(os.path.abspath(folder)))
        except Exception as e:  # one source's mistake never hides the others
            app.events.emit("projects_source_failed", error=f"{type(e).__name__}: {e}"[:200])
    return out


def suggest_checks(folder: Path) -> str:
    """A check command that fits what's in the folder (shown, never set by itself)."""
    if any(folder.glob("*.tex")):
        main = next((p.name for p in sorted(folder.glob("*.tex")) if "\\documentclass" in _head(p)), "")
        return f"latexmk -pdf -interaction=nonstopmode -halt-on-error {main}".strip() if main else ""
    if (folder / "pyproject.toml").exists() or (folder / "pytest.ini").exists() or (folder / "tests").is_dir():
        return "python -m pytest -q"
    if (folder / "package.json").exists():
        return "npm test"
    if (folder / "Cargo.toml").exists():
        return "cargo test --offline"
    if (folder / "Makefile").exists():
        return "make test"
    return ""


def _head(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:4000]
    except OSError:
        return ""


class Projects(Module):
    id = "projects"
    title = "Help with your project"
    description = (
        "The AI works on a project of yours (a thesis, code, a report) in a scratch folder of its own; what it did "
        "comes back as a proposal with the diff, which you apply, change or discard."
    )
    privacy = (
        "The files the AI needs from that project go to the AI you picked, as any request does. It writes only in a "
        "scratch folder on this computer; nothing is pushed or sent."
    )

    def ready(self):
        main = self.app.settings.get("brain.main")
        if not main:
            return False, "pick an AI model first"
        b = providers.build(self.app, main)
        ok, why = b.available() if b else (False, "unknown brain")
        return (True, "") if ok else (False, f"{providers.CHOICES.get(main, main)}: {why}")

    # ------------------------------------------------------------------------------------------ projects
    def known(self) -> dict[str, Path]:
        return sources(self.app)

    def find(self, name: str) -> tuple[str, Path] | None:
        want = str(name or "").strip().strip("\"'").lower()
        if not want:
            return None
        known = self.known()
        for k, v in known.items():
            if k.lower() == want:
                return k, v
        hits = [(k, v) for k, v in known.items() if k.lower().startswith(want) or want in k.lower().split()]
        return hits[0] if len(hits) == 1 else None

    def helps(self, name: str) -> bool:
        return name.lower() in [str(x).lower() for x in self.setting("help") or []]

    def checks_of(self, name: str) -> str:
        cmds = self.setting("checks") or {}
        return str(next((v for k, v in cmds.items() if k.lower() == name.lower()), "") or "")

    # -------------------------------------------------------------------------------------------- asking
    def start_help(self, name: str, what: str, msg: Incoming | None = None) -> str:
        """The AI's request for this project, in a scratch folder: a proposal comes back."""
        hit = self.find(name)
        if hit is None:
            return f'No project "{name}". /project lists them.'
        name, folder = hit
        if not self.helps(name):
            return (
                f"The AI doesn't help with {name} yet: /project help on {name} lets it (it works in a scratch folder)."
            )
        if not folder.is_dir():
            return f"{name}'s folder isn't there: {folder}."
        what = str(what or "").strip()
        if len(what) < 4:
            return f"What should it do in {name}? /project help {name} <what to do>"
        busy = scratch.busy(self.app, folder)
        if busy:
            return f"The AI is already working on {name} ({busy}); one request at a time. /jobs shows it."
        try:
            sc = scratch.create(self.app, folder, name, project=name, checks=self.checks_of(name))
        except Exception as e:
            return f"Couldn't make a scratch folder for {name}: {e}"[:300]
        kind = "a git repository" if sc.kind == "git" else "a folder"
        prompt = f'Help with their project "{name}" (its folder: {folder}; {kind}).\nTheir request: {what}'
        terminal = msg is not None and msg.via in ("terminal", "setup")
        reply_to = None if msg is None or terminal else msg.message_id
        jid = proposals.submit(self.app, sc, prompt, f"{name}: {what}"[:80], reply_to=reply_to, source="project",
                               request=what, effort=str(self.setting("effort") or "high"))  # fmt: skip
        if msg is not None:
            msg.job = jid
        where = "a worktree on its own branch" if sc.kind == "git" else "a scratch copy"
        return f"On it, in {where} of {name}: the change comes as a proposal to Apply, Change or Discard."

    # ------------------------------------------------------------------------------------------- commands
    # (no commands() of its own: /project is one family for every project, command() below, which App.handle calls)
    def help_cmd(self, msg: Incoming | None, words: str) -> str:
        """/project help on|off <name>, /project help <name> <what>, /project checks <name> [<command> | off]."""
        m = re.fullmatch(r"(?is)help\s+(on|off)\s+(.+)", words)
        if m:
            return self.switch(m[2], m[1].lower() == "on")
        m = re.fullmatch(r"(?is)help\s+(\S+)\s+(.+)", words)
        if m:
            name, what = m[1], m[2]
            hit = self.find(name)
            if hit is None:  # a two-word project name: "/project help my thesis add ..."
                for k in self.known():
                    if words[5:].strip().lower().startswith(k.lower() + " "):
                        name, what = k, words[5:].strip()[len(k) :].strip()
                        break
            return self.start_help(name, what, msg)
        m = re.fullmatch(r"(?is)checks\s+(.+?)(?:\s+(off|.+))?", words)
        if m:
            return self.set_checks(m[1], m[2])
        return USAGE

    def switch(self, name: str, on: bool) -> str:
        hit = self.find(name)
        if hit is None:
            return f'No project "{name.strip()}". /project lists them.'
        name = hit[0]
        cur = [x for x in self.setting("help") or [] if str(x).lower() != name.lower()]
        self.app.settings.set("projects.help", [*cur, name] if on else cur)
        if on:
            return (
                f"The AI may help with {name} now: /project help {name} <what to do>, or just say it. It works in a "
                "scratch folder and you get a proposal; nothing changes before you tap Apply."
            )
        return f"The AI won't help with {name} any more."

    def set_checks(self, name: str, cmd: str | None) -> str:
        hit = self.find(name)
        if hit is None:
            return f'No project "{name.strip()}". /project lists them.'
        name, folder = hit
        cmds = {k: v for k, v in (self.setting("checks") or {}).items() if k.lower() != name.lower()}
        if not cmd:
            have = self.checks_of(name)
            tip = suggest_checks(folder)
            return (f"{name}'s checks: {have}." if have else f"{name} has no checks.") + (
                f" For this folder: /project checks {name} {tip}" if tip and tip != have else ""
            )
        if cmd.strip().lower() == "off":
            self.app.settings.set("projects.checks", cmds)
            return f"No checks for {name} any more."
        self.app.settings.set("projects.checks", {**cmds, name: cmd.strip()})
        box = scratch.sandbox(folder, []) is not None
        return (
            f"After the AI's changes to {name}, Kurooto runs `{cmd.strip()}` in the scratch folder "
            f"({int(self.setting('check_timeout_s') or 300)} s at most, no network) and the proposal says how it went."
            + ("" if box else " This computer has no sandbox for them (bubblewrap on Linux), so they won't run here.")
        )

    # -------------------------------------------------------------------------------------------- intents
    def intents(self):
        return [
            Intent(
                "project_help",
                "help with one of your projects, as a proposal",
                self._match,
                lambda msg, slots: self.start_help(slots["name"], slots["what"], msg),
                examples=(
                    "help with my thesis: add footnotes to chapter 2 citing refs.bib",
                    "in my thesis project, write the README's install section",
                ),
            )
        ]

    def _match(self, text: str) -> dict | None:
        """A project request: said as one ("help with my thesis: ..."), or "in my <project> ..." naming one of yours.
        Which project and whether the AI may help is start_help's to say."""
        text = str(text or "").strip()
        m = ASK_SAID.match(text)
        if m:
            return {"name": (m["name"] or m["name2"] or "").strip(), "what": m["what"].strip()}
        m = ASK_PLAIN.match(text)
        if m and self.find(m["name"]) is not None:
            return {"name": m["name"].strip(), "what": m["what"].strip()}
        return None


# ------------------------------------------------------------------------------------- the /project family
USAGE = (
    "/project lists your projects; /project add <github address | folder> [as <name>] sets one up from its repository "
    "(/project update <name> reads it again); /project help on|off <name>, then /project help <name> <what to do>; "
    "/project checks <name> [<command> | off]. Each project can also hold its own context: /project new <name>, "
    "/project instructions <name> [text], /project files <name>, /project add <name> (reply to a file), /project link "
    "<name> <folder>, /project memory <name>, /project use <name> | none, /project settings <name>, /project pin | "
    "remove <name> <file>, /project delete <name>. With Project threads on: /project convert <name> | all gives it a "
    "main chat and threads, /project back <name> puts it back, /project agent <name> on|off, /project threads <name>"
)
CONTEXT_WORDS = (
    "new", "instructions", "files", "link", "unlink", "memory", "use", "settings", "pin", "unpin", "remove", "delete",
    "convert", "back", "threads", "agent",
)  # fmt: skip
PATHLIKE = re.compile(r"[/\\]|^~|^[A-Za-z]:|github\.com|^git@|^https?:", re.I)
OFF = "Projects with their own context are off (projects.chat.on in Settings)."
SHARED_S = 2 * 3600  # /project add with no file named: the last file sent in this chat this recently


def command(app, msg: Incoming | None, arg: str) -> str:
    """/project and everything under it (Telegram, the phone app's chat, `kurooto project ...`)."""
    from kurooto.core import repoproject

    words = (arg or "").strip()
    first = words.split(None, 1)[0].lower() if words else ""
    rest = words.split(None, 1)[1].strip() if len(words.split(None, 1)) > 1 else ""
    if first in ("", "list", "ls"):
        return listing(app)
    if first == "add":  # a reply to a file: filed in a project; an address or a folder: set up from it
        said = _add_file(app, msg, rest)
        if said is not None:
            return said
    if first in ("add", "update", "refresh"):  # set up from (or read again) a repository or a folder
        return repoproject.command(app, words)
    if first in ("help", "checks"):
        mod = app.modules.get("projects")
        if mod is None:
            return "Help with your project isn't in this version of Kurooto."
        if not app.is_on("projects"):
            return (
                "Help with your project is off: turn it on in Features (the dashboard), then /project help on <name> "
                "lets the AI help with one."
            )
        return mod.help_cmd(msg, words)
    if first in CONTEXT_WORDS:
        if not projectspace.on(app):
            return OFF
        return context_cmd(app, first, rest)
    return USAGE


def _shared_file(app, msg: Incoming | None) -> list[Path]:
    """The files a message brings: sent with it, or (none sent) the last one shared in its chat in the last 2 hours."""
    from kurooto.core.state import jload

    if msg is not None and msg.files:
        return [Path(f) for f in msg.files if Path(f).is_file()]
    sid = str(getattr(msg, "session", "") or "main")
    import time as _t

    rows = [r for r in jload(app.paths.state / "calls" / "shared.json", []) or [] if isinstance(r, dict)]
    rows = [r for r in rows if (r.get("session") or "main") == sid and _t.time() - float(r.get("at") or 0) < SHARED_S]
    p = Path(rows[-1]["path"]) if rows and rows[-1].get("path") else None
    return [p] if p is not None and p.is_file() else []


def _add_file(app, msg: Incoming | None, rest: str) -> str | None:
    """/project add <name> as a file's reply: file it into that project. None when the argument is a repository or a
    folder (then it's core/repoproject.py's), or names nothing."""
    target = re.split(r"\s+(?:as|called)\s+", rest, maxsplit=1)[0].strip()
    if not target or PATHLIKE.search(target):
        return None
    rec, tail = projectspace.split_name(app, rest)
    has_files = bool(msg is not None and msg.files)
    if rec is None:
        if not has_files and not _shared_file(app, msg):
            return None  # not a project, no file: the usual "can't set up a project from that"
        if not projectspace.on(app):
            return OFF
        return f'There is no project "{target}". /project new {target} makes one.'
    if not projectspace.on(app):
        return OFF
    files = _shared_file(app, msg)
    if not files:
        return (
            f"Reply to a file with /project add {rec['title']} (or send the file with it as its caption). On the phone "
            "or the dashboard, send the file first, then /project add."
        )
    pin = tail.strip().lower() == "pin"
    out = []
    temp = Path(os.path.abspath(Path(app.paths.cache) / "project-add"))
    for f in files[:10]:
        r = projectspace.add_file(app, rec, f, pin=pin)
        out.append(r["note"])
        if r.get("ok") and temp in Path(os.path.abspath(f)).parents:  # Telegram's download for this: filed now
            Path(f).unlink(missing_ok=True)
    return "\n".join(out)


def _need(app, words: str) -> tuple[dict | None, str, str]:
    """A project name at the start of the words: (project, the rest, the answer when there is none)."""
    rec, rest = projectspace.split_name(app, words)
    if rec is None:
        name = words.strip().split(None, 1)[0] if words.strip() else ""
        return (
            None,
            "",
            (f'No project "{name}". /project lists them; /project new <name> makes one.' if name else "Which project?"),
        )
    return rec, rest, ""


def context_cmd(app, first: str, rest: str):
    """The commands of a project's own context (new, instructions, files, link, memory, use, settings, pin, remove,
    delete). A string, or an Answer with buttons."""
    if first == "new":
        rec, said = projectspace.create(app, rest)
        return said
    if first == "use":
        return _use(app, rest)
    if first in ("convert", "back", "threads", "agent"):
        return _threads(app, first, rest)
    rec, tail, none = _need(app, rest)
    if rec is None:
        return none
    t = rec["title"]
    if first == "instructions":
        if not tail.strip():
            ins = projectspace.instructions(app, rec["slug"])
            return (
                f"Instructions for {t}:\n{ins}\n\n/project instructions {t} <new text> replaces them (Undo)."
                if ins
                else f"{t} has no instructions yet: /project instructions {t} <text>."
            )
        ok, said = projectspace.set_instructions(app, rec, tail)
        return Answer(said, [[("Undo", f"prj:{rec['slug']}:unins")]]) if ok and "saved" in said else said
    if first == "files":
        return projectspace.files_text(app, rec)
    if first == "link":
        return projectspace.link_folder(app, rec, tail)[1]
    if first == "unlink":
        return projectspace.unlink_folder(app, rec, tail)[1]
    if first in ("pin", "unpin"):
        return projectspace.pin_file(app, rec, tail, first == "pin")[1]
    if first == "remove":
        if not tail.strip():
            return f"Remove which file? /project files {t} lists them."
        ok, said, ref = projectspace.remove_file(app, rec, tail)
        return Answer(said, [[("Undo", f"prj:{ref}:restore")]]) if ok else said
    if first == "memory":
        return _memory(app, rec)
    if first == "settings":
        return _settings(app, rec, tail)
    if first == "delete" and tail.strip().lower() == "yes":  # typed with its yes (`kurooto project delete --yes`)
        said, undo = projectspace.delete_project(app, rec)
        return Answer(said, [[("Undo", f"prj:{undo}:undelete")]])
    if first == "delete":
        return Answer(
            f"Remove the project {t}? Its files in the files folder go to a trash for 30 days (Undo brings them back), "
            "its memory lines are forgotten, and your notes (its note, instructions.md, text files in them) stay as "
            "they are.",
            projectspace.delete_buttons(rec["slug"]),
        )
    return USAGE


def _threads(app, first: str, rest: str):
    """(0.13.0) A project's main chat, threads and agent: kurooto/crew."""
    from kurooto import crew
    from kurooto.crew import acts, convert

    if not crew.on(app):
        return convert.NEEDS
    if first == "convert" and rest.strip().lower() in ("all", "everything"):
        return Answer(
            "Give every project a main chat and threads? /project back <name> puts one back, with everything in it.",
            [[("Convert all", "ptc:*:go"), ("Not now", "ptc:*:no")]],
        )
    rec, tail, none = _need(app, rest)
    if rec is None:
        return none
    if first == "back":
        return convert.back(app, rec["slug"])
    if first == "convert":
        if crew.load(app, rec["slug"])["on"]:
            return f"{rec['title']} has threads already. /project back {rec['title']} puts it back."
        return Answer(convert.text(app, rec["slug"]), convert.buttons(rec["slug"]))
    if first == "agent" and not tail.strip():
        now_on = crew.opt(app, rec["slug"], "agent")
        return f"{rec['title']}'s agent is {'on' if now_on else 'off'}. /project agent {rec['title']} on|off."
    return acts.command(app, rec, tail)


def _use(app, rest: str) -> str:
    name = rest.strip().strip("\"'")
    if not name:
        slug = projectspace.scope(app)
        rec = projectspace.projects(app).get(slug) if slug else None
        return (
            f"This chat works in {rec['title']} (until /project use none, or 2 hours without a message)."
            if rec
            else "This chat isn't in a project. /project use <name> puts it in one."
        )
    if name.lower() in ("none", "off", "no", "-"):
        projectspace.set_scope(app, "")
        return "Back to the usual chat, in no project."
    rec = projectspace.find(app, name)
    if rec is None:
        return f'No project "{name}". /project lists them; /project new {name} makes one.'
    projectspace.set_scope(app, rec["slug"])
    return (
        f"This chat works in {rec['title']} now: its instructions, memory and files go with each request, and each "
        f"reply says (project: {rec['title']}). /project use none ends it, and so do 2 hours without a message."
    )


def _memory(app, rec: dict):
    rows = projectspace.memory(app, rec["slug"])
    if not rows:
        return (
            f"Nothing is kept for {rec['title']} yet. The AI keeps a line when a chat in the project settles something "
            f"(unless /project settings {rec['title']} memory off); each comes with Undo."
        )
    shown = rows[:10]
    lines = [f"{i}. {r['text'][:200]}" for i, r in enumerate(shown, 1)]
    more = f"\n…and {len(rows) - 10} more (the dashboard's Projects page lists them all)" if len(rows) > 10 else ""
    buttons = [[(f"Forget {i}", f"prj:{r['id']}:forget") for i, r in enumerate(shown[:5], 1)]]
    if len(shown) > 5:
        buttons.append([(f"Forget {i}", f"prj:{r['id']}:forget") for i, r in enumerate(shown[5:], 6)])
    return Answer(
        f"Kept for {rec['title']} ({len(rows)} lines, encrypted on this computer, never in your notes):\n"
        + "\n".join(lines)
        + more,
        buttons,
    )


def _settings(app, rec: dict, tail: str) -> str:
    m = re.fullmatch(r"(?i)(inherit|memory)(?:\s+(on|off))?", tail.strip())
    if tail.strip() and not m:
        return f"/project settings {rec['title']} [inherit on|off] [memory on|off]"
    if m and m[2]:
        key = projectspace.SETTING_WORDS[m[1].lower()]
        projectspace.set_setting(app, rec, key, m[2].lower() == "on")
    inh = projectspace.setting(app, rec["slug"], "inherit_global")
    mem = projectspace.setting(app, rec["slug"], "memory_auto")
    inherits = (
        "it also gets everything Kurooto tells your AI: your profile, how you like to be helped, what it remembers"
        if inh
        else "only its own instructions, memory and files, and the bare frame: who you are, the time, the rules"
    )
    keeps = "the AI may keep a line for it by itself, each with Undo" if mem else "the AI keeps nothing by itself"
    return (
        f"{rec['title']}: inherit {'on' if inh else 'off'} ({inherits}); "
        f"memory {'on' if mem else 'off'} ({keeps}). /project settings {rec['title']} inherit|memory on|off "
        "changes them."
    )


def listing(app) -> str:
    """Every project, from every source, with where it came from and (Help with your project on) whether the AI may
    help and its checks; then the GitHub repositories set up with /project add (Kurooto's read-only copies)."""
    from kurooto.core import repoproject

    known = sources(app)
    recs = list(repoproject.records(app).values())
    by_path = {os.path.abspath(r["path"]): r for r in recs if r.get("path")}
    watched = {os.path.abspath(Path(str(r)).expanduser()) for r in app.settings.get("research.repos") or []}
    helping = app.is_on("projects")
    helps = {str(x).lower() for x in app.settings.get("projects.help") or []}
    checks = {str(k).lower(): str(v) for k, v in (app.settings.get("projects.checks") or {}).items() if v}
    rows = []
    own = projectspace.projects(app)
    for name, folder in sorted(known.items(), key=lambda kv: kv[0].lower()):
        bits = [str(folder)]
        r = by_path.get(str(folder))
        if r:
            bits.append(f"set up from it {str(r.get('updated'))[:10]}")
        if helping:
            bits.append("helps" if name.lower() in helps else "off")
        if name.lower() in checks:
            bits.append(f"checks: {checks[name.lower()]}")
        bits += _context_bits(app, projectspace.slug_of(name))
        rows.append(f"- {name}: " + " · ".join(bits))
    for slug, rec in sorted(own.items(), key=lambda kv: kv[1]["title"].lower()):  # made with /project new: no folder
        if rec["title"] not in known:
            rows.append(f"- {rec['title']}: no repository · " + " · ".join(_context_bits(app, slug) or ["empty"]))
    copies = sorted(
        (r for r in recs if r.get("kind") == "github"), key=lambda r: str(r.get("updated") or ""), reverse=True
    )
    for r in copies[:20]:
        w = "commits followed" if os.path.abspath(r.get("path") or "") in watched else "commits not followed"
        rows.append(f"- {r.get('project') or r['label']} ← {r['label']} (updated {str(r.get('updated'))[:10]}; {w})")
    if not rows:
        return (
            "No projects yet: /project new <name> makes one with its own instructions, files and memory; "
            "/project add <github address | folder> [as <name>] sets one up from its repository; "
            "Research's /repos add <folder> works too."
        )
    tail = (
        "/project help on <name>, then /project help <name> <what to do>; the AI works in a scratch folder and you get "
        "a proposal. A GitHub repository's copy here is read only: for help with it, /project add <your own folder>."
        if helping
        else "/project update <name> reads one again. Help with your project (Features) lets the AI help with one."
    )
    return "Your projects:\n" + "\n".join(rows) + "\n\n" + tail


def _context_bits(app, slug: str) -> list[str]:
    """What a project holds of its own, for the list: instructions, files, linked folders, memory lines, the scope."""
    if not projectspace.on(app):
        return []
    st = projectspace.read(app, slug)
    bits = []
    if projectspace.instructions(app, slug):
        bits.append("instructions")
    if st["files"]:
        bits.append(f"{len(st['files'])} file{'s' if len(st['files']) != 1 else ''}")
    if st["links"]:
        bits.append(f"{len(st['links'])} linked")
    n = len(projectspace.memory(app, slug)) if projectspace.memory_on(app) else 0
    if n:
        bits.append(f"{n} memory line{'s' if n != 1 else ''}")
    if projectspace.scope(app) == slug:
        bits.append("this chat works in it")
    return bits
