"""A repair with no completed_at is still open, so it must be named as the downtime cause."""
import datetime as dt
import sqlite3

from copilot import loader, tools


def _db(completed_at):
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(loader.RAW_SCHEMA + loader.MEM_SCHEMA)
    c.execute("INSERT INTO wells(asset_id, well_type, area_id) VALUES ('WELL-9001', 'T200', 'A-1')")
    c.execute(
        "INSERT INTO inspections(inspection_id, asset_id, inspected_at, date, ambient_temp_c, wellhead_temp_c, spill_detected) "
        "VALUES ('INS-9001-0001', 'WELL-9001', '2026-10-01T12:00:00Z', '2026-10-01', 10.0, 12.0, 0)"
    )
    c.execute(
        "INSERT INTO maintenance(maintenance_id, asset_id, started_at, completed_at, maintenance_type, issue) "
        "VALUES ('MNT-9001-001', 'WELL-9001', '2026-09-28T08:00:00Z', ?, 'corrective', 'pump failure')",
        (completed_at,),
    )
    c.commit()
    return c


def _events(monkeypatch, completed_at):
    conn = _db(completed_at)
    monkeypatch.setattr(tools, "db", lambda: conn)
    res = tools.downtime(["WELL-9001"], dt.date(2026, 9, 1), dt.date(2026, 10, 17))
    return res[0]["events"]


def test_open_repair_without_completion_date_is_the_cause(monkeypatch):
    events = _events(monkeypatch, None)
    assert len(events) == 1
    assert "MNT-9001-001" in events[0]["cause"]


def test_completed_repair_overlapping_the_inspection_is_still_the_cause(monkeypatch):
    events = _events(monkeypatch, "2026-10-02T08:00:00Z")
    assert "MNT-9001-001" in events[0]["cause"]


def test_repair_finished_long_before_the_inspection_is_not_the_cause(monkeypatch):
    events = _events(monkeypatch, "2026-09-20T08:00:00Z")
    assert events[0]["cause"] == "no recorded cause"
