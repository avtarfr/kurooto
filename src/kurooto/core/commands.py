"""The command table and /help (Telegram and the phone app's chat; the same function): every /command, Kurooto's own
(CORE, answered in App.handle) and each feature's (Module.commands()), and the plain words each feature understands at
once (Intent.examples), in groups, each with its page in the user wiki.

    /help           every command there is, a line each, by group (0.12.1); a feature that's off says so
    /help <group>   one group in full (talking, reminders, calls, ...): what each command does, what you can just
                    say, the features in it that are off, and its wiki page
    /help all       every group in full
    /help <word>    what matches it, on or off

Every message stays under Telegram's 4096 characters (LIMIT): a list that won't fit one goes on in the next, never cut
short. every() is the one list, also behind the "/" menus (Telegram's, the phone app's, the dashboard chat's).
A feature that isn't in a group lands in "More".
tests/unit/test_help.py fails when a command registered anywhere isn't in /help, or when a plain-English request
(a feature's Intent or one of Kurooto's own, CORE_SAY) isn't.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.app import App
    from kurooto.modules.base import Command, Intent, Module

LIMIT = 3900  # characters per message (Telegram takes 4096)

# Kurooto's own commands, answered in App.handle whatever is on: (names, what it does)
CORE: tuple[tuple[tuple[str, ...], str], ...] = (
    (("q", "questions"), "open questions I asked you (reply to one to answer it)"),
    (("jobs",), "what the AI is working on and what waits, with Cancel buttons"),
    (
        ("proposals",),
        "the AI's changes to your files waiting for your OK (Apply, Change, Discard); /proposals <number> shows one "
        "with its diff; /proposals apply|discard|undo <id>",
    ),
    (("threads",), 'what you\'re in the middle of, with Done, Drop and Undo; also "did I finish that thing?"'),
    (("tidied",), "duplicates I sorted out by myself in the last 30 days (what, why, Undo)"),
    (
        ("help", "start"),
        "every command; /help <group> shows one group in full, /help <word> finds a command or feature",
    ),
    (("aboutme",), "what I know about you (your profile's In-brief part), and where to edit it"),
    (("persona",), "your persona card: how I talk to you (/persona tone: plain, /persona clear)"),
    (
        ("inferred",),
        "what was set up from what you said (a project, a class, a meeting), with /inferred undo <id>; /inferred "
        "scan looks over your recent chats and journal now",
    ),
    (("forget",), "forget what I kept of our conversations: /forget 7d (or 2w, 12h), /forget all (asks first)"),
    (("gists",), "one line of what each forgotten call or request decided; /gists <words> finds them"),
    (
        ("memory",),
        'what I remember (encrypted): /memory <words> finds, /memory forget 3, /memory export; also "when did I '
        'last talk to Prof Ortiz?", "what was I doing last Thursday?"',
    ),
    (
        ("run",),
        "every nightly process that's on, now, in order: /run all (books, inbox, concept graph, look-alike notes, "
        "garden) with a progress line; /run all status, /run all stop",
    ),
    (("helper",), "the offline helper: on, off, test"),
    (
        ("installed",),
        "what Kurooto installed on this computer (programs, Ollama models) with sizes and what uses each; Remove… "
        "asks first, and only what Kurooto put there goes",
    ),
    (
        ("plan",),
        "a plan first: /plan <task> shows the steps with Go and Cancel, then does them in turn (Continue if stopped)",
    ),
    (
        ("agents",),
        "sub-agents that work on a task at the same time: /agents <task> splits it and puts their results together "
        "(you see the parts with Go first); /agents status, /agents stop",
    ),
    (
        ("loop", "agent"),
        "keep going until it's done: /loop <goal> shows a plan with Go, then works in rounds, each checked (Continue "
        "if stopped); /loop edit <id> <steps>, /loop status",
    ),
    (
        ("rewind",),
        "wind back the files an AI request changed: /rewind lists them, /rewind <id> [<step>], /rewind undo <id>",
    ),
    (
        ("mcp",),
        "the MCP hub: servers whose tools every AI gets; /mcp add <name> <command | https address>, /mcp test|remove|"
        "on|off <name>, /mcp read-only <name> on|off (tools that change things ask first)",
    ),
    (("egress",), "where my requests went in the last 7 days: each host and feature, requests, bytes, any blocked"),
    (("health",), "what isn't working, with Fix buttons (/health now checks online too)"),
    (("fixme",), "what's wrong and what to do, by rules (no AI needed); /fixme <what you see>, /fixme ai explains"),
    (("keep",), "what you used of each feature that's on (last 30 days); /keep <feature> offers Quiet and Off"),
    (("calm",), "messages that come by themselves: today's count, the limit and what waits"),
    (("why",), "why the last message that came by itself came"),
    (
        ("notes",),
        "a course's notes as one PDF: /notes pdf <course>; /notes pdf template: a copy of the template to edit",
    ),
    (
        ("project",),
        "your projects: /project lists them; /project add <github address | folder> [as <name>] sets one up from its "
        "repository, /project update <name>; /project help on|off <name>, /project help <name> <what to do> (a "
        'proposal comes back), /project checks <name> <command>|off; also "set up my project from '
        'github.com/owner/name", "help with my thesis: fix the failing test". A project has its own context too: '
        "/project new <name>, /project instructions <name> [text] (its system prompt), /project add <name> as a reply "
        "to a file, /project files <name>, /project link <name> <folder> (read in place), /project memory <name>, "
        "/project use <name> | none (this chat works in it), /project settings <name>, /project remove <name> <file>, "
        "/project delete <name>; the dashboard's Projects page does the same",
    ),
)
SYNC = (("sync",), "sync everything that's on (Classroom, calendar, research, notes brain)")  # while Notes sync is off

# What Kurooto understands in plain words by itself, outside any feature's Intents (App.handle): (group, what it is,
# examples, the setting or feature it needs, "" for none). tests/unit/test_help.py checks each example is understood.
CORE_SAY: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("talking", "threads", ("did I finish that thing?", "that thing is done"), ""),
    ("privacy", "memory", ("when did I last talk to Prof Ortiz?", "what was I doing last Thursday?"), ""),
    ("notes", "sync", ("sync everything",), ""),
    (
        "teaching",
        "set up from what you say",
        (
            "I got a project under Prof Ortiz",
            "every Monday at 9 I have a Linear Algebra lab",
            "by LA I mean Linear Algebra",
        ),
        "infer.on",
    ),
    ("research", "meeting minutes", ("about the meeting with Prof Ortiz: we fixed the forcing",), "chat"),
    (
        "settings",
        "quieter messages",
        (
            "why did you send that?",
            "less of this",
            "stop the after-class questions",
            "send me what's waiting",
            "how many messages today?",
        ),
        "notify.calm.talk",
    ),
    (
        "projects",
        "a project from its repository",
        ("set up my project from github.com/ana-ruiz/glacier-flow",),
        "repo_projects.on",
    ),
)


@dataclass(frozen=True)
class Group:
    key: str  # /help <key>
    title: str
    page: str  # docs/wiki/user/<page>.md
    modules: tuple[str, ...] = ()
    core: tuple[str, ...] = ()  # first names in CORE (and "sync")
    moved: tuple[str, ...] = ()  # commands of a feature in another group that belong here (Telegram's /hold)


GROUPS: tuple[Group, ...] = (
    Group(
        "talking",
        "Talking",
        "talking-to-kurooto",
        ("telegram", "chat", "voice_notes"),
        ("q", "jobs", "threads", "help"),
    ),
    Group("voice", "Voice", "voice", ("voice",)),
    Group("face", "Face presence", "face", ("face",)),
    Group("reminders", "Reminders and deadlines", "reminders-and-deadlines", ("reminders", "deadlines", "startby")),
    Group(
        "classes",
        "Classes and calendar",
        "classes-and-timetable",
        ("subjects", "commitments", "classpacks", "doubts", "capture", "calendar"),
    ),
    Group("study", "Study", "books-and-study", ("study", "books", "handwritten", "drafts")),
    Group("quiz", "Quiz and exams", "quiz-and-exams", ("quiz", "exam_season", "hints")),
    Group("calls", "Calls and phone", "calls", ("calls", "alarm", "lidsafe"), moved=("hold", "calls")),
    Group("checkins", "Check-ins and journal", "check-ins-and-journal", ("checkins", "dreaming", "weekly", "quests")),
    Group(
        "notes",
        "Notes",
        "notes-and-concept-graph",
        ("library", "gbrain", "notes_sync", "integrate", "files", "sorter", "finder"),
        ("sync", "notes", "tidied"),
    ),
    Group("projects", "Projects and proposals", "proposals", ("projects", "threads"), ("project", "proposals")),
    Group("brain", "Brain", "mind", ("mind", "alive")),
    Group("skills", "Skills and routines", "skills-and-routines", ("skills",)),
    Group("plugins", "Plugins built here", "selfbuild", ("selfbuild",)),
    Group(
        "arena",
        "Agents, competition and ring mode",
        "arena",
        ("compete", "ring"),
        ("agents", "loop", "plan", "rewind"),
        moved=("deep",),
    ),
    Group("research", "Research", "research", ("research", "research_addon")),
    Group(
        "google",
        "Google",
        "google",
        (
            "google",
            "classroom_notes",
            "mail_digest",
            "reply_drafts",
            "digest_email",
            "agent_plan",
            "google_calendar",
            "drive_upload",
        ),
    ),
    Group(
        "teaching",
        "Teaching Kurooto",
        "teaching-kurooto",
        ("remember", "retro", "learning", "cases"),
        ("aboutme", "persona", "inferred"),
    ),
    Group("privacy", "Privacy and memory", "privacy", (), ("forget", "gists", "memory", "egress")),
    Group(
        "settings",
        "Settings and upkeep",
        "your-computer",
        ("backups", "profile", "space", "local_models", "awake", "terminals", "terminal", "overlay"),
        ("health", "fixme", "keep", "calm", "why", "helper", "installed", "run", "mcp"),
    ),
)
MORE = Group("more", "More", "index")  # a feature no group names (an add-on, a new one)


def wiki(page: str = "") -> str:
    from kurooto.update.updater import PAGES

    return f"{PAGES}/wiki/user/{page}.html" if page else f"{PAGES}/wiki/"


def group_of(module_id: str) -> Group:
    return next((g for g in GROUPS if module_id in g.modules), MORE)


def find_group(word: str) -> Group | None:
    w = word.strip().lower()
    return next((g for g in (*GROUPS, MORE) if w in (g.key, g.title.lower())), None)


def _short(m: Module) -> str:
    return m.title.split(" (")[0]


def _commands(app: App, m: Module) -> list[Command]:
    try:
        return list(m.commands())
    except Exception as e:  # one feature's mistake never hides the others' commands
        app.events.emit("commands_failed", module=m.id, error=str(e)[:200])
        return []


def _intents(app: App, m: Module) -> list[Intent]:
    try:
        return list(m.intents())
    except Exception as e:  # a feature's intents failing must not take /help down
        app.events.emit("module_failed", module=m.id, error=f"in /help: {e}"[:300])
        return []


def _extra(app: App, m: Module, names: set[str]) -> list[str]:
    """Lines a feature adds to its help that aren't one of its commands ("/<skill> …  runs a skill")."""
    try:
        lines = [str(x) for x in m.help()]
    except Exception:
        return []
    return [x for x in lines if x.startswith("/") and x[1:].split(None, 1)[0].strip(",") not in names]


def _core(app: App, name: str) -> tuple[tuple[str, ...], str] | None:
    if name == "sync":
        return None if app.is_on("notes_sync") else SYNC
    if name == "notes" and not app.is_on("subjects"):  # /notes pdf <course>: listed once you have courses
        return None
    return next((c for c in CORE if c[0][0] == name), None)


def _core_said(app: App, g: Group) -> list[str]:
    """Kurooto's own plain-English requests in this group (CORE_SAY), when what they need is on."""
    out = []
    for key, _what, examples, needs in CORE_SAY:
        if key != g.key:
            continue
        if needs and not (app.is_on(needs) if "." not in needs else app.settings.get(needs)):
            continue
        out.append(", ".join(f'"{x}"' for x in examples))
    return out


def _say(it: Intent) -> str:
    """A request as /help shows it: its example phrasings, or what it does when it has none."""
    return ", ".join(f'"{x}"' for x in it.examples) if it.examples else it.description


def _line(names: tuple[str, ...], text: str) -> str:
    return f"{', '.join('/' + n for n in names)}  {text}"


def _parts(app: App, g: Group, on: list[Module]):
    """(command lines, plain-word lines, command names) of a group, for the features that are on."""
    lines, said, names = [], _core_said(app, g), []
    for n in g.core:
        c = _core(app, n)
        if c:
            lines.append(_line(*c))
            names += c[0]
    for m in on:
        mine = group_of(m.id) == g
        cmds = [c for c in _commands(app, m) if (mine and c.name not in _moved()) or c.name in g.moved]
        if not mine and not cmds:
            continue
        lines += [_line((c.name,), c.help) for c in cmds]
        names += [c.name for c in cmds]
        if mine:
            lines += _extra(app, m, {c.name for c in _commands(app, m)})
            for it in _intents(app, m):
                said.append(_say(it))
    return lines, said, names


SHORT = 110  # characters of what a command does, in the list of all of them


def short(text: str) -> str:
    """A command's help as one short line: up to its first "(" or ";", cut between words."""
    t = " ".join(text.split())
    head = re.split(r" \(|; ", t, maxsplit=1)[0].strip()
    t = head if len(head) >= 3 else t
    return t if len(t) <= SHORT else t[:SHORT].rsplit(" ", 1)[0].rstrip(",:;") + "…"


def every(app: App) -> list[tuple[Group, tuple[str, ...], str, bool]]:
    """Every command there is: (its group, its names, what it does, whether it's on), by group; your skills too."""
    on = [*app.enabled(), *app.basics()]
    out = []
    for g in (*GROUPS, MORE):
        for n in g.core:
            c = SYNC if n == "sync" and not app.is_on("notes_sync") else next((x for x in CORE if x[0][0] == n), None)
            if c:
                out.append((g, c[0], c[1], True))
        for m in app.modules.values():
            mine = group_of(m.id) == g
            for c in _commands(app, m):
                if (mine and c.name not in _moved()) or c.name in g.moved:
                    out.append((g, (c.name,), c.help, m in on))
        sk = app.modules.get("skills")
        if g.key == "skills" and sk is not None and sk in on:
            taken = sk.reserved()
            for name, skill in sorted(sk.all().items()):
                if not skill.internal and name not in taken:
                    out.append((g, (name,), skill.description or "a skill of yours", True))
    once: dict[str, tuple] = {}  # /notes and /sync have two answers each (Kurooto's own, and a feature's): one line
    for g, names, what, live in out:
        if (was := once.get(names[0])) is None:
            once[names[0]] = (g, names, what, live)
        else:
            both = was[2] if names[0] == "sync" else f"{short(was[2])}, or {short(what)}"
            once[names[0]] = (*was[:2], both, was[3] or live)
    return list(once.values())


def _moved() -> set[str]:
    return {n for g in GROUPS for n in g.moved}


def section(app: App, g: Group, on: list[Module], offs: bool) -> str:
    """One group: its title and wiki page, each command with what it does, what you can just say, and (offs) the
    features in it that are off."""
    lines, said, _ = _parts(app, g, on)
    out = [f"{g.title} (more: {wiki(g.page)})", *lines]
    if said:
        out += ["Just say:", *(f"- {s}" for s in dict.fromkeys(said))]
    if g.key == "settings":  # the settings guide (0.8.10): every setting, what it does and when you'd change it
        out.append(f"Every setting explained, one entry each: {wiki('settings-guide')}")
    if offs:
        off = [m for m in app.modules.values() if group_of(m.id) == g and m not in on and m.title]
        for m in off:
            cmds = " ".join(f"/{c.name}" for c in _commands(app, m))
            out.append(f"Off: {_short(m)}{f' ({cmds})' if cmds else ''}. Features → {_short(m)} → Turn on.")
        if len(out) == 1:
            out.append("Nothing here yet.")
    return "\n".join(out)


def _footer(app: App) -> list[str]:
    out = []
    if app.app_main():
        out.append("You talk to me in the phone app's chat; Telegram is optional (Features → Telegram).")
    # a bundle's members (Check my draft in the Research add-on) are turned on with their bundle, not one by one
    offs = [m for m in app.modules.values() if not app.is_on(m.id) and m.title and not getattr(m, "bundle", "")]
    off = [m.title for m in offs if not getattr(m, "extra", False)]
    extras = len(offs) - len(off)  # add-ons that come with Kurooto: named in Features, counted here
    if off:
        out.append(
            f"Off right now ({len(off)}): "
            + ", ".join(off)
            + (f"; and {extras} add-on{'s' if extras != 1 else ''}" if extras else "")
            + ". /help <name> says what one does."
        )
    if not app.is_on("chat"):
        out.append("(Chat is off, so free text isn't sent to an AI.)")
    out.append(f"Everything, with examples, settings and fixes: {wiki()}")
    return out


def split(text: str) -> list[str]:
    """A text as messages under LIMIT, broken between lines; nothing is left out."""
    out = [""]
    for line in text.split("\n"):
        for piece in [line[i : i + LIMIT] for i in range(0, len(line), LIMIT)] or [""]:
            if out[-1] and len(out[-1]) + 1 + len(piece) > LIMIT:
                out.append(piece)
            else:
                out[-1] += ("\n" if out[-1] else "") + piece
    return [x.strip("\n") for x in out if x.strip()]


def help(app: App, arg: str = "") -> list[str]:
    """/help's messages, each under LIMIT characters."""
    on = app.enabled()
    on += [m for m in app.basics() if m not in on]  # Telegram's /pause, /focus... in the phone app's chat
    word = (arg or "").strip().lower()
    if word == "all":
        return [p for g in (*GROUPS, MORE) if _shown(app, g, on, True) for p in split(section(app, g, on, offs=True))]
    g = find_group(word) if word else None
    if g is not None:
        return split(section(app, g, on, offs=True))
    if word:
        return split(find(app, word))
    rows = every(app)
    out = [
        f"{app.name}, your assistant. Plain words work; so do these {len(rows)} commands. /help <group> shows a group "
        "in full, with what you can just say; /help <word> finds one."
    ]
    for g in (*GROUPS, MORE):
        mine = [r for r in rows if r[0] == g]
        if mine:
            out += ["", f"{g.title} (/help {g.key}; {wiki(g.page)})"]
            out += [_line(names, short(what)) + ("" if live else " (off)") for _, names, what, live in mine]
    if any(not live for *_, live in rows):
        out += ["", '(off): its feature is off; Features → Turn on, or say "turn on" and its name.']
    out += ["", *_footer(app)]
    return split("\n".join(out))


def _shown(app: App, g: Group, on: list[Module], offs: bool) -> bool:
    lines, said, _ = _parts(app, g, on)
    return bool(lines or said) or (offs and any(group_of(m.id) == g for m in app.modules.values()))


def find(app: App, word: str) -> str:
    """/help <word>: Kurooto's own commands and every feature, on or off, whose name, commands or requests match."""
    on = app.enabled()
    on += [m for m in app.basics() if m not in on]  # /focus... answer in the app's chat: not "off"
    hits: list[str] = []
    for names, h in (*CORE, SYNC):
        if any(word in n for n in names) or word in h.lower():
            hits.append(_line(names, h))
    for _key, what, examples, _needs in CORE_SAY:
        if word in what or any(word in x.lower() for x in examples):
            hits.append(f"{what[:1].upper() + what[1:]}: just say " + ", ".join(f'"{x}"' for x in examples))
    named: list[str] = []  # (0.11.0) features called that come first: a long answer is cut at its end
    for m in app.modules.values():
        state = "" if m in on else ' (off: turn it on in Features, or say "turn on ' + m.title.lower() + '")'
        about = f"{m.title} {m.description}".lower()
        cmds = [c for c in _commands(app, m) if word in c.name or word in c.help.lower()]
        said = [
            i for i in _intents(app, m) if word in i.description.lower() or any(word in x.lower() for x in i.examples)
        ]
        if word in about or cmds or said:
            into = named if word in m.title.lower() else hits
            into.append(f"{m.title}{state}: {m.description}")
            into += [f"  /{c.name}  {c.help}" for c in cmds]
            into += [f"  - {_say(i)}" for i in said]
    hits = named + hits
    if not hits:
        return f'Nothing here matches "{word}". The user wiki has everything: {wiki()}'
    return "\n".join([f'About "{word}":', *hits, "", f"More in the user wiki: {wiki()}"])
