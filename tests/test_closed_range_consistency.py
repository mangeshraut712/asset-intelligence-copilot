"""Both ends of a closed range are read the same way: one numeric order, and a
yearless end that wraps past December runs into the next year."""
import datetime as dt
from copilot import query as Q

NYE = (dt.date(2025, 12, 31), dt.date(2026, 1, 2))


def test_unambiguous_month_day_end_sets_the_order_for_the_other_end():
    assert Q.parse_window("downtime 12/31/2025 to 1/2/2026")[:2] == NYE
    assert Q.parse_window("downtime between 1/2/2026 and 12/31/2025")[:2] == NYE


def test_unambiguous_day_month_end_keeps_day_month():
    assert Q.parse_window("downtime 31/12/2025 to 2/1/2026")[:2] == NYE


def test_yearless_days_crossing_new_year_run_forward():
    expected = (dt.date(2026, 12, 30), dt.date(2027, 1, 2))
    assert Q.parse_window("downtime from Dec 30 to Jan 2")[:2] == expected
    assert Q.parse_window("downtime between 30 Dec and 2 Jan")[:2] == expected


def test_yearless_end_takes_its_year_from_the_other_end():
    assert Q.parse_window("downtime from 30 Dec 2025 to 2 Jan")[:2] == (dt.date(2025, 12, 30), dt.date(2026, 1, 2))
    assert Q.parse_window("downtime from Dec 30 to Jan 2 2027")[:2] == (dt.date(2026, 12, 30), dt.date(2027, 1, 2))


def test_reversed_days_in_one_month_are_still_swapped():
    assert Q.parse_window("downtime from 5 Oct to 1 Oct")[:2] == (dt.date(2026, 10, 1), dt.date(2026, 10, 5))


def test_yearless_numeric_end_takes_the_dated_year():
    assert Q.parse_window("downtime from 20/10/2025 to 25/10")[:2] == (dt.date(2025, 10, 20), dt.date(2025, 10, 25))


def test_mixed_year_same_month_does_not_roll_a_year():
    oct_1_5 = (dt.date(2026, 10, 1), dt.date(2026, 10, 5))
    assert Q.parse_window("downtime between 5 Oct and 1 Oct 2026")[:2] == oct_1_5
    assert Q.parse_window("downtime between 5 Oct 2026 and 1 Oct")[:2] == oct_1_5
    assert Q.parse_window("downtime between 15 Oct and October 2026")[:2] == (dt.date(2026, 10, 15), dt.date(2026, 10, 31))


def test_comma_year_stays_with_the_range_endpoint():
    for phrase in ("between Dec 31 and Jan. 2, 2026", "from Dec 31 through January 2nd, 2026.",
                   "between 31 Dec and 2 Jan, 2026, show spills", "between 31 Dec and 2 Jan., 2026"):
        assert Q.parse_window(phrase)[:2] == NYE
    assert Q.parse_window("spills since Sept. 18, 2025")[0] == dt.date(2025, 9, 18)
    assert Q.parse_window("from 1st October, 2025")[:2] == (dt.date(2025, 10, 1), dt.date(2026, 10, 16))
    assert Q.parse_window("between Feb 1 and Feb 29, 2025") is None


def test_dots_inside_dates_do_not_end_the_range():
    for phrase in ("between 31.12.2025 and 02.01.2026?", "from 2025.12.31 to 2026.01.02.",
                   "from 12.31.2025 through 1.2.2026, show repairs"):
        assert Q.parse_window(phrase)[:2] == NYE
    assert Q.parse_window("from 2025.12.31 to 2026.02.30") is None


def test_spill_totals_use_the_punctuated_range(fresh):
    from copilot.agent import Copilot

    for period, expected in (
        ("between Sep 30 and Oct 2, 2025", "30 Sep 2025 to 2 Oct 2025"),
        ("from 02.10.2026 to 05.10.2026", "2 Oct 2026 to 5 Oct 2026"),
    ):
        answer = Copilot().ask(f"How many spills {period}?")
        assert expected in answer["text"]


def test_range_inherits_the_year_before_validating_leap_day(monkeypatch):
    leap = dt.date(2024, 2, 29)
    for year in (2024, 2026):
        monkeypatch.setattr(Q, "TODAY", dt.date(year, 10, 17))
        assert Q.parse_window("between Feb 29 and Mar 1, 2024")[:2] == (leap, dt.date(2024, 3, 1))
        assert Q.parse_window("from Dec 31, 2023 to Feb 29")[:2] == (dt.date(2023, 12, 31), leap)
        assert Q.parse_window("between 29.02 and 01.03.2024")[:2] == (leap, dt.date(2024, 3, 1))
        assert Q.parse_window("from Feb 28, 2025 to Feb 29") is None
        assert Q.parse_window("between Feb 29 and Mar 1, 2025") is None


def test_dotted_date_range_keeps_a_trailing_well_scope(fresh):
    from copilot.agent import Copilot

    for period in ("from 02.10.2026 to 05.10.2026", "between 02.10.2026 and 05.10.2026"):
        before = Copilot().ask(f"How many spills for WELL-0001 {period}?")
        after = Copilot().ask(f"How many spills {period} for WELL-0001?")
        assert "2 Oct 2026 to 5 Oct 2026" in after["text"]
        assert "WELL-0001" in after["text"]
        assert after["text"] == before["text"]
        assert after["citations"] == before["citations"]


def test_trailing_well_number_does_not_supply_a_year():
    for preposition in ("for", "on", "at"):
        phrase = f"between Dec 30 and Jan 2 {preposition} WELL-0001"
        assert Q.parse_window(phrase)[:2] == (dt.date(2026, 12, 30), dt.date(2027, 1, 2))


def test_from_and_since_do_not_consume_non_month_ordinals():
    assert Q.parse_window("from 1st quarter 2026") == Q.parse_window("Q1 2026")
    assert Q.parse_window("since 2nd quarter of 2025") == Q.parse_window("Q2 2025")
    assert Q.parse_window("since 1st of October") == Q.parse_window("on October 1")
    assert Q.parse_window("from 1st Oct., 2025") == Q.parse_window("from 1 Oct 2025")


def test_trailing_year_qualifies_the_range_instead_of_ending_it():
    for phrase in ("from January through March for 2025", "between Jan and Mar for the year 2025",
                   "between January and March for 2025 for WELL-0001",
                   "from January through March for year 2025",
                   "between Jan and Mar for the year 2025 for WELL-0001"):
        assert Q.parse_window(phrase)[:2] == (dt.date(2025, 1, 1), dt.date(2025, 3, 31))
    assert Q.parse_window("between Dec 31 and Jan 2 for 2026")[:2] == NYE
    assert Q.parse_window("from 31.12 to 02.01 for 2026")[:2] == NYE
    assert Q.parse_window("from January through March for 0000") is None
    assert Q.parse_window("from Jan to March for 2025 for 2026") is None
    assert Q.parse_window("between December and March for 0001") is None
    assert Q.parse_window("between Jan 1 and Mar 1 for 2025 by area")[:2] == (
        dt.date(2025, 1, 1), dt.date(2025, 3, 1)
    )
    assert Q.parse_window("from January through March for T200") == Q.parse_window("from January through March")


def test_year_qualifier_and_well_scope_stay_distinct(fresh):
    from copilot.agent import Copilot

    answer = Copilot().ask("How many spills from September through October for 2025 for WELL-0001?")
    assert "1 Sep 2025 to 31 Oct 2025" in answer["text"]
    assert "WELL-0001" in answer["text"]
