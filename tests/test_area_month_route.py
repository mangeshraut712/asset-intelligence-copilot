"""'by area and month' must only become a spill heatmap when the question is about spills."""
import sqlite3

from copilot import agent, loader
from copilot import tools as T


def _ask(monkeypatch, tmp_path, question):
    c = sqlite3.connect(tmp_path / "r.db")
    c.row_factory = sqlite3.Row
    c.executescript(loader.RAW_SCHEMA + loader.MEM_SCHEMA)
    c.execute("INSERT INTO users VALUES('U-201','Pat','ops',NULL)")
    c.commit()
    monkeypatch.setattr(agent, "db", lambda: c)
    monkeypatch.setattr(T, "db", lambda: c)
    monkeypatch.setattr(agent, "SIM_DAY", None)
    return agent.Copilot().ask(question, "U-201", "t")


def test_downtime_by_area_and_month_is_not_a_spill_heatmap(monkeypatch, tmp_path):
    # The route never checked the subject, so this was answered with spill data.
    r = _ask(monkeypatch, tmp_path, "Show downtime by area and month this year")
    assert "spill" not in r["text"].lower()
    assert r["visual"] is None or r["visual"]["type"] != "heatmap"


def test_spills_by_area_and_month_still_routes_to_the_heatmap(monkeypatch, tmp_path):
    r = _ask(monkeypatch, tmp_path, "Show 2026 spills by geographic area and month.")
    assert r["visual"]["type"] == "heatmap"
