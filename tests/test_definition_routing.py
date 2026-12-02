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
