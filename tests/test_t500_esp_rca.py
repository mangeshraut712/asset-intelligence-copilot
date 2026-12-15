"""T500 ESP root-cause threshold is two corrective repairs, not the rod-lift default of three.

The manual says "**Two or more** corrective maintenance events on the **ESP**"
and "for all other equipment, follow T200 (three events)". The parser only
recognised "N or more **corrective**", so T500.rca_repairs stayed at the
default 3 and an ESP with exactly two repairs was not flagged.
"""
import os

from copilot import loader
from copilot.agent import Copilot
from copilot import tools as T


def _fleet(root):
    wt = os.path.join(root, "fleet", "well-types")
    os.makedirs(wt)
    with open(os.path.join(wt, "T500.md"), "w", encoding="utf-8") as fh:
        fh.write(
            "A T500 well is considered **producing (active)** only when its wellhead "
            "temperature is at least **25 °C above ambient**.\n"
            "- **Two or more** corrective maintenance events on the **ESP** in the 12 months "
            "before the current date require a root-cause analysis.\n"
            "- For all other equipment, follow T200 section 10 (three events in 12 months).\n"
        )
    sops = os.path.join(root, "fleet", "sops")
    os.makedirs(sops)
    for name in ("spill-response-sop.md", "regulatory-compliance-sop.md"):
        with open(os.path.join(sops, name), "w", encoding="utf-8") as fh:
            fh.write("no thresholds here\n")
    return os.path.join(root, "fleet")


def _job(c, mid, kind, day):
    c.execute(
        "INSERT INTO maintenance VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (mid, "WELL-0501", f"{day}T08:00:00Z", f"{day}T18:00:00Z", "corrective", kind,
         "ESP motor burnout", "", "U-1", None, 1, 0, 0, 100, None, None, None, None),
    )


def test_two_esp_repairs_require_rca_and_two_other_repairs_do_not(tmp_path, fresh):
    rules = loader.parse_rules(_fleet(str(tmp_path)))
    parsed = {k: v for k, v, _ in rules}
    assert parsed.get("T500.rca_repairs") == 3
    assert parsed.get("T500.esp_rca_repairs") == 2

    c = T.db()
    c.execute(
        "INSERT INTO wells VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        ("WELL-0501", "WELL-0501", "T500", "NE-07", "TEAM-NE", "U-1", 0, 0, "2010-01-01", "active", None),
    )
    for k, v, src in rules:
        if k.startswith("T500."):
            c.execute("INSERT OR REPLACE INTO rules VALUES(?,?,?)", (k, v, src))
    _job(c, "M-ESP-1", "esp_pump", "2026-06-01")
    _job(c, "M-ESP-2", "esp_pump", "2026-07-01")
    _job(c, "M-FL-1", "flowline", "2026-06-01")
    _job(c, "M-FL-2", "flowline", "2026-07-01")
    c.commit()
    try:
        got = T.rca_check(asset_ids=["WELL-0501"])["wells"]
        esp = [w for w in got if w["equipment_kind"] == "esp_pump"]
        flow = [w for w in got if w["equipment_kind"] == "flowline"]
        assert len(esp) == 1 and esp[0]["repairs"] == 2 and esp[0]["threshold"] == 2
        assert flow == []
        agent = Copilot()
        try:
            answer = agent.rca("Which wells need RCA?", None, ["WELL-0501"])
            assert "≥2 corrective repairs" in answer["text"]
            assert "≥3 corrective repairs" not in answer["text"]
            assert esp[0]["rule_source"] in answer["citations"]
            assert "T500 manual" in answer["text"]
        finally:
            agent.c.close()
    finally:
        c.execute("DELETE FROM maintenance WHERE asset_id='WELL-0501'")
        c.execute("DELETE FROM wells WHERE asset_id='WELL-0501'")
        c.execute("DELETE FROM rules WHERE key LIKE 'T500.%'")
        c.commit()
        c.close()
