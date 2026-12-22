"""A pretend Kurooto with one plugin in it (selfbuild), for the plugin's own tests and for the try before Add:

    from kurooto.selfbuild.testing import Plugin

    with Plugin(Path(__file__).parents[1]) as k:
        assert "logged" in k.say("/water 2")
        k.run("water_log:evening")          # a job of its now
        assert "glasses" in k.sent[-1]      # what it sent by itself

It has a home of its own (a fresh temporary folder), no AI, no phone and no desktop: nothing of yours is read or
changed. The plugin is loaded as an installed one is, held to its card.

A plugin Kurooto made for itself runs in this for good, in a sandbox (box.py): there `home` is a folder it keeps, and
what wouldn't work in the box says so (NOT_THERE).
"""

from __future__ import annotations

import asyncio
import inspect
import os
import shutil
import tempfile
import time
from pathlib import Path

SKIP = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache", ".venv")
ENV = {"KUROOTO_SECRETS": "file", "KUROOTO_NO_DESKTOP": "1"}
NOT_THERE = (  # (0.15.0) in the box: whose, what, and what to use instead
    ("scheduler", "at", "self.every for a job"),
    ("jobs", "submit", "no AI requests: offer an AI tool instead"),
    ("ask", "ask", "a command that takes the answer"),
)


def _shut(app) -> None:
    def no(what: str, instead: str):
        def gone(*_a, **_kw):
            raise RuntimeError(f"app.{what} isn't there for a plugin in the box; use {instead}")

        return gone

    for whose, what, instead in NOT_THERE:
        setattr(getattr(app, whose), what, no(f"{whose}.{what}", instead))


class Plugin:
    def __init__(self, folder: Path | str, home: Path | str | None = None):
        self._stays = home is not None
        self.home = Path(home) if home else Path(tempfile.mkdtemp(prefix="kurooto-try-"))
        self._env = {k: os.environ.get(k) for k in ("KUROOTO_HOME", *ENV)}
        os.environ.update(ENV, KUROOTO_HOME=str(self.home))
        from kurooto.app import App
        from kurooto.core import addons, overlay

        self.sent: list[str] = []  # what it sent by itself, oldest first
        self.app = App()
        self.app.notify = lambda text, **kw: self.sent.append(str(text))  # type: ignore[method-assign]
        p = self.app.paths
        self.manifest = addons.read_manifest(Path(folder))
        name = self.manifest["name"]
        dest = addons.folder(p, name)
        shutil.rmtree(dest, ignore_errors=True)  # an older one, in a home that stays
        shutil.copytree(folder, dest, ignore=SKIP)
        t = time.time()
        with addons._lock(p):
            d = addons._load(p)
            d["addons"][name] = {"name": name, "url": str(folder), "ref": "", "commit": "0" * 40, "added": t,
                                 "updated": t, "digest": addons.digest(dest), "manifest": self.manifest}  # fmt: skip
            addons._save(p, d)
        if os.environ.get("KUROOTO_BOXED"):
            _shut(self.app)
        st = overlay.reload_linked(self.app)
        row = (st.get("linked") or {}).get(name) or {}
        self.features = list(row.get("modules") or [])
        self.problems = [f"{e['where']}: {e['error']}" for e in st.get("errors") or []]
        for f in self.manifest["features"]:
            if f not in self.features:
                self.problems.append(f"the feature {f} on its card didn't load")
        for f in self.features:
            ok, why = self.app.enable(f)
            if not ok:
                self.problems.append(f"{f} can't be turned on: {why}")

    def errors(self) -> list[str]:
        """What failed since it was loaded, a caught failure in a command too."""
        from kurooto.core import overlay

        now = [f"{e['where']}: {e['error']}" for e in overlay.status(self.app).get("errors") or []]
        return [*self.problems, *(e for e in now if e not in self.problems)]

    def say(self, text: str) -> str:
        """Send it a message as you would; what comes back."""
        from kurooto.modules.base import Incoming

        got: list[str] = []
        self.app.handle(Incoming(str(text), via="app", respond=lambda t, buttons=None: got.append(str(t))))
        return "\n".join(got)

    def run(self, job: str) -> None:
        """Run one of its jobs now ("water_log:evening")."""
        j = self.app.scheduler.get(job)
        if j is None:
            raise AssertionError(f"there's no job {job}")
        r = self.app.scheduler.actions[j.action](j.payload or {})
        if inspect.isawaitable(r):

            async def wait():
                return await r

            asyncio.run(wait())

    def close(self) -> None:
        from kurooto.core import addons, fence

        self.app.close()
        fence.remove(addons.package(self.manifest["name"]))
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if not self._stays:
            shutil.rmtree(self.home, ignore_errors=True)

    def __enter__(self) -> Plugin:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
