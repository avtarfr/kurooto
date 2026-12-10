"""Running code for the AI (0.10.3, code.on; core/coderun.py): off by default; on Linux with bubblewrap, run_python
prints, makes files in its own folder, can't reach the network, can't see the home folder or write outside its folder,
and is stopped at its time limit. These run the real sandbox (skipped without bubblewrap)."""

from __future__ import annotations

import sys

import pytest

from kurooto.core import coderun
from kurooto.core.tools import agent_tools

need = pytest.mark.skipif(coderun.bwrap() is None, reason="needs Linux with bubblewrap")


def turn_on(app):
    app.settings.set("code.on", True)
    app.settings.set("code.python", sys.executable)


def test_off_by_default(env):
    assert "run_python" not in {t.name for t in agent_tools(env.app)}
    assert "off" in coderun.run(env.app, "print(1)")


@need
def test_it_runs_prints_and_keeps_its_files(env):
    app = env.app
    turn_on(app)
    assert "run_python" in {t.name for t in agent_tools(app)}
    out = coderun.run(app, "print(6 * 7)\nopen('out.csv', 'w').write('a,b\\n1,2\\n')")
    assert out.startswith("Exit code 0") and "42" in out and "out.csv (" in out
    bad = coderun.run(app, "raise ValueError('nope')")
    assert "Exit code 1" in bad and "ValueError: nope" in bad


@need
def test_no_network_no_home_no_writes_outside_and_a_time_limit(env, tmp_path):
    import os

    from kurooto.core import places

    app = env.app
    turn_on(app)
    home = os.environ["HOME"]
    secret = app.paths.config / "secrets.json"
    notes = next(p for p in places.read_roots(app) if p.is_dir())  # a folder it may read, never write
    probe = "\n".join([
        "import socket, os",
        "try:",
        "    socket.create_connection(('1.1.1.1', 53), timeout=3); print('NET yes')",
        "except OSError: print('NET no')",
        f"print('HOME', os.path.exists({home!r}) and os.listdir({home!r}) != [])",
        f"print('SECRETS', os.path.exists({str(secret)!r}))",
        f"open({str(tmp_path / 'escaped.txt')!r}, 'w').write('x')  # /tmp is the sandbox's own",
        "try:",
        f"    open({str(notes / 'escaped.txt')!r}, 'w').write('x'); print('WROTE yes')",
        "except OSError: print('WROTE no')",
        f"print('NOTES', os.path.isdir({str(notes)!r}))",
    ])  # fmt: skip
    out = coderun.run(app, probe)
    assert "NET no" in out and "SECRETS False" in out and "WROTE no" in out and "NOTES True" in out, out
    assert not (tmp_path / "escaped.txt").exists() and not (notes / "escaped.txt").exists()
    app.settings.set("code.timeout_s", 2)
    assert "Stopped after 2 s" in coderun.run(app, "import time\ntime.sleep(30)")
