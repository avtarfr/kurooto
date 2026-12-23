"""A desktop notification on Windows, macOS or Linux. Best effort: if the OS refuses, nothing breaks.
Text goes in as program arguments or environment variables, never pasted into script source, so quotes can't
break out. The Windows script itself goes in as -EncodedCommand (base64 UTF-16), so its own quotes survive too.
KUROOTO_NO_DESKTOP set (a developer's scratch run, beside a scratch KUROOTO_HOME) shows nothing: such a run once popped
"removed …" on a real desktop while it tried its own removal code."""

from __future__ import annotations

import base64
import os
import shutil
import sys

from kurooto.core import proc

_WIN_TOAST = r"""
$ErrorActionPreference = 'Stop'
$title = $env:KUROOTO_TITLE; $body = $env:KUROOTO_TEXT
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast><visual><binding template="ToastGeneric"><text></text><text></text></binding></visual></toast>')
$t = $xml.GetElementsByTagName('text')
$t.Item(0).AppendChild($xml.CreateTextNode($title)) | Out-Null
$t.Item(1).AppendChild($xml.CreateTextNode($body)) | Out-Null
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show(
  [Windows.UI.Notifications.ToastNotification]::new($xml))
"""

_MAC = "on run argv\ndisplay notification (item 2 of argv) with title (item 1 of argv)\nend run"


last_id = ""  # (0.9.0) the id of the pop-up notify() just showed, where the system gives one (Linux); else ""


def notify(title: str, text: str, urgent: bool = False) -> bool:
    """Show a pop-up. Its id, where the system gives one, is left in last_id for close()."""
    global last_id
    ok, last_id = show(title, text, urgent)
    return ok


def show(title: str, text: str, urgent: bool = False) -> tuple[bool, str]:
    """A pop-up, and (0.9.0) its id where the system gives one (Linux: notify-send --print-id), so close() can take
    it down once its question is answered elsewhere; "" elsewhere (Windows, macOS: best effort, no close)."""
    title, text = str(title)[:120], str(text)[:500]
    if os.environ.get("KUROOTO_NO_DESKTOP"):  # a developer's scratch run: nothing pops up on the real desktop
        return False, ""
    try:
        if sys.platform == "win32":
            script = base64.b64encode(_WIN_TOAST.encode("utf-16-le")).decode()
            env = {**os.environ, "KUROOTO_TITLE": title, "KUROOTO_TEXT": text}
            r = proc.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", script], timeout=20, env=env
            )
        elif sys.platform == "darwin":
            r = proc.run(["osascript", "-e", _MAC, title, text], timeout=10)
        elif shutil.which("notify-send"):
            cmd = ["notify-send", "-a", "Kurooto", "-u", "critical" if urgent else "normal"]
            r = proc.run([*cmd, "--print-id", title, text], timeout=10)
            if r.ok:
                nid = (r.out or "").strip().splitlines()[-1:]
                return True, nid[0] if nid and nid[0].isdigit() else ""
            r = proc.run([*cmd, title, text], timeout=10)  # an older notify-send without --print-id
        else:
            return False, ""
        return r.ok, ""
    except Exception:
        return False, ""


def caption(title: str, text: str, nid: str = "", ms: int = 4000) -> str:
    """(0.16.1) A pop-up that is replaced as its words change (nid: what this returned the last time) and isn't kept
    afterwards. Its id; "" where the system has none (only Linux's notify-send can replace one)."""
    if os.environ.get("KUROOTO_NO_DESKTOP") or sys.platform in ("win32", "darwin") or not shutil.which("notify-send"):
        return ""
    try:
        cmd = ["notify-send", "-a", "Kurooto", "-e", "--print-id", "-t", str(ms), *(["-r", nid] if nid else [])]
        got = (proc.run([*cmd, str(title)[:120], str(text)[:500]], timeout=2).out or "").strip().splitlines()[-1:]
        return got[0] if got and got[0].isdigit() else ""
    except Exception:
        return ""


def close(nid: str) -> bool:
    """(0.9.0) Take a pop-up down by the id show() returned (Linux, through the desktop's notification service)."""
    if not str(nid or "").isdigit() or os.environ.get("KUROOTO_NO_DESKTOP") or not shutil.which("gdbus"):
        return False
    try:
        r = proc.run(
            ["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path",
             "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.CloseNotification",
             str(nid)],
            timeout=5,
        )  # fmt: skip
        return r.ok
    except Exception:
        return False
