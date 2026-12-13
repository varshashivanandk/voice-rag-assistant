import os
import sys
import tempfile

os.environ.setdefault("RAG_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import analytics


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(analytics, "DB_PATH", str(tmp_path / "analytics.db"))
    analytics.create_tables()
    return analytics


def chunk(chunk_id="ab12cd34_0", filename="leave_policy.docx", domain="hr_policy", score=0.7, cited=True, section="Sick Leave"):
    return {"rank": 1, "chunk_id": chunk_id, "chunk_index": 0, "filename": filename, "domain": domain,
            "page": None, "section": section, "score": score, "text": "text", "cited": cited}


def final(query, status="answered", level="High", top=0.7, chunks=None, rejected=None, session="s1", parts=None,
          follow_up=False, clarification=None, query_type="factual"):
    chunks = [chunk(score=top)] if chunks is None and status == "answered" else (chunks or [])
    retrieval = {"chunks": chunks, "rejected": rejected or [], "filtered_out": 0, "top_score": top}
    return {"query": query, "status": status, "answer": "x", "query_type": query_type, "session_id": session,
            "sources": [{"number": 1, "filename": c["filename"], "section": c["section"]} for c in chunks if c["cited"]],
            "confidence": {"level": level, "score": top, "reason": ""}, "retrieval": retrieval,
            "understanding": {"query_type": query_type, "confidence": 0.9, "routing": {"path": "single_search"}},
            "memory": {"resolved_query": query, "is_follow_up": follow_up}, "clarification": clarification,
            "parts": parts or [], "errors": []}


def unanswered(query, session="s1", top=0.2):
    rejected = [{"filename": "warranty_and_returns.txt", "domain": "smart_home_support", "page": None,
                 "section": "Returns", "chunk_id": "ef56ab78_3", "score": top, "text": "t"}]
    return final(query, "not_found", "None", top, rejected=rejected, session=session)


def test_record_and_summary(store):
    store.record_turn(final("How many days of sick leave?"), latency_ms=120.0)
    store.record_turn(unanswered("What is the dress code?"), latency_ms=80.0)
    store.record_turn(final("leave", "needs_clarification", "None", 0.0, chunks=[]), input_mode="voice", latency_ms=40.0)
    s = store.summary()
    assert (s["interactions"], s["questions"], s["answered"], s["unanswered"], s["clarifications"]) == (3, 3, 1, 1, 1)
    assert s["resolution_rate"] == 0.5
    assert s["voice_share"] == pytest.approx(1 / 3, abs=0.001)
    assert s["latency_ms"]["p50"] == 80.0


def test_flags_and_resolution(store):
    store.record_turn(final("q1", level="Low", top=0.5))
    store.record_turn(unanswered("q2"))
    store.record_turn(final("q3", follow_up=True))
    store.record_turn(final("q4", clarification={"status": "resolved"}))
    rows = {r["query"]: r for r in store.list_queries()["items"]}
    assert rows["q1"]["flag_reason"] == "low_confidence"
    assert rows["q2"]["flag_reason"] == "unanswered"
    assert rows["q3"]["resolution"] == "follow_up" and rows["q3"]["flag_reason"] is None
    assert rows["q4"]["resolution"] == "clarified"


def test_multi_part_records_one_row_per_question(store):
    parts = [final("Part one?"), unanswered("Part two?")]
    top = final("Part one? Part two?", parts=parts)
    top["status"] = "answered"
    ids = store.record_turn(top)["ids"]
    assert len(ids) == 2
    s = store.summary()
    assert s["interactions"] == 1 and s["questions"] == 2 and s["unanswered"] == 1


def test_sources_keep_roles_and_references(store):
    kept = [chunk("11aa22bb_0", score=0.7), chunk("11aa22bb_1", score=0.6, cited=False)]
    rejected = [{"filename": "x.txt", "domain": "hr_policy", "page": None, "section": None,
                 "chunk_id": "99ff00ee_2", "score": 0.3, "text": "t"}]
    store.record_turn(final("q", chunks=kept, rejected=rejected))
    sources = store.list_queries()["items"][0]["sources"]
    assert {s["role"] for s in sources} == {"cited", "retrieved", "rejected"}
    assert {s["doc_id"] for s in sources} == {"11aa22bb", "99ff00ee"}


def test_filters_and_grouping(store):
    store.record_turn(final("q1", chunks=[chunk(domain="hr_policy")]))
    store.record_turn(final("q2", chunks=[chunk(domain="banking_support", filename="loans_faq.txt")], query_type="procedural"))
    store.record_turn(unanswered("q3"))
    assert store.summary({"domain": "hr_policy"})["questions"] == 1
    assert store.summary({"query_type": "procedural"})["answered"] == 1
    assert store.summary({"status": "not_found"})["unanswered"] == 1
    assert store.summary({"confidence": "high"})["answered"] == 2
    assert store.summary({"date_from": "2999-01-01"})["questions"] == 0
    assert store.summary({"period": "24h"})["questions"] == 3
    assert {g["key"] for g in store.grouped("domain")} == {"hr_policy", "banking_support", "smart_home_support"}
    assert store.list_queries({"q": "q2"})["total"] == 1
    with pytest.raises(ValueError):
        store.grouped("id; DROP TABLE queries")


def test_trend_themes_and_frequent_questions(store):
    for _ in range(3):
        store.record_turn(final("How many days of sick leave do I get?"))
    store.record_turn(final("sick leave days how many do I get"))
    store.record_turn(final("When is Diwali?", chunks=[chunk(section="Holidays")]))
    assert store.trend()[0]["questions"] == 5
    assert store.themes()[0] == {**store.themes()[0], "theme": "Sick Leave", "questions": 4}
    top = store.frequent_questions()[0]
    assert top["count"] == 4


def test_gap_detection_clusters_repeated_unanswered(store):
    for i, text in enumerate(["Can I pair with a Zigbee hub?", "Does it work with Zigbee hub?", "zigbee hub pairing?"]):
        store.record_turn(unanswered(text, session=f"s{i}"))
    store.record_turn(unanswered("What is the dress code on Fridays?"))
    store.record_turn(final("How many days of sick leave?"))
    gaps = store.gaps()
    assert len(gaps) == 1
    gap = gaps[0]
    assert gap["count"] == 3 and gap["sessions"] == 3 and gap["kind"] == "missing_coverage"
    assert "zigbee" in gap["key_terms"] and gap["priority"] == "Medium"
    assert gap["closest_source"]["filename"] == "warranty_and_returns.txt"
    assert store.gaps(min_queries=1)[0]["count"] == 3 and len(store.gaps(min_queries=1)) == 2


def test_low_confidence_repeats_are_weak_coverage(store):
    for i in range(2):
        store.record_turn(final("warranty claim for refurbished unit", level="Low", top=0.5, session=f"s{i}"))
    gap = store.gaps()[0]
    assert gap["kind"] == "weak_coverage" and gap["low_confidence"] == 2


def test_recheck_marks_covered_gaps(store):
    for i in range(2):
        store.record_turn(unanswered("fixed deposit rate", session=f"s{i}"))
    covered = store.recheck_gaps(lambda q, top_k, domain: [{"score": 0.8, "filename": "fd.txt"}], min_score=0.45)
    missing = store.recheck_gaps(lambda q, top_k, domain: [], min_score=0.45)
    assert covered[0]["covered_now"] and covered[0]["current_source"] == "fd.txt"
    assert not missing[0]["covered_now"]


def test_voice_summary_export_and_clear(store):
    store.record_voice_event("success", lang="en-IN", confidence=0.9)
    store.record_voice_event("no_speech", error_code="no-speech")
    v = store.voice_summary()
    assert v["total"] == 2 and v["success_rate"] == 0.5 and v["errors"] == {"no-speech": 1}
    store.record_turn(final("q1"))
    assert store.export_csv().splitlines()[0].startswith("created_at,session_id,query")
    store.clear()
    assert store.summary()["questions"] == 0 and store.voice_summary()["total"] == 0


def test_recording_never_raises(store):
    assert store.record_turn({"broken": True}) is None



def test_recheck_ignores_unchanged_matches(store):
    for i in range(2):
        store.record_turn(unanswered("travel insurance cover", session=f"s{i}", top=0.5))
    same = store.recheck_gaps(lambda q, top_k, domain: [{"score": 0.52, "filename": "warranty_and_returns.txt"}],
                              min_score=0.45)
    stronger = store.recheck_gaps(lambda q, top_k, domain: [{"score": 0.7, "filename": "warranty_and_returns.txt"}],
                                  min_score=0.45)
    assert not same[0]["covered_now"]
    assert stronger[0]["covered_now"]
