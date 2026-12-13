import os
import sys
import tempfile

os.environ.setdefault("RAG_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from agents import memory_agent, query_understanding, response_agent
from agents.orchestrator import suggestions_for
from agents.retrieval_agent import rank_and_filter


def hit(chunk_id, score, text="generic text"):
    return {"chunk_id": chunk_id, "chunk_index": 0, "filename": "f.txt", "domain": "d", "page": None,
            "section": None, "score": score, "text": text}


def test_lexical_bonus_promotes_exact_terms():
    hits = [hit("a", 0.60, "general troubleshooting advice"), hit("b", 0.58, "Error E3 means authentication failed")]
    kept, _, top = rank_and_filter(hits, "what does error E3 mean", False, lexical_weight=0.1, relative_cutoff=0.3)
    assert [h["chunk_id"] for h in kept] == ["b", "a"] and top == 0.60
    kept, _, _ = rank_and_filter(hits, "what does error E3 mean", False, lexical_weight=0.0, relative_cutoff=0.3)
    assert kept[0]["chunk_id"] == "a"


def test_threshold_cutoff_and_dedup():
    hits = [hit("a", 0.80), hit("a", 0.70), hit("b", 0.60), hit("c", 0.40)]
    kept, rejected, _ = rank_and_filter(hits, "query", False, min_score=0.45, relative_cutoff=0.15)
    assert [h["chunk_id"] for h in kept] == ["a"]
    assert [h["chunk_id"] for h in rejected] == ["c"]
    kept, _, _ = rank_and_filter(hits, "query", False, min_score=0.45, relative_cutoff=0.3)
    assert [h["chunk_id"] for h in kept] == ["a", "b"] and kept[0]["score"] == 0.80


def test_comparative_search_skips_relative_cutoff():
    hits = [hit("a", 0.80), hit("b", 0.50)]
    kept, _, _ = rank_and_filter(hits, "A or B", True, min_score=0.45, relative_cutoff=0.1)
    assert len(kept) == 2


def test_confidence_levels_and_grounding():
    chunks = [{"score": 0.70}]
    assert response_agent.confidence_indicator(chunks, [1])["level"] == "High"
    assert response_agent.confidence_indicator([{"score": 0.60}], [1])["level"] == "Medium"
    assert response_agent.confidence_indicator([{"score": 0.50}], [1])["level"] == "Low"
    assert response_agent.confidence_indicator(chunks, [1], grounded=0.2)["level"] == "Medium"
    assert response_agent.confidence_indicator([], [])["level"] == "None"


def test_grounded_ratio():
    assert response_agent.grounded_ratio("Employees get ten days of sick leave each year [1].") == 1.0
    assert response_agent.grounded_ratio("Employees get ten days of sick leave each year.") == 0.0
    assert response_agent.grounded_ratio("Short.") == 1.0


@pytest.mark.parametrize("query, expected", [
    ("Walk me through opening a savings account", "procedural"),
    ("Troubleshoot error E3 on the thermostat", "procedural"),
    ("Pros and cons of a home loan versus a personal loan", "comparative"),
    ("How does foreclosure of a personal loan differ from a home loan?", "comparative"),
    ("fees", "ambiguous"),
])
def test_routing_rules(query, expected):
    assert query_understanding.understand(query)["query_type"] == expected


def test_sessions_expire_and_are_capped(monkeypatch):
    memory_agent._sessions.clear()
    monkeypatch.setattr(memory_agent, "MAX_SESSIONS", 3)
    for i in range(6):
        memory_agent.save_turn(f"s{i}", "q", "q", "a", "answered", "factual")
    assert len(memory_agent._sessions) <= 3 and "s5" in memory_agent._sessions
    monkeypatch.setattr(memory_agent, "SESSION_TTL_MINUTES", 0)
    memory_agent._session("fresh")
    assert "s5" not in memory_agent._sessions
    memory_agent._sessions.clear()


def test_suggestions_for_unanswered():
    rejected = [{"filename": "a.txt", "domain": "d", "section": "Returns", "score": 0.4},
                {"filename": "b.txt", "domain": "d", "section": None, "score": 0.1}]
    final = {"status": "not_found", "parts": [], "retrieval": {"rejected": rejected}}
    result = suggestions_for(final)
    assert [s["label"] for s in result] == ["Returns"]
    assert suggestions_for({"status": "answered", "parts": [], "retrieval": {"rejected": rejected}}) == []
