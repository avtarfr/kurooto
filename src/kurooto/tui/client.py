"""The screen's line to the running Kurooto: the dashboard's own API and live stream on 127.0.0.1, with the same key.
Nothing here talks to anything but this computer."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from functools import lru_cache
from importlib import resources


class Offline(Exception):
    """Kurooto isn't running (or stopped answering)."""


class Client:
    def __init__(self, url: str = "", token: str = ""):
        self.url, self.token = url, token
        self.stop = threading.Event()

    def find(self) -> bool:
        """Where Kurooto is listening now (it can change when Kurooto restarts)."""
        from kurooto.cli import wait_for_web
        from kurooto.core.paths import paths
        from kurooto.core.secrets import Secrets

        self.url = wait_for_web(1) or ""
        self.token = Secrets(paths().config).get("web.token") or ""
        return bool(self.url)

    def ask(self, path: str, body: dict | None = None, timeout: float = 30) -> dict:
        """GET api/<path>, or POST it with a body. What Kurooto answers, also when it says no; Offline if it can't."""
        if not self.url and not self.find():
            raise Offline
        req = urllib.request.Request(  # noqa: S310 (our own 127.0.0.1 page)
            f"{self.url}api/{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"X-Kurooto": self.token, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                out = json.loads(e.read())
            except ValueError:
                out = {}
            out = {**out, "ok": False} if isinstance(out, dict) else {"ok": False}
            if e.code == 401:  # a new key: Kurooto was set up again
                self.url = ""
        except (OSError, ValueError) as e:
            self.url = ""
            raise Offline from e
        return out if isinstance(out, dict) else {}

    def listen(self, got: Callable[[dict], None]) -> None:
        """The live stream, for as long as the screen is open: each thing to got(); {"t": "line", "up": bool} when the
        connection comes or goes. Runs in a thread of its own."""
        up = None
        while not self.stop.is_set():
            try:
                if not self.url and not self.find():
                    raise Offline
                url = f"{self.url}api/stream?t={urllib.parse.quote(self.token)}"
                with urllib.request.urlopen(url, timeout=45) as r:  # noqa: S310
                    up = True
                    got({"t": "line", "up": True})
                    for line in r:
                        if self.stop.is_set():
                            return
                        if line.startswith(b"data: ") and not line.startswith(b'data: {"t":"graph"'):
                            try:
                                got(json.loads(line[6:]))
                            except ValueError:
                                continue
            except (Offline, OSError, ValueError):
                pass
            if self.stop.is_set():
                return
            if up is not False:
                up = False
                got({"t": "line", "up": False})
            self.url = ""
            time.sleep(1.5)


@lru_cache(maxsize=1)
def guide() -> dict:
    """Every setting's entry of the settings guide (web/static/settings-guide.js): name, tip, values, format..."""
    try:
        text = resources.files("kurooto.web").joinpath("static", "settings-guide.js").read_text(encoding="utf-8")
        return json.JSONDecoder().raw_decode(text[text.index("= {") + 2 :])[0]
    except (OSError, ValueError, ModuleNotFoundError):
        return {"settings": {}, "groups": []}
