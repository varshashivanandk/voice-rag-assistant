import os
import sys
import tempfile

os.environ.setdefault("RAG_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import security
from agents import memory_agent
from app import app


@pytest.fixture
def client():
    memory_agent._sessions.clear()
    security.reset_rate_limits()
    yield app.test_client()
    memory_agent._sessions.clear()


TURN = {"query": "How many days of sick leave do I get?", "resolved_query": "How many days of sick leave do I get?",
        "answer": "Employees get 10 days of sick leave [1].", "status": "answered", "query_type": "factual",
        "documents": ["leave_policy.docx"], "domain": "hr_policy", "topics": ["Sick Leave"]}


def test_restore_rebuilds_an_empty_session(client):
    reply = client.post("/api/session/s1/restore", json={"turns": [TURN]}).get_json()
    assert reply == {"restored": 1}
    history = memory_agent.get_history("s1")
    assert history[0]["domain"] == "hr_policy" and history[0]["topics"] == ["Sick Leave"]
    assert memory_agent.is_follow_up("what about casual leave?", history)


def test_restore_never_overwrites_a_live_session(client):
    memory_agent.save_turn("s2", "q", "q", "a", "answered", "factual")
    assert client.post("/api/session/s2/restore", json={"turns": [TURN]}).get_json() == {"restored": 0}
    assert len(memory_agent.get_history("s2")) == 1


def test_restore_limits_and_cleans_input(client):
    many = [{**TURN, "query": f"question {i}", "answer": "x" * 5000} for i in range(30)]
    many += [{"query": "   "}, "junk", None]
    assert client.post("/api/session/s3/restore", json={"turns": many}).get_json()["restored"] == memory_agent.MAX_TURNS
    assert all(len(t["answer"]) <= 1500 for t in memory_agent.get_history("s3"))
    assert client.post("/api/session/s4/restore", json={"turns": "bad"}).get_json() == {"restored": 0}
    assert client.post("/api/session/s5/restore", data="not json").get_json() == {"restored": 0}
