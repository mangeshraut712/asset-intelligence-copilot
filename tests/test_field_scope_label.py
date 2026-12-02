"""A question with no area is about the field, not an area named None."""
from copilot import agent
from copilot import tools as T


def test_unresolved_area_is_named_the_field():
    c = T.db()
    assert T.area_name(c, None) == "the field"
    assert T.area_name(c, "NE-07") == "Northeast Block 7"
    assert T.reportable_spills(None)["area"] == "the field"
    assert T.containment_breaches(None)["area"] == "the field"


def test_field_wide_reportable_answer_does_not_say_none(fresh):
    r = agent.Copilot().ask("Which spills needed a report to the regulator?", "U-1", "field")
    assert " in None " not in r["text"]
    assert "the field" in r["text"]
