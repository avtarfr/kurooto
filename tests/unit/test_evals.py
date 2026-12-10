"""Evals (0.10.3; core/evals.py, cli.py eval_command): a set loads and is checked, the brains spec reads, the judge's
score is read, the report puts cases against AIs with totals, and `kurooto eval` runs each case on each AI through the
running Kurooto. The running Kurooto is faked."""

from __future__ import annotations

import argparse
import json

import pytest

from kurooto import cli
from kurooto.core import evals


def test_load_check_score_and_brains(tmp_path):
    f = tmp_path / "set.json"
    f.write_text(json.dumps([{"prompt": "2+2?", "expect": {"contains": ["4"], "not": ["5"]}}, {"prompt": "hi"}]))
    cases = evals.load(f)
    assert [c["name"] for c in cases] == ["case 1", "case 2"]
    assert evals.check("It is 4.", cases[0]["expect"]) == (True, "")
    assert evals.check("4 or 5", cases[0]["expect"]) == (False, "has “5”")
    assert evals.check("anything", {}) == (None, "")
    assert evals.check("abc", {"regex": "^a.c$"}) == (True, "")
    assert evals.score("SCORE: 7 because") == 7.0 and evals.score("no") is None and evals.score("score: 12") == 10.0
    assert evals.brains("agy, claude:opus") == [("agy", ""), ("claude", "opus")]
    f.write_text("[]")
    with pytest.raises(ValueError):
        evals.load(f)


def test_the_report_has_cases_against_ais_and_totals():
    rows = [
        {"case": "sum", "brain": "agy", "ok": True, "passed": True, "why": "", "seconds": 4, "score": 8},
        {"case": "sum", "brain": "claude", "ok": True, "passed": False, "why": "missing “4”", "seconds": 9},
        {"case": "poem", "brain": "agy", "ok": False, "passed": None, "why": "", "seconds": None},
    ]
    r = evals.report(rows, ["agy", "claude"])
    assert "| sum | pass 8/10 4s | FAIL 9s (missing “4”) |" in r and "| poem | error |  |" in r
    assert "- **agy**: 1/1 passed, judge 8.0/10, 4 s a case, 1 failed to answer" in r
    assert "- **claude**: 0/1 passed, 9 s a case" in r


def test_kurooto_eval_runs_each_case_on_each_ai(tmp_path, monkeypatch, capsys):
    f = tmp_path / "set.json"
    f.write_text(json.dumps([{"name": "sum", "prompt": "2+2?", "expect": {"contains": ["4"]}}]))
    asked = []

    def running(path, body=None):
        if path == "run":
            asked.append(body)
            return {"ok": True, "job": f"j{len(asked)}"}
        return {"text": "4" if body["id"] == "j1" else "five", "seconds": 3}

    monkeypatch.setattr(cli, "ask_running", running)
    monkeypatch.setattr(cli, "wait_job", lambda jid, m: (True, ""))
    a = argparse.Namespace(set=str(f), brains="agy,claude:opus", no_tools=True, judge="", project="", timeout=1)
    assert cli.eval_command(a) == 0
    assert [(b["brain"], b["model"], b.get("tools")) for b in asked] == [("agy", "", False), ("claude", "opus", False)]
    out = capsys.readouterr().out
    assert "| sum | pass 3s | FAIL 3s (missing “4”) |" in out
