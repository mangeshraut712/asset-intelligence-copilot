"""now() must follow the dataset clock, not the wall clock."""
import datetime as dt
from copilot import agent
from copilot import tools as T


def test_now_follows_dataset_today_when_sim_day_unset():
    """The sample dataset's 'today' is AIC_TODAY (default 2026-10-17).

    earlier_wells and stored facts compare dates against now()[:10]. If SIM_DAY
    is unset, the default server path used wall-clock datetime.now(), so on
    2026-11-10 a conversation was stamped 24 days in the future of the dataset
    and 'yesterday' lookups compared against the wrong cutoff.
    """
    prev = agent.SIM_DAY
    try:
        agent.SIM_DAY = None
        assert agent.now()[:10] == str(T.TODAY)
        agent.SIM_DAY = 0
        assert agent.now()[:10] == str(T.TODAY)
        agent.SIM_DAY = 2
        assert agent.now()[:10] == str(T.TODAY + dt.timedelta(days=2))
    finally:
        agent.SIM_DAY = prev


def test_briefing_handles_a_leap_day_dataset_clock(monkeypatch):
    import sqlite3
    from contextlib import closing

    from fastapi.testclient import TestClient

    from copilot import insights, loader
    from copilot.server import app

    today = dt.date(2024, 2, 29)
    monkeypatch.setattr(T, "TODAY", today)
    monkeypatch.setattr(insights, "TODAY", today)
    monkeypatch.setattr(insights, "_cache", {"key": None, "val": None})
    with closing(sqlite3.connect(":memory:", check_same_thread=False)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(loader.RAW_SCHEMA + loader.MEM_SCHEMA)
        db.execute("INSERT INTO wells(asset_id,well_type,recorded_status) VALUES ('WELL-0001','T200','inactive')")
        db.executemany(
            "INSERT INTO inspections(inspection_id,asset_id,date,ambient_temp_c,wellhead_temp_c,spill_detected)"
            " VALUES (?, 'WELL-0001', ?, 10, 11, 0)",
            [(f"INS-0001-{i:04d}", date) for i, date in enumerate(
                ["2023-02-27", "2023-02-28", "2023-03-07", "2023-03-14"], 1
            )],
        )
        monkeypatch.setattr(T, "db", lambda: db)
        response = TestClient(app, raise_server_exceptions=False).get("/api/briefing")
    assert response.status_code == 200
    payload = response.json()
    assert payload["as_of"] == "2024-02-29"
    card = next(card for card in payload["cards"] if card["id"] == "down")
    assert card["count"] == 1
    assert card["items"] == [
        {"text": "WELL-0001 · 21 days since 28 Feb 2023", "cite": ["INS-0001-0004"]}
    ]
