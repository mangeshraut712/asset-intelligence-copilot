"""Repair-cost answers must honour the asked window, not just its starting calendar year."""
import sqlite3
import datetime as dt
import pytest

from copilot import agent, loader
from copilot import tools as T
from copilot import query as Q


def _fleet(tmp_path):
    c = sqlite3.connect(tmp_path / "c.db")
    c.row_factory = sqlite3.Row
    c.executescript(loader.RAW_SCHEMA + loader.MEM_SCHEMA)
    c.execute("INSERT INTO users VALUES('U-201','Pat','ops',NULL)")
    c.execute("INSERT INTO wells(asset_id,well_type,area_id) VALUES('WELL-0001','T200','A-1')")
    for mid, started, cost in (("MNT-1", "2025-11-01T08:00:00Z", 100), ("MNT-2", "2026-09-01T08:00:00Z", 300), ("MNT-3", "2025-02-01T08:00:00Z", 1000), ("MNT-4", "2026-12-01T08:00:00Z", 700)):
        c.execute(
            "INSERT INTO maintenance(maintenance_id,asset_id,started_at,maintenance_type,cost_total) VALUES(?,?,?,?,?)",
            (mid, "WELL-0001", started, "corrective", cost),
        )
    c.commit()
    return c


def _ask(monkeypatch, tmp_path, question):
    c = _fleet(tmp_path)
    monkeypatch.setattr(agent, "db", lambda: c)
    monkeypatch.setattr(T, "db", lambda: c)
    monkeypatch.setattr(agent, "SIM_DAY", None)
    return agent.Copilot().ask(question, "U-201", "t")


def test_repair_cost_over_a_rolling_window_spans_both_years(monkeypatch, tmp_path):
    # Trailing 12 months (today is 2026-10-17) holds MNT-1 (2025-11) and MNT-2 (2026-09) but not MNT-3.
    # The handler used only the start year, so it summed calendar 2025: USD 1,100 (2 jobs).
    r = _ask(monkeypatch, tmp_path, "What did repairs cost for WELL-0001 in the last 12 months?")
    assert "USD 400 (2 jobs)" in r["text"]
    assert sorted(r["citations"]) == ["MNT-1", "MNT-2"]


def test_repair_cost_for_a_calendar_year_is_unchanged(monkeypatch, tmp_path):
    r = _ask(monkeypatch, tmp_path, "What did repairs cost for WELL-0001 in 2025?")
    assert "USD 1,100 (2 jobs)" in r["text"]


def test_current_calendar_year_keeps_later_jobs(monkeypatch, tmp_path):
    result = _ask(monkeypatch, tmp_path, "What did repairs cost for WELL-0001 in 2026?")
    assert "Repair costs in 2026" in result["text"]
    assert "USD 1,000 (2 jobs)" in result["text"]
    assert sorted(result["citations"]) == ["MNT-2", "MNT-4"]


@pytest.mark.parametrize("phrase,day", [
    ("this month", dt.date(2026, 10, 1)),
    ("after last month", dt.date(2026, 10, 1)),
    ("this quarter", dt.date(2026, 10, 1)),
    ("this year", dt.date(2026, 1, 1)),
    ("after last year", dt.date(2026, 1, 1)),
])
def test_first_day_cost_windows_include_only_the_current_day(monkeypatch, tmp_path, phrase, day):
    c = _fleet(tmp_path)
    c.execute("INSERT INTO maintenance(maintenance_id,asset_id,started_at,maintenance_type,cost_total) VALUES(?,?,?,?,?)",
              ("MNT-TODAY", "WELL-0001", f"{day}T08:00:00Z", "corrective", 50))
    c.commit()
    monkeypatch.setattr(agent, "db", lambda: c)
    monkeypatch.setattr(T, "db", lambda: c)
    for module in (agent, T, Q):
        monkeypatch.setattr(module, "TODAY", day)
    result = agent.Copilot().ask(f"What did repairs cost for WELL-0001 {phrase}?", "U-201", "t")
    assert "USD 50 (1 jobs)" in result["text"]
    assert result["citations"] == ["MNT-TODAY"]
    assert Q.parse_window(phrase)[:2] == (day, day)
