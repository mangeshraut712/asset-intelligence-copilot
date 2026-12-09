"""Keyword retrieval over documents: ranking, stop words, k limit, no-match."""
import sqlite3

import pytest

from copilot import tools


@pytest.fixture
def docs(monkeypatch):
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE documents (doc_id TEXT, text TEXT)")
    c.executemany("INSERT INTO documents VALUES (?,?)", [
        ("sop.md", "# Intro\nGeneral text.\n# Containment\nContainment within 4 hours. Containment crew."),
        ("manual.md", "# Heat\nThe wellhead must stay warm.\n# Containment\nOne containment note."),
    ])
    monkeypatch.setattr(tools, "db", lambda: c)
    return c


def test_hits_ranked_by_term_count(docs):
    out = tools.search_docs("containment")
    assert [h["doc"] for h in out["hits"]] == ["sop.md", "manual.md"]
    assert out["citations"] == ["sop.md", "manual.md"]


def test_k_limits_hits(docs):
    assert len(tools.search_docs("containment", k=1)["hits"]) == 1


def test_stop_words_and_no_match_return_nothing(docs):
    assert tools.search_docs("what is the")["hits"] == []
    assert tools.search_docs("zzzzz") == {"hits": [], "citations": []}
