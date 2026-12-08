"""Asking what "reportable" means is a manual lookup, not a list of spills.

The docs handler is skipped whenever the question says "show", and the next
rule sends any question containing "reportable" to the spill list.
"""
from copilot import agent


def test_show_definition_answers_from_the_sop(fresh):
    r = agent.Copilot().ask("Show me the definition of a reportable spill", "U-1", "def")
    assert "spill.reportable_bbl = 5" in r["text"]
    assert "reached" not in r["text"].lower()


def test_which_reportable_spills_stays_a_data_question(fresh):
    r = agent.Copilot().ask("Which spills needed a report to the regulator?", "U-1", "data")
    assert "spill.reportable_bbl = 5" not in r["text"]
    assert "bbl" in r["text"].lower()


def test_show_with_definitely_stays_a_record_question(fresh):
    """'definitely' matched defin\\w* and sent a record question to the SOP."""
    r = agent.Copilot().ask("Show spills that definitely exceeded the threshold", "U-1", "definitely")
    assert "From the manuals and SOPs" not in r["text"]


def test_definition_word_forms_still_route_to_the_sop(fresh):
    for q in (
        "Show me the definition of a reportable spill",
        "Define a reportable spill",
        "How is a reportable spill defined?",
    ):
        r = agent.Copilot().ask(q, "U-1", "forms")
        assert "spill.reportable_bbl = 5" in r["text"], q
