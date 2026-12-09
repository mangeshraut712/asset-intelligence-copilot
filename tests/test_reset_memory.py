import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from conftest import ROOT, build_synthetic_fleet
from copilot import loader


def test_reset_memory_clears_every_memory_table_including_prefs(tmp_path):
    con = sqlite3.connect(tmp_path / "m.db")
    con.execute("CREATE TABLE memory_conversations(id INTEGER PRIMARY KEY, user_id TEXT)")
    con.execute("CREATE TABLE memory_prefs(user_id TEXT PRIMARY KEY, value TEXT)")
    con.execute("CREATE TABLE wells(asset_id TEXT)")
    con.execute("INSERT INTO memory_conversations(user_id) VALUES('U-1')")
    con.execute("INSERT INTO memory_prefs VALUES('U-1', '{\"sort_area_well\": true}')")
    con.execute("INSERT INTO wells VALUES('WELL-0001')")

    loader.reset_memory(con)

    assert con.execute("SELECT COUNT(*) FROM memory_conversations").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM memory_prefs").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM wells").fetchone()[0] == 1


def test_reset_memory_drop_removes_memory_tables(tmp_path):
    con = sqlite3.connect(tmp_path / "m.db")
    con.execute("CREATE TABLE memory_prefs(user_id TEXT PRIMARY KEY, value TEXT)")
    con.execute("CREATE TABLE wells(asset_id TEXT)")

    loader.reset_memory(con, drop=True)

    names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert names == {"wells"}



@pytest.mark.parametrize("flags", [[], ["--reset-memory"]])
def test_loader_cli_keeps_loaded_data_and_memory_on_failure(tmp_path, flags):
    data = build_synthetic_fleet(tmp_path / "sample-data")
    db = tmp_path / "copilot.db"
    loader.load([data], db)
    metadata = data / "assets" / "WELL-0001" / "metadata.json"
    replacement = json.loads(metadata.read_text())
    replacement["name"] = "new synthetic name"
    metadata.write_text(json.dumps(replacement))
    with closing(sqlite3.connect(db)) as con, con:
        con.execute("CREATE TABLE memory_prefs(value TEXT)")
        con.execute("INSERT INTO memory_prefs VALUES ('synthetic preference')")

    result = subprocess.run(
        [sys.executable, "-m", "copilot.loader", *flags, str(data), str(tmp_path / "missing")],
        cwd=ROOT,
        env={**os.environ, "AIC_DB": str(db), "AIC_LLM": "0"},
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode != 0
    assert "areas.json" in result.stderr
    with closing(sqlite3.connect(db)) as con:
        assert con.execute("SELECT name FROM wells").fetchall() == [("WELL-0001",)]
        assert con.execute("SELECT value FROM memory_prefs").fetchall() == [("synthetic preference",)]


def test_loader_cli_reset_clears_memory_after_valid_reload(tmp_path):
    data = build_synthetic_fleet(tmp_path / "sample-data")
    db = tmp_path / "copilot.db"
    loader.load([data], db)
    with closing(sqlite3.connect(db)) as con, con:
        con.execute("INSERT INTO memory_conversations(question) VALUES ('synthetic test')")
        con.execute("CREATE TABLE memory_prefs(value TEXT)")

    subprocess.run(
        [sys.executable, "-m", "copilot.loader", "--reset-memory", str(data)],
        cwd=ROOT,
        env={**os.environ, "AIC_DB": str(db), "AIC_LLM": "0"},
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )

    with closing(sqlite3.connect(db)) as con:
        assert con.execute("SELECT asset_id FROM wells").fetchall() == [("WELL-0001",)]
        assert con.execute("SELECT question FROM memory_conversations").fetchall() == []
        assert con.execute("SELECT name FROM sqlite_master WHERE name='memory_prefs'").fetchone() is None
