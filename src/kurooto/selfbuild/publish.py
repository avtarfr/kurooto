"""A plugin's repository on your own GitHub (selfbuild), through GitHub's gh, which you signed in: Kurooto never sees
or keeps a token. Only your tap on Add or Update gets here (core/tap.py: repo.publish), after scan.py found nothing.
Commits carry GitHub's no-reply address, never your email."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import proc, scratch

if TYPE_CHECKING:
    from kurooto.app import App

FEATURE = "Build plugins"
HELPER = ("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential")  # gh's own sign-in, this once
NOBODY = ("Kurooto", "kurooto@localhost")


def _gh(*args: str, cwd: Path | None = None, timeout: float = 60) -> proc.Result | None:
    from kurooto.core import egress

    exe = proc.which("gh")
    if not exe:
        return None
    egress.handed("gh", FEATURE)
    return proc.run([exe, *args], cwd=cwd, timeout=timeout, env={**os.environ, "GH_PROMPT_DISABLED": "1"})


def account(app: App) -> dict | None:
    """{"login", "email"} of the GitHub account gh is signed in to; None without one (or with selfbuild.github off)."""
    if app.settings.get("selfbuild.github") is False:
        return None
    r = _gh("api", "user", "--jq", r'"\(.id) \(.login)"')
    m = re.fullmatch(r"(\d+) ([A-Za-z0-9-]{1,39})", (r.out or "").strip()) if r is not None and r.ok else None
    return {"login": m[2], "email": f"{m[1]}+{m[2]}@users.noreply.github.com"} if m else None


def identity(who: dict | None) -> list[str]:
    name, mail = (who["login"], who["email"]) if who else NOBODY
    return ["-c", f"user.name={name}", "-c", f"user.email={mail}", "-c", "commit.gpgsign=false"]


def called(app: App, name: str) -> str:
    """The repository's name on GitHub: selfbuild.repo_name with the plugin's in it. What GitHub wouldn't
    take is kurooto-<name> instead."""
    want = str(app.settings.get("selfbuild.repo_name") or "").strip().replace("{name}", name)
    return want if re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,99}", want) else f"kurooto-{name}"


def push(app: App, repo: Path, name: str, title: str, public: bool, who: dict) -> tuple[str, str]:
    """(its address, "") once it's on GitHub, or ("", why not). Makes the repository the first time."""
    from kurooto.core import egress

    has = scratch.git(app, repo, "remote", "get-url", "origin")
    url = has.out.strip() if has.ok else ""
    if not url:
        full = f"{who['login']}/{called(app, name)}"
        r = _gh("repo", "create", full, "--public" if public else "--private", "--description",
                f"{title}: a plugin for Kurooto"[:300], cwd=repo, timeout=120)  # fmt: skip
        if r is None or not r.ok:
            return "", f"GitHub didn't make {full}: {((r.err or r.out) if r else 'gh is missing').strip()[-200:]}"
        url = f"https://github.com/{full}.git"
        scratch.git(app, repo, "remote", "add", "origin", url)
    egress.handed("git", FEATURE)
    r = scratch.git(app, repo, *HELPER, "push", "-q", "-u", "origin", "HEAD:main", timeout=180)
    if not r.ok:
        return "", f"pushing it failed: {(r.err or r.out).strip()[-200:]}"
    return re.sub(r"\.git$", "", url), ""
