"""From your words to a card (selfbuild): your AI says whether Kurooto can already do it, and if not, the smallest
plugin that would. Only its checked fields are used: a name, sites, programs and commands Kurooto's own add-on rules
take (core/addons.py), so nothing a page or a message told the AI ends up as code or as a permission by itself."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from kurooto.core import addons
from kurooto.selfbuild import store

if TYPE_CHECKING:
    from kurooto.app import App

MAX_FEATURES = 90

ASK = """You plan plugins for Kurooto, a personal assistant that runs on its owner's computer. They asked:

<<<
{request}
>>>
{before}
What Kurooto can do now (a feature that is off only has to be turned on):
{features}

Plugins they already have:
{plugins}

First decide whether something above already does what they ask. If it does, answer only
{{"already": "one or two plain sentences: what does it, and how to use it or turn it on"}}
{change}
Otherwise plan the smallest plugin that does it well. Answer with one JSON object and nothing else:
{{
 "name": "2 to 40 lowercase letters, digits and dashes, starting with a letter, e.g. water-log{keep}",
 "title": "2 to 5 words",
 "description": "one sentence: what it does for them",
 "does": ["2 to 5 short lines, each something they'll be able to do or that will happen"],
 "commands": [{{"name": "one lowercase word, letters digits and _", "what": "what it does"}}],
 "hosts": ["every internet site it must reach, e.g. api.example.org; [] when none"],
 "programs": ["every program on the computer it must start; [] when none"],
 "example": {{"say": "one real message they'd send to use it", "expect": "what comes back, in a few words"}},
 "ask": "only when something you can't choose for them is missing: one question; else empty"
}}

Prefer no sites and no programs. Never plan something that needs a paid account, sends anything to other people, or
reads keys and passwords. A command may not be one Kurooto has."""


CHANGE = """
If they ask to change or add to one of the plugins they already have, rather than for something new, answer only
{"change": "that plugin's name, as in the brackets above"}
"""


# (0.15.0) for one Kurooto wants for itself (alive/wants.py), and for changes to those
OWN = """
This one is for Kurooto itself: it wants it because: {why}
Such a plugin runs shut off in a sandbox for good. It can have commands, sentences it understands, AI tools (Kurooto
uses them itself while it thinks and talks), timed jobs, messages to them, and a file of its own. It has no internet,
starts no programs, and can't read their notes, mail, calendar, files, settings or any other feature's data. Plan it to
need nothing more: then Kurooto adds it by itself. Only when it would be worth nothing without more, name what it needs
under "hosts", "programs" and one more field, "reads": ["what of theirs it has to read, e.g. their deadlines"]; then
they are asked first. Never about their health, money, mood or other people.
"""


def _features(app: App) -> str:
    out = []
    for m in list(app.modules.values())[:MAX_FEATURES]:
        if getattr(m, "bundle", ""):
            continue
        first = re.split(r"(?<=[.!?])\s", str(m.description or "").strip())[0][:140]
        try:
            names = [f"/{c.name}" for c in m.commands()][:6]
        except Exception:
            names = []
        off = "" if app.is_on(m.id) else " (off)"
        out.append(f"- {m.title}{off}: {first}{' ' + ' '.join(names) if names else ''}")
    return "\n".join(out)


def _plugins(app: App) -> str:
    rows = [f"- {r['manifest']['title']} ({n}): {r['manifest']['description']}"
            for n, r in addons.installed(app.paths).items()]  # fmt: skip
    return "\n".join(rows) or "- none"


def prompt(app: App, request: str, name: str = "", said: str = "", own: str = "") -> str:
    """name: a plugin of yours this changes. said: what you want different about the last card, or your answer.
    own: it's Kurooto's own, and why it wants it."""
    before = OWN.format(why=own) if own else ""
    before += f"\nAbout your last plan they said: {said}\n" if said else ""
    keep = ""
    change = "" if name else CHANGE
    if name:
        rec = addons.installed(app.paths).get(name) or {}
        try:
            now = addons.show(app.paths, name)
        except addons.AddonError:
            now = str((rec.get("manifest") or {}).get("description") or "")
        before += (
            f"\nThis changes their plugin {name}, which is now:\n{now}\n"
            "Plan the whole plugin as it will be after the change: keep everything it does now unless they ask to drop "
            'it, and don\'t answer "already" because of this plugin.\n'
        )
        keep = f"; it stays {name}"
    return ASK.format(
        request=request, before=before, features=_features(app), plugins=_plugins(app), keep=keep, change=change
    )


def taken(app: App, name: str = "") -> set[str]:
    """Command names Kurooto or another feature answers; name's own are free."""
    from kurooto.core.commands import CORE

    out = {n for names, _ in CORE for n in names}
    own = set((addons.installed(app.paths).get(name) or {}).get("manifest", {}).get("features") or [])
    for m in app.modules.values():
        if m.id in own:
            continue
        try:
            out |= {c.name for c in m.commands()}
        except Exception:  # noqa: S112 (a feature whose commands fail has none to take)
            continue
    return out


def _lines(raw, n: int, each: int) -> list[str]:
    return [" ".join(str(x).split())[:each] for x in raw if str(x).strip()][:n] if isinstance(raw, list) else []


def read(app: App, data: dict | None, name: str = "") -> tuple[dict | None, str]:
    """The AI's answer as a checked plan, or (None, why it can't be used). {"already": ...} comes back as it is, and
    {"change": name} for a plugin made here."""
    if not isinstance(data, dict):
        return None, "the plan wasn't readable"
    if str(data.get("already") or "").strip():
        return {"already": " ".join(str(data["already"]).split())[:500]}, ""
    if not name and str(data.get("change") or "").strip() in store.built(app):
        return {"change": str(data["change"]).strip()}, ""
    slug = name or re.sub(r"[^a-z0-9]+", "-", str(data.get("name") or "").lower()).strip("-")[:40]
    if not addons.NAME.fullmatch(slug):
        return None, "the plan gave it no usable name"
    if not name and slug in addons.installed(app.paths):
        slug = f"{slug[:36]}-2"
    busy = taken(app, name)
    commands = []
    for c in data.get("commands") or []:
        c = {"name": c} if isinstance(c, str) else c if isinstance(c, dict) else {}
        w = str(c.get("name") or "").lstrip("/").lower()
        if addons.WORD.fullmatch(w) and w not in busy:
            commands.append({"name": w, "what": " ".join(str(c.get("what") or "").split())[:120]})
    hosts = []
    for h in _lines(data.get("hosts"), 12, 120):
        h = re.sub(r"^https?://", "", h.lower()).split("/")[0]
        if not addons.HOST.fullmatch(h) or "." not in h.lstrip(".") or (h.startswith(".") and h.count(".") < 2):
            return None, f"the plan names a site Kurooto won't allow ({h})"
        hosts.append(h)
    programs = []
    for x in data.get("programs") or []:
        x = str(x.get("name") if isinstance(x, dict) else x)
        if not addons.PROGRAM.fullmatch(x):
            return None, f"the plan names a program Kurooto can't use ({x[:40]})"
        programs.append(x)
    ex = data.get("example") if isinstance(data.get("example"), dict) else {}
    plan = {
        "name": slug,
        "title": " ".join(str(data.get("title") or slug).split())[:60],
        "description": " ".join(str(data.get("description") or "").split())[:300],
        "does": _lines(data.get("does"), 6, 160),
        "commands": commands[:6],
        "hosts": sorted(set(hosts)),
        "programs": sorted(set(programs))[:6],
        "example": {k: " ".join(str(ex.get(k) or "").split())[:300] for k in ("say", "expect")},
        "ask": " ".join(str(data.get("ask") or "").split())[:300],
        "reads": _lines(data.get("reads"), 6, 80),  # only asked of its own ones (OWN)
    }
    if not plan["description"] and not plan["does"]:
        return None, "the plan doesn't say what it does"
    return plan, ""


def card(plan: dict, github: str, update: bool = False, repo: str = "") -> str:
    """What you say yes to. github: your account there, "" when nothing will be pushed; repo: what it's called there."""
    out = [f"{plan['title']}: {plan['description']}".strip().rstrip(":")]
    out += [f"- {x}" for x in plan["does"]]
    if plan["commands"]:
        out.append("Commands: " + ", ".join(f"/{c['name']}" for c in plan["commands"]))
    out.append("May reach: " + (", ".join(plan["hosts"]) if plan["hosts"] else "nothing on the internet"))
    out.append("May start: " + (", ".join(plan["programs"]) if plan["programs"] else "no programs"))
    if plan.get("reads"):
        out.append("Reads: " + ", ".join(plan["reads"]))
    if plan["example"]["say"]:
        out.append(f'I\'ll try it on: "{plan["example"]["say"]}"')
    if update:
        out.append("It changes the plugin you have; nothing changes until you've seen the result and tapped Update.")
    else:
        where = (
            f"{repo or 'kurooto-' + plan['name']} on your GitHub ({github})"
            if github
            else "a repository on this computer"
        )
        out.append(f"Kept in: {where}. Nothing is added or pushed until you've seen it work and tapped Add.")
    if plan["ask"]:
        out.append(f"One question first: {plan['ask']} (Change answers it.)")
    return "\n".join(out)
