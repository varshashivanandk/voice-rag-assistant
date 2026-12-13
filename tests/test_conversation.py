import os
import sys
import tempfile

os.environ.setdefault("RAG_DATA_DIR", tempfile.mkdtemp())
CORE_DOMAINS = ("hr_policy", "smart_home_support")   # Milestones 1-3 evaluate these two domains

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)
os.chdir(PROJECT_DIR)

import pytest

import vector_store
from agents import clarification_agent, llm, memory_agent
from agents.orchestrator import handle_query
from agents.query_understanding import understand
from app import app, ingest_file

MULTI_SAME_DOC = "How many days of sick leave do I get and how do I apply for leave?"
MULTI_DIFFERENT_DOCS = "What is the price of the AirPure P5 and how many days of casual leave do I get?"


@pytest.fixture(scope="module", autouse=True)
def knowledge_base():
    if vector_store.count() == 0:
        for domain in CORE_DOMAINS:
            for name in sorted(os.listdir(os.path.join("sample_docs", domain))):
                with open(os.path.join("sample_docs", domain, name), "rb") as f:
                    ingest_file(name, f.read(), domain)


@pytest.fixture
def fake_llm(monkeypatch):
    sent = []

    def chat(system, user, max_tokens=600):
        sent.append(user)
        if "rewrite follow-up" in system:
            return "How many days of casual leave do employees get?"
        if "JSON" in system:
            return '{"question": "Which leave do you mean?", "options": ["Sick leave", "Casual leave"]}'
        if "Combine a user" in system:
            return "How many days of sick leave do employees get?"
        return "Employees get 10 days of sick leave per year [1]."
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(llm, "chat", chat)
    return sent


@pytest.fixture
def no_llm(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


@pytest.mark.parametrize("query, kind", [
    ("leave", "ambiguous"),
    ("How do I apply?", "incomplete"),
    ("What is the price?", "incomplete"),
    (MULTI_SAME_DOC, "multi_part"),
    ("How many days of casual leave do I get?", None),
    ("How do I factory reset the thermostat?", None),
    ("What is the difference between casual leave and sick leave?", None),
])
def test_detection(query, kind):
    assert clarification_agent.detect(understand(query))[0] == kind


def test_missing_context_detected_in_new_conversation(no_llm):
    result = handle_query("How do I install it?", session_id="t-missing")
    assert result["status"] == "needs_clarification"
    assert result["clarification"]["kind"] == "missing_context"
    assert '"it"' in result["clarification"]["question"]


def test_multiple_interpretations_across_knowledge_bases(no_llm):
    result = handle_query("What is the helpdesk phone number?", session_id="t-multi-interp")
    clarification = result["clarification"]
    assert clarification["kind"] == "multiple_interpretations"
    assert set(clarification["option_domains"].values()) == {"hr_policy", "smart_home_support"}
    option = next(o for o, d in clarification["option_domains"].items() if d == "smart_home_support")
    second = handle_query(option, session_id="t-multi-interp", clarification_reply=True)
    assert all(c["domain"] == "smart_home_support" for c in second["retrieval"]["chunks"])


def test_targeted_question_uses_knowledge_base_topics(no_llm):
    result = clarification_agent.ask(understand("How do I apply?"), "incomplete", [])
    assert result["question"] and "How To Apply For Leave" in result["options"]


def test_ambiguous_flow_keeps_original_and_refines(fake_llm):
    first = handle_query("leave", session_id="t-amb")
    assert first["status"] == "needs_clarification"
    second = handle_query("Sick leave", session_id="t-amb", clarification_reply=True)
    assert second["status"] == "answered"
    assert second["clarification"]["original_query"] == "leave"
    assert second["clarification"]["refined_queries"] == ["How many days of sick leave do employees get?"]


def test_incomplete_flow_without_llm_combines_query_and_reply(no_llm):
    handle_query("How do I apply?", session_id="t-inc")
    result = handle_query("Earned leave", session_id="t-inc", clarification_reply=True)
    assert result["clarification"]["refined_queries"] == ["How do I apply - Earned leave?"]
    assert result["retrieval"]["chunks"][0]["filename"] == "leave_policy.docx"


def test_multi_part_same_document_answered_together(fake_llm):
    result = handle_query(MULTI_SAME_DOC, session_id="t-together")
    assert result["clarification"]["status"] == "resolved_together"
    assert result["query_type"] == "multi_part" and len(result["parts"]) == 2


def test_multi_part_different_documents_asks_then_answers_all(fake_llm):
    first = handle_query(MULTI_DIFFERENT_DOCS, session_id="t-ask")
    assert first["status"] == "needs_clarification" and first["clarification"]["kind"] == "multi_part"
    result = handle_query(clarification_agent.ALL_PARTS, session_id="t-ask", clarification_reply=True)
    assert len(result["parts"]) == 2 and all(p["status"] == "answered" for p in result["parts"])


def test_multi_part_pick_one(fake_llm):
    handle_query(MULTI_DIFFERENT_DOCS, session_id="t-one")
    result = handle_query("2", session_id="t-one", clarification_reply=True)
    assert result["clarification"]["refined_queries"] == ["How many days of casual leave do I get?"]


def test_follow_up_detection():
    history = [{"resolved_query": "How many days of sick leave do I get?", "answer": "10 days."}]
    assert memory_agent.is_follow_up("what about casual leave?", history)
    assert memory_agent.is_follow_up("How do I apply for it?", history)
    assert not memory_agent.is_follow_up("When is the Diwali holiday this year?", history)
    assert not memory_agent.is_follow_up("what about casual leave?", [])


def test_memory_stores_documents_topics_and_clarification_replies(fake_llm):
    handle_query("How many days of sick leave do I get?", session_id="t-store")
    turn = memory_agent.get_history("t-store")[-1]
    assert turn["documents"] == ["leave_policy.docx"] and turn["domain"] == "hr_policy"
    assert "Sick Leave" in turn["topics"]
    handle_query("leave", session_id="t-store")
    handle_query("Sick leave", session_id="t-store", clarification_reply=True)
    assert memory_agent.get_history("t-store")[-1]["clarification_reply"] == "Sick leave"


def test_only_relevant_history_is_selected():
    history = [
        {"resolved_query": "How many days of sick leave do I get?", "topics": ["Sick Leave"], "answer": ""},
        {"resolved_query": "What is the price of the AirPure P5?", "topics": ["AirPure P5"], "answer": ""},
        {"resolved_query": "How do I reset the thermostat?", "topics": ["Factory Reset"], "answer": ""},
        {"resolved_query": "When is the Diwali holiday?", "topics": [], "answer": ""},
    ]
    chosen = [t["resolved_query"] for t in memory_agent.select_relevant(history, "and is sick leave paid?")]
    assert chosen == ["How many days of sick leave do I get?", "When is the Diwali holiday?"]
    assert len(memory_agent.format_history(history * 5)) <= memory_agent.MAX_CONTEXT_CHARS


def test_follow_up_rewritten_and_context_passed_to_response(fake_llm):
    handle_query("How many days of sick leave do I get?", session_id="t-mem")
    result = handle_query("what about casual leave?", session_id="t-mem")
    assert result["memory"]["is_follow_up"] and result["memory"]["method"] == "llm"
    assert result["memory"]["resolved_query"] == "How many days of casual leave do employees get?"
    assert result["memory"]["domain_hint"] == "hr_policy"
    assert "Conversation so far" in fake_llm[-1]


def test_context_switch_to_other_domain(fake_llm, monkeypatch):
    handle_query("How many days of sick leave do I get?", session_id="t-switch")
    monkeypatch.setattr(llm, "chat", lambda s, u, max_tokens=600:
                        "How do I factory reset the AeroHome thermostat?" if "rewrite" in s
                        else "Hold the dial for 15 seconds [1].")
    result = handle_query("and how do I reset that thermostat?", session_id="t-switch")
    assert result["retrieval"]["chunks"][0]["domain"] == "smart_home_support"
    assert "searched all knowledge bases" in result["retrieval"]["domain_hint"]


def test_rule_fallback_without_llm(no_llm):
    memory_agent.save_turn("t-rule", "How do I reset the thermostat?", "How do I reset the thermostat?",
                           "...", "answered", "procedural")
    resolved = memory_agent.resolve("t-rule", "and how long does it take?")
    assert resolved["method"] == "rule" and "reset the thermostat" in resolved["resolved_query"]


def test_memory_is_separate_from_knowledge_base(fake_llm):
    before = vector_store.count()
    handle_query("How many days of sick leave do I get?", session_id="t-sep")
    assert vector_store.count() == before
    client = app.test_client()
    assert len(client.get("/api/session/t-sep").get_json()) == 1
    client.delete("/api/session/t-sep")
    assert memory_agent.get_history("t-sep") == []


def test_transparency_data_for_answer(fake_llm):
    result = handle_query("How many days of sick leave do I get?", session_id="t-tr")
    chunks = result["retrieval"]["chunks"]
    assert chunks[0]["citation"] == 1 and chunks[0]["cited"] is True
    assert [s["number"] for s in result["sources"]] == [c["citation"] for c in chunks if c["cited"]]
    assert chunks[0]["section"] == "Sick Leave"
    assert [step["agent"] for step in result["trace"]] == [
        "conversation_memory", "query_understanding", "retrieval", "response_generation"]


def test_transparency_data_when_not_found(fake_llm):
    result = handle_query("What is the dress code on Fridays?", session_id="t-nf")
    assert result["status"] == "not_found" and result["retrieval"]["chunks"] == []
    rejected = result["retrieval"]["rejected"]
    assert rejected and all(r["score"] < result["retrieval"]["min_score"] for r in rejected)
