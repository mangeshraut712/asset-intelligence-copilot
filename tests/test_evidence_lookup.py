"""Evidence references retain their identity even when a record is missing."""

from copilot.insights import evidence


def test_unknown_record_id_reports_not_found():
    out = evidence("  INS-9999-9999  ")
    assert out == {"ref": "INS-9999-9999", "error": "not found"}


def test_missing_memory_record_returns_none_record():
    out = evidence("memory_corrections#987654")
    assert out == {"ref": "memory_corrections#987654", "kind": "runtime memory", "record": None}


def test_unrecognised_reference_falls_back_to_note():
    out = evidence("operator hunch about pad 7")
    assert out == {"ref": "operator hunch about pad 7", "kind": "note", "text": "operator hunch about pad 7"}
