"""A dated spill dispute must use that date.

"Was the 20 Aug spill" names no year, so any year's 20 Aug still matches (the
worked example). "Was the 20 Aug 2024 spill" must not be answered with the
20 Aug 2026 spill, and a date with no spill must not fall back to a different one.
"""
from copilot import agent
from copilot import tools as T


def _spill(c, iid, day, bbl):
    c.execute(
        "INSERT INTO inspections VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (iid, "WELL-0001", f"{day}T12:00:00Z", day, "U-1", "drone", 10.0, 20.0, 1, 2.0, bbl, "", "[]"),
    )


def test_spill_dispute_keeps_the_year_and_does_not_substitute(fresh):
    c = T.db()
    _spill(c, "INS-SPILL-2026", "2026-08-20", 1.0)
    _spill(c, "INS-SPILL-2024", "2024-02-22", 0.7)
    c.commit()
    try:
        cp = agent.Copilot()
        for index, phrase in enumerate(["20 Aug 2024", "20 Aug, 2024", "20 Aug. 2024", "Aug 20th, 2024"]):
            wrong_year = cp.ask(f"Was the {phrase} spill at WELL-0001 real oil?", "U-1", f"y-{index}")
            assert "INS-SPILL-2026" not in wrong_year["text"]
            assert "20 Aug 2024" in wrong_year["text"]
            assert "no spill" in wrong_year["text"].lower()

        yearless = cp.ask("Was the 20 Aug spill at WELL-0001 real oil?", "U-1", "d")
        assert "INS-SPILL-2026" in yearless["text"] and "1.0" in yearless["text"]

        exact = cp.ask("Was the 22 Feb 2024 spill at WELL-0001 real oil?", "U-1", "e")
        assert "INS-SPILL-2024" in exact["text"] and "0.7" in exact["text"]
        assert "INS-SPILL-2026" not in exact["text"]

        missing = cp.ask("Was the 1 Jan 2020 spill at WELL-0001 real oil?", "U-1", "m")
        assert "INS-SPILL-2026" not in missing["text"]
        assert "INS-SPILL-2024" not in missing["text"]
        assert "no spill" in missing["text"].lower()
    finally:
        c.execute("DELETE FROM inspections WHERE inspection_id IN ('INS-SPILL-2026','INS-SPILL-2024')")
        c.commit()
