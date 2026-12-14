import pytest

from copilot import agent, tools as T

def ask(cp, q, u, chat, day=0):
    agent.SIM_DAY = day; return cp.ask(q, u, chat)

def test_private_memory_isolated(fresh):
    cp = agent.Copilot()
    ask(cp, "Which 3 wells in Northeast Block 7 had the most downtime in the last 4 months? Show a bar chart.", "Michael Turner", "a", 1)
    r = ask(cp, "For the three wells we discussed yesterday, what have repairs cost this year?", "Michael Turner", "b", 2)
    assert "WELL-0121: USD 25,794" in r["text"]
    r = ask(cp, "For the three wells we discussed yesterday, what have repairs cost this year?", "Jessica Reed", "c", 2)
    assert "no earlier conversation with Jessica Reed" in r["text"] and "25,794" not in r["text"]
    r = ask(cp, "For the three wells we discussed earlier, what have repairs cost this year?", "Michael Turner", "d", 2)
    assert "WELL-0138" in r["text"]

def test_correction_provenance_and_scope(fresh):
    cp = agent.Copilot()
    r = ask(cp, "The 15 Oct reading for WELL-0164 is wrong. The handheld thermal gun used in that inspection was faulty; the field crew re-measured the wellhead at 41.0 °C.", "Michael Turner", "a")
    assert "INS-0164-0205" in r["text"] and "Pump jack not moving" in r["text"]
    s = T.well_status("WELL-0164"); assert s["producing"] and s["corrections"][0]["original"] == "24.0" and s["corrections"][0]["by"] == "Michael Turner"
    assert T.well_status("WELL-0170")["producing"] is False  # other wells untouched
    r = ask(cp, "Is WELL-0164 producing oil right now?", "Jessica Reed", "j")
    assert "corrected by Michael Turner" in r["text"]

def test_type_rule_scope(fresh):
    cp = agent.Copilot()
    ask(cp, "Note for all T350 wells: our team now wants a pump jack root-cause analysis after 2 repairs, not 3.", "Michael Turner", "a")
    ids = [w["asset_id"] for w in T.rca_check("Northeast Block 7", "pump_jack")["wells"]]
    assert ids == ["WELL-0108", "WELL-0120", "WELL-0121", "WELL-0138"] and "WELL-0102" not in ids

def test_conflict_marked_unconfirmed(fresh):
    cp = agent.Copilot()
    ask(cp, "WELL-0175 has been shut in for planned work since 14 Oct.", "Michael Turner", "a")
    r = ask(cp, "WELL-0175 is running fine.", "Tyler Hughes", "t")
    assert "unconfirmed" in r["text"] and "Michael Turner" in r["text"]
    facts = T.shared_facts(T.db(), "WELL-0175"); assert [f["status"].split()[0] for f in facts] == ["confirmed", "unconfirmed"]

def test_user_requested_visual(fresh):
    cp = agent.Copilot()
    assert ask(cp, "Show WELL-0001 temperature for the last 13 weeks as a table", "U-201", "x")["visual"]["type"] == "table"
    assert ask(cp, "Which 3 wells in Northeast Block 7 had the most downtime in the last 4 months? Show it as a table", "U-201", "x")["visual"]["type"] == "table"


@pytest.mark.parametrize("written, expected", [
    ("-5.5 °C", -5.5), ("−3.25 C", -3.25), ("-.5 °C", -0.5), ("+.5 C", 0.5),
])
def test_signed_temperature_correction_keeps_value_and_provenance(fresh, written, expected):
    cp = agent.Copilot()
    result = cp.ask(
        f"The 15 Oct reading for WELL-0164 is wrong; the wellhead was re-measured at {written}.",
        "Michael Turner", "signed",
    )
    row = cp.c.execute("SELECT * FROM memory_corrections").fetchone()
    assert row["inspection_id"] == "INS-0164-0205"
    assert row["field"] == "wellhead_temp_c"
    assert float(row["corrected_value"]) == expected
    assert row["original_value"] == "24.0"
    assert "INS-0164-0205" in result["citations"]
    assert T.well_status("WELL-0164")["wellhead_c"] == expected


def test_missing_explicit_correction_date_does_not_change_the_latest_inspection(fresh):
    cp = agent.Copilot()
    before = T.effective_inspections(cp.c, ["WELL-0164"])
    result = cp.ask(
        "The 1 Jan 2020 reading for WELL-0164 is wrong; the wellhead was re-measured at 41 C.",
        "Michael Turner", "missing-date",
    )
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert T.effective_inspections(cp.c, ["WELL-0164"]) == before
    assert "no inspection" in result["text"].lower()
    assert result["citations"]
    assert set(result["citations"]).issubset({row["inspection_id"] for row in before})


def test_fahrenheit_correction_does_not_reuse_an_earlier_celsius_reading(fresh):
    cp = agent.Copilot()
    result = cp.ask(
        "The 15 Oct wellhead reading of 24 C for WELL-0164 is wrong; re-measured at 35 °F.",
        "Michael Turner", "fahrenheit",
    )
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "°C" in result["text"] and "°F" in result["text"]


def test_overflowing_temperature_correction_is_not_persisted(fresh):
    cp = agent.Copilot()
    cp.ask(
        f"The 15 Oct reading for WELL-0164 is wrong; the wellhead was re-measured at {'9' * 400} C.",
        "Michael Turner", "nonfinite",
    )
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0


@pytest.mark.parametrize("written", ["-2 bbl", "−.5 barrels"])
def test_negative_spill_volume_is_not_silently_made_positive(fresh, written):
    cp = agent.Copilot()
    result = cp.ask(
        f"The estimated spill volume for WELL-0101 is wrong; corrected to {written}.",
        "Michael Turner", "negative-volume",
    )
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "negative" in result["text"].lower()


def test_spill_correction_selects_the_volume_unit_instead_of_a_later_temperature(fresh):
    cp = agent.Copilot()
    result = cp.ask(
        "The estimated spill volume for WELL-0101 is wrong; corrected to 4 bbl; ambient 10 C.",
        "Michael Turner", "mixed-units",
    )
    row = cp.c.execute("SELECT * FROM memory_corrections").fetchone()
    assert row["field"] == "spill_est_volume_bbl"
    assert float(row["corrected_value"]) == 4
    assert row["inspection_id"] in result["citations"]


def test_plural_bbls_is_a_volume_unit(fresh):
    cp = agent.Copilot()
    cp.ask("The estimated spill for WELL-0101 is wrong; corrected to 6 bbls.", "Michael Turner", "plural")
    row = cp.c.execute("SELECT * FROM memory_corrections").fetchone()
    assert float(row["corrected_value"]) == 6


@pytest.mark.parametrize("written, expected", [("41°Celsius", 41), ("–5 °C", -5)])
def test_temperature_aliases_do_not_reuse_or_invert_a_reading(fresh, written, expected):
    cp = agent.Copilot()
    cp.ask(f"The 15 Oct reading for WELL-0164 is wrong; re-measured at {written}.", "Michael Turner", "aliases")
    row = cp.c.execute("SELECT * FROM memory_corrections").fetchone()
    assert float(row["corrected_value"]) == expected


@pytest.mark.parametrize("written", ["- 2 bbl", "minus 2 bbl", "1/2 bbl", "1,200 bbl", "at-5 C"])
def test_ambiguous_measurement_does_not_fall_back_to_an_earlier_value(fresh, written):
    cp = agent.Copilot()
    result = cp.ask(f"The WELL-0101 spill logged as 3 bbl is wrong; corrected to {written}.", "Michael Turner", "ambiguous")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "unambiguously" in result["text"]


@pytest.mark.parametrize("written", ["106 °F; the logged 24 C was wrong", "95 Fahrenheit; the logged 24 C was wrong", "106 ℉; the logged 24 C was wrong"])
def test_any_fahrenheit_reading_requires_explicit_celsius_confirmation(fresh, written):
    cp = agent.Copilot()
    result = cp.ask(f"The 15 Oct WELL-0164 wellhead was re-measured at {written}.", "Michael Turner", "f-alias")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "°F" in result["text"]


@pytest.mark.parametrize("text", [
    "The 15 Oct WELL-0164 reading is wrong: 41 C, not the 24 degrees C on file.",
    "The 15 Oct WELL-0164 reading is wrong: measured at 41 C; corrected to 30 degrees C.",
    "The WELL-0101 spill was logged as 2 bbl but is wrong; now 6 bbls.",
])
def test_multiple_distinct_readings_require_a_single_corrected_value(fresh, text):
    cp = agent.Copilot()
    result = cp.ask(text, "Michael Turner", "multiple")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "unambiguously" in result["text"]


@pytest.mark.parametrize("text, field, expected", [
    ("The 15 Oct WELL-0164 reading is wrong: re-measured at 41 C, not the 24 degrees C on file.", "wellhead_temp_c", 41),
    ("The WELL-0101 spill was logged as 2 bbl but is wrong; corrected to 6 bbls.", "spill_est_volume_bbl", 6),
])
def test_one_explicit_corrected_reading_is_selected_over_an_old_value(fresh, text, field, expected):
    cp = agent.Copilot()
    cp.ask(text, "Michael Turner", "explicit-value")
    rows = cp.c.execute("SELECT * FROM memory_corrections").fetchall()
    assert len(rows) == 1
    assert rows[0]["field"] == field and float(rows[0]["corrected_value"]) == expected


def test_denied_measurement_cue_does_not_record_a_value(fresh):
    cp = agent.Copilot()
    result = cp.ask("The 15 Oct WELL-0164 reading is wrong; not re-measured at 41 C.", "Michael Turner", "negated-cue")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "unambiguously" in result["text"]


def test_unchanged_raw_reading_does_not_create_a_correction(fresh):
    cp = agent.Copilot()
    result = cp.ask("The 15 Oct WELL-0164 reading is wrong; re-measured at 24 C.", "Michael Turner", "no-op")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "already shows" in result["text"]


def test_distinct_decimal_candidates_do_not_collapse_to_one_float(fresh):
    cp = agent.Copilot()
    result = cp.ask(
        "The 15 Oct WELL-0164 reading is wrong; measured 41.0000000000000001 C; corrected to 41.0000000000000002 C.",
        "Michael Turner", "decimal-collision",
    )
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "unambiguously" in result["text"]


@pytest.mark.parametrize("negative, unit", [(True, "bbl"), (False, "C")])
def test_nonzero_underflow_is_not_persisted_as_zero(fresh, negative, unit):
    cp = agent.Copilot()
    tiny = ("-" if negative else "") + "0." + "0" * 400 + "1"
    cp.ask(f"The 15 Oct WELL-0164 reading is wrong; corrected to {tiny} {unit}.", "Michael Turner", "underflow")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0


@pytest.mark.parametrize("negation", ["wasn't", "wasn’t", "isn't", "isn’t"])
def test_contracted_denial_does_not_record_a_correction(fresh, negation):
    cp = agent.Copilot()
    result = cp.ask(f"The 15 Oct WELL-0164 reading is wrong; the wellhead {negation} re-measured at 41 C.", "Michael Turner", "contraction")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "unambiguously" in result["text"]


@pytest.mark.parametrize("literal", ["1 / 2", "1 , 200", "NaN", "Inf", "Infinity", "-Infinity"])
def test_invalid_corrected_literal_cannot_select_an_old_number(fresh, literal):
    cp = agent.Copilot()
    result = cp.ask(f"The 15 Oct WELL-0164 reading was logged as 23 C but is wrong; corrected to {literal} C.", "Michael Turner", "invalid-literal")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "didn't record" in result["text"] or "couldn't tell" in result["text"]



def test_fahrenheit_context_requires_a_separate_celsius_only_correction(fresh):
    cp = agent.Copilot()
    refused = cp.ask("The 15 Oct WELL-0164 reading was logged as 95 F but is wrong; re-measured at 41 C.", "Michael Turner", "c-only")
    assert cp.c.execute("SELECT count(*) FROM memory_corrections").fetchone()[0] == 0
    assert "separate correction" in refused["text"]
    accepted = cp.ask("The 15 Oct WELL-0164 reading is wrong; re-measured at 41 C.", "Michael Turner", "c-only")
    row = cp.c.execute("SELECT * FROM memory_corrections").fetchone()
    assert row["inspection_id"] == "INS-0164-0205" and float(row["corrected_value"]) == 41
    assert row["inspection_id"] in accepted["citations"]
