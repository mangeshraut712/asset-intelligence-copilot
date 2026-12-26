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


def test_workday_variants_do_not_select_calendar_periods(fresh):
    from copilot.agent import Copilot

    for period in ("last 3 week days", "past two week-days", "previous month's weekdays",
                   "last week’s business days", "prior 3 full working-days", "last couple of work days",
                   "previous 2 work-days", "past 3 business‑days"):
        question = f"How many spills in the {period}?"
        assert Q.parse_window(question) is None, period
        result = Copilot().ask(question)
        assert "calendar days" in result["text"], period
        assert not result["citations"] and not result["visual"]


def test_workday_mentions_do_not_block_well_updates_or_current_status(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    note = agent.ask("WELL-0001 was offline for the last 3 weekdays.")
    assert "Noted for everyone" in note["text"]
    status = agent.ask("What is the current status of WELL-0001 after the last 3 weekdays?")
    assert "WELL-0001" in status["text"] and status["citations"]
    current = agent.ask("Is WELL-0001 producing right now after the last 3 weekdays?")
    assert "WELL-0001" in current["text"] and current["citations"]
    correction = agent.ask("WELL-0001 reading on 1 October 2026 was wrong, remeasured 32 °C last business day.")
    assert "32" in correction["text"] and correction["citations"]


def test_workday_requests_never_become_shared_facts(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for question in (
        "Please show spills at WELL-0001 for the last 3 weekdays",
        "WELL-0001 total downtime over the last couple of full business days",
        "Give me the temperature trend for WELL-0001 over the last two weekdays right now",
        "What was WELL-0001 status over the last 3 business days?",
        "Was WELL-0001 producing during the last two weekdays according to the latest inspection?",
    ):
        result = agent.ask(question)
        assert "calendar days" in result["text"], question
        assert not result["citations"] and not result["visual"]
    assert agent.c.execute("SELECT count(*) FROM memory_well_facts").fetchone()[0] == 0


def test_current_negative_status_after_workdays_is_a_lookup(fresh):
    from copilot.agent import Copilot

    for separator in (" after ", "  FOLLOWING\t", "\nafter   "):
        result = Copilot().ask(f"Is WELL-0001 not producing right now{separator}the last 3 business days?")
        assert "Latest inspection" in result["text"] and result["citations"]


def test_future_workday_updates_are_stored_but_questions_are_not(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    update = "WELL-0001 will be shut in after the last business day of October."
    result = agent.ask(update)
    assert "Noted for everyone" in result["text"]
    for question in (
        "WELL-0001 will you show spills for the last 3 weekdays",
        "WELL-0001 and WELL-0007 will you list repairs for the last two workdays",
        "Will WELL-0001 be shut in after the last business day of October?",
        "WELL-0001 will be shut in after the last business day of October?",
        "How many spills at WELL-0001 in the last 3 weekdays?",
    ):
        assert "calendar days" in agent.ask(question)["text"]
    facts = agent.c.execute("SELECT asset_id, text FROM memory_well_facts").fetchall()
    assert [tuple(row) for row in facts] == [("WELL-0001", update)]


def test_workday_context_preserves_current_status_lookups(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for lookup in (
        "Is WELL-0001 producing oil right now",
        "Is WELL-0001 producing oil, right now",
        "Is WELL-0001 currently running,",
        "What is the status of WELL-0001 right now",
        "What's the current status of WELL-0001",
        "What is WELL-0001’s current status",
        "What’s WELL-0001's status now,",
    ):
        result = agent.ask(f"{lookup} after the last two business days?")
        assert "Latest inspection" in result["text"] and result["citations"], lookup
    for lookup in ("What was WELL-0001's status", "How many spills at WELL-0001",
                   "What is WELL-0001's average temperature right now"):
        assert "calendar days" in agent.ask(f"{lookup} after the last two business days?")["text"]


def test_reportable_spills_use_the_requested_period_instead_of_ninety_days(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    default = agent.ask("Which spills needed a report to the regulator?")
    assert default["visual"]["rows"]
    for period, days in (("prior 3 days", 3), ("previous two weeks", 14), ("past eleven days", 11)):
        actual = agent.ask(f"Which spills in the {period} needed a report to the regulator?")
        reference = agent.ask(f"Which spills in the last {days} days needed a report to the regulator?")
        assert actual["visual"]["rows"] == reference["visual"]["rows"], period
        assert actual["citations"] == reference["citations"]
        assert "last 90 days" not in actual["text"]
        assert actual["visual"]["rows"] != default["visual"]["rows"]


def test_workday_context_does_not_discard_a_team_rule(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    rule = "Note for all T200 wells: RCA after 2 repairs starting last business day."
    assert "Recorded a team rule" in agent.ask(rule)["text"]
    query = agent.ask("How many repairs for all T200 wells in the last business day?")
    assert "calendar days" in query["text"]
    rules = agent.c.execute("SELECT well_type, value FROM memory_type_rules").fetchall()
    assert [(row[0], int(row[1])) for row in rules] == [("T200", 2)]


def test_spill_lists_keep_the_default_unless_a_period_is_explicit(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for topic, plural in (("reportable spill", "reportable spills"),
                          ("spill not contained in time", "spills not contained in time")):
        default = agent.ask(f"Show {plural}")
        for wording in (f"List every {topic}", f"Show {plural} in total", f"Show {plural} overall"):
            result = agent.ask(wording)
            assert "last 90 days" in result["text"], wording
            assert result["citations"] == default["citations"]
        assert "all records" in agent.ask(f"List every {topic} of all time")["text"]


def test_spill_lists_keep_explicit_periods_with_status_words(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for prefix in ("Show reportable spills", "Show spills not contained within the limit"):
        reference = agent.ask(f"{prefix} in the last 3 days")
        for qualifier in ("right now", "currently", "at the moment", "according to the latest inspection"):
            result = agent.ask(f"{prefix} in the last 3 days {qualifier}")
            assert "last 3 days" in result["text"], qualifier
            assert result["citations"] == reference["citations"]


def test_future_maintenance_plans_are_preserved(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for verb in ("have", "require"):
        note = f"WELL-0001 will {verb} maintenance after the last business day."
        assert "Noted for everyone" in agent.ask(note)["text"]


def test_type_rule_updates_do_not_depend_on_a_note_prefix(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for prefix, count in (("Please note for all", 2), ("All", 3)):
        note = f"{prefix} T200 wells: RCA after {count} repairs starting last business day."
        assert "Recorded a team rule" in agent.ask(note)["text"]


def test_workday_repair_lookups_cannot_replace_a_team_threshold(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    agent.ask("Note for all T200 wells: RCA after 2 repairs.")
    for request in (
        "Please show all T200 wells after 3 repairs during the last business day",
        "Repairs for all T200 wells after 3 repairs last workday",
        "All T200 wells after 3 repairs in the previous two weekdays",
        "All T200 wells: list RCA after 3 repairs last business day",
    ):
        result = agent.ask(request)
        assert "calendar days" in result["text"], request
    rules = agent.c.execute("SELECT value FROM memory_type_rules").fetchall()
    assert [int(row[0]) for row in rules] == [2]


def test_workday_effective_date_can_precede_a_team_rule(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    notes = (
        "Effective last business day, all T200 wells require RCA after 2 repairs.",
        "Note for all T200 wells: starting the previous workday, RCA after three repairs.",
        "As of the last weekday, set the RCA threshold for all T200 wells after 4 repairs.",
    )
    for note in notes:
        assert "Recorded a team rule" in agent.ask(note)["text"], note
    for query in (
        "Starting last business day, please show all T200 wells requiring RCA after 2 repairs",
        "All T200 wells: RCA after 3 repairs during the previous two weekdays",
        "All T200 wells: RCA after 3 repairs since the last workday",
        "Effective last business day, all T200 wells require RCA after 2 repairs?",
    ):
        assert "calendar days" in agent.ask(query)["text"], query
    rows = agent.c.execute("SELECT value, text FROM memory_type_rules ORDER BY id").fetchall()
    assert [(int(value), text) for value, text in rows] == list(zip((2, 3, 4), notes))


def test_effective_date_connectors_keep_the_original_rule_note(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    notes = (
        "Starting on the last business day, all T200 wells require RCA after 2 repairs.",
        "Starting from the previous workday, all T200 wells require RCA after 3 repairs.",
        "Effective on the last weekday, all T200 wells require RCA after 4 repairs.",
    )
    for note in notes:
        assert "Recorded a team rule" in agent.ask(note)["text"], note
    rows = agent.c.execute("SELECT text FROM memory_type_rules ORDER BY id").fetchall()
    assert [row[0] for row in rows] == list(notes)


def test_effective_date_separators_do_not_turn_lookups_into_rules(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    for count, separator in enumerate((":", ";", " -", " –", " —"), start=2):
        date = f"Effective last business day{separator}"
        note = f"{date} all T200 wells require RCA after {count} repairs."
        assert "Recorded a team rule" in agent.ask(note)["text"], note
        query = f"{date} show all T200 wells requiring RCA after 9 repairs"
        assert "calendar days" in agent.ask(query)["text"], query
    rows = agent.c.execute("SELECT value FROM memory_type_rules ORDER BY id").fetchall()
    assert [int(row[0]) for row in rows] == [2, 3, 4, 5, 6]


def test_suggested_calendar_days_restrict_the_retry_to_the_requested_dates(fresh):
    from copilot.agent import Copilot

    agent = Copilot()
    prompt = agent.ask("How many spills in the last 3 weekdays?")
    assert "calendar days" in prompt["text"]
    for period in ("last 3", "prior three", "previous 3", "past three"):
        query = f"How many spills in the {period} calendar days?"
        retry = agent.ask(query)
        expected = agent.ask("How many spills in the last 3 days?")
        assert retry["text"] == expected["text"], query
        assert retry["citations"] == expected["citations"]
        assert Q.parse_window(query) == Q.parse_window("last 3 days")
    assert Q.parse_window("prior one calendar day") == Q.parse_window("last 1 day")


def test_zero_calendar_days_cannot_fall_back_to_all_records(fresh):
    from copilot.agent import Copilot

    result = Copilot().ask("How many spills in the previous 0 calendar days?")
    assert "positive" in result["text"]
    assert not result["citations"] and not result["visual"]
