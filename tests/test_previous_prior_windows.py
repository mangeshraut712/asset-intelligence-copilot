"""previous/prior should mean the same as last for month, week, quarter and year."""
import datetime as dt
from copilot import query as Q

YESTERDAY = dt.date(2026, 10, 16)
LAST_MONTH = (dt.date(2026, 9, 16), YESTERDAY)
LAST_WEEK = (dt.date(2026, 10, 10), YESTERDAY)
LAST_YEAR = (dt.date(2025, 1, 1), dt.date(2025, 12, 31))


def test_previous_and_prior_month_match_last_month():
    expected = Q.parse_window("downtime last month")[:2]
    assert expected == LAST_MONTH
    assert Q.parse_window("downtime previous month")[:2] == expected
    assert Q.parse_window("downtime prior month")[:2] == expected
    assert Q.parse_window("downtime past month")[:2] == expected


def test_prior_week_matches_last_and_previous_week():
    expected = Q.parse_window("downtime last week")[:2]
    assert expected == LAST_WEEK
    assert Q.parse_window("downtime previous week")[:2] == expected
    assert Q.parse_window("downtime prior week")[:2] == expected


def test_previous_and_prior_year_are_the_last_calendar_year():
    assert Q.parse_window("downtime last year")[:2] == LAST_YEAR
    assert Q.parse_window("downtime previous year")[:2] == LAST_YEAR
    assert Q.parse_window("downtime prior year")[:2] == LAST_YEAR


def test_prior_quarter_matches_last_quarter():
    expected = Q.parse_window("downtime last quarter")[:2]
    assert Q.parse_window("downtime previous quarter")[:2] == expected
    assert Q.parse_window("downtime prior quarter")[:2] == expected


def test_prior_counted_windows_use_the_same_dates_as_last():
    for period in ("14 days", "two weeks", "3 months", "two quarters", "2 years"):
        assert Q.parse_window(f"downtime prior {period}") == Q.parse_window(f"downtime last {period}")


def test_eleven_weeks_matches_numeric_count():
    assert Q.parse_window("downtime previous eleven weeks")[:2] == (
        dt.date(2026, 8, 1), YESTERDAY
    )


def test_counted_windows_ignore_partial_words_and_invalid_counts():
    for period in ("last 3 weekdays", "last 0 days"):
        assert Q.parse_window(f"downtime {period}") is None


def test_zero_count_requests_clarification_before_default_aggregation(fresh):
    from copilot.agent import Copilot

    for question in ("downtime last 0 days", "spills prior 00 weeks", "repair cost past 0 months"):
        result = Copilot().ask(question)
        assert "positive" in result["text"]
        assert not result["citations"]
        assert not result["visual"]


def test_unsupported_workday_windows_do_not_fall_back_to_all_records(fresh):
    from copilot.agent import Copilot

    for question in ("How many spills in the last 3 weekdays?", "downtime prior two business days",
                     "repair cost past weekday", "spills previous 5 working days"):
        result = Copilot().ask(question)
        assert "calendar days" in result["text"], question
        assert not result["citations"]
        assert not result["visual"]
