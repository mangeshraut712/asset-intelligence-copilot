"""Offline regression for question input checks before an explicit reset."""

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_eval(tmp_path, path, database):
    return subprocess.run(
        [sys.executable, "-m", "eval.run_questions", str(path), "--fresh", "--out", str(tmp_path / "report")],
        cwd=tmp_path,
        env={
            "PATH": os.defpath,
            "HOME": str(tmp_path),
            "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "AIC_DB": str(database),
            "AIC_LLM": "0",
        },
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

@pytest.mark.parametrize(
    ("questions", "problem"),
    [
        (None, "No such file"),
        ("[", "Expecting value"),
        ('{"q":"Not a list"}', "must be a non-empty list"),
        ('[{"id":"Q1"}]', "entry 1"),
        ('[{"id":"Q1","q":"What changed?","expect":1}]', "expect must be a list"),
    ],
)
def test_bad_question_input_does_not_reset_memory(tmp_path, questions, problem):
    database = tmp_path / "synthetic.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE memory_sample (note TEXT)")
        connection.execute("INSERT INTO memory_sample VALUES (?)", ("synthetic note",))

    path = tmp_path / "questions.json"
    if questions is not None:
        path.write_text(questions, encoding="utf-8")
    result = run_eval(tmp_path, path, database)

    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT note FROM memory_sample").fetchall() == [("synthetic note",)]
    assert result.returncode != 0
    assert problem in result.stderr
    assert "Traceback" not in result.stderr
    assert not (tmp_path / "report.json").exists()


def test_valid_plain_text_file_still_writes_both_reports(tmp_path):
    database = tmp_path / "synthetic.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE memory_sample (note TEXT)")
        connection.execute("INSERT INTO memory_sample VALUES (?)", ("synthetic note",))
        connection.execute("CREATE TABLE users (user_id TEXT, name TEXT)")
    path = tmp_path / "questions.txt"
    path.write_text("?\n", encoding="utf-8")

    result = run_eval(tmp_path, path, database)

    assert result.returncode == 0, result.stderr
    answers = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert [(answer["id"], answer["question"]) for answer in answers] == [("Q1", "?")]
    assert "## Q1" in (tmp_path / "report.md").read_text(encoding="utf-8")
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT note FROM memory_sample").fetchall() == []
