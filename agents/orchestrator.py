import time
import uuid

import analytics
from agents import clarification_agent, memory_agent, query_understanding, response_agent, retrieval_agent
from config import MIN_SCORE, TOP_K


def empty_final(query):
    return {"query": query, "status": "error", "answer": "", "query_type": "",
            "sources": [], "confidence": {"level": "None", "score": 0.0, "reason": ""},
            "understanding": None, "retrieval": None, "response": None,
            "memory": None, "clarification": None, "parts": [], "trace": [], "errors": [],
            "suggestions": [], "latency_ms": 0.0, "analytics": None}


SUGGESTION_MIN_SCORE = 0.30   # rejected matches below this are unrelated, so they are not suggested


def suggestions_for(final):
    """Closest topics for unanswered questions."""
    seen, result = set(), []
    for item in final["parts"] or [final]:
        if item["status"] != "not_found":
            continue
        for match in (item.get("retrieval") or {}).get("rejected", []):
            label = match.get("section") or match["filename"]
            if match["score"] < SUGGESTION_MIN_SCORE or (match["filename"], label) in seen:
                continue
            seen.add((match["filename"], label))
            result.append({"label": label, "filename": match["filename"], "domain": match["domain"],
                           "score": match["score"]})
    return result[:3]


class Trace:
    def __init__(self):
        self.steps = []

    def run(self, agent, function, *args, **kwargs):
        start = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            self.steps.append({"agent": agent, "ms": round((time.perf_counter() - start) * 1000, 1)})


def understand_safely(query, trace, errors):
    try:
        return trace.run("query_understanding", query_understanding.understand, query)
    except Exception as error:
        errors.append(f"Classification failed: {error}")
        return {"agent": "query_understanding", "status": "error", "error": str(error),
                "query": query, "normalized_query": query.strip(), "query_type": "factual",
                "confidence": 0.0, "method": "fallback", "needs_clarification": False,
                "routing": {"path": "single_search", "sub_queries": []}}


def mark_citations(retrieval, response):
    if not retrieval:
        return
    cited = {s["number"] for s in (response or {}).get("sources", [])}
    for i, chunk in enumerate(retrieval["chunks"], start=1):
        chunk["citation"] = i
        chunk["cited"] = i in cited


def retrieve(understanding, domain, domain_hint, top_k, min_score, trace):
    if domain or not domain_hint:
        return trace.run("retrieval", retrieval_agent.retrieve, understanding, domain, top_k, min_score)
    retrieval = trace.run("retrieval", retrieval_agent.retrieve, understanding, domain_hint, top_k, min_score)
    retrieval["domain_hint"] = domain_hint
    if retrieval["status"] == "no_results":
        retrieval = trace.run("retrieval", retrieval_agent.retrieve, understanding, None, top_k, min_score)
        retrieval["domain_hint"] = f"{domain_hint} (nothing relevant there; searched all knowledge bases)"
    return retrieval


def answer(understanding, domain, top_k, min_score, trace, final, domain_hint=None, conversation="",
           check_interpretations=False, session_id=None):
    errors = final["errors"]
    final["understanding"] = understanding
    final["query_type"] = understanding["query_type"]

    retrieval = retrieve(understanding, domain, domain_hint, top_k, min_score, trace)
    final["retrieval"] = retrieval
    if retrieval["status"] == "error":
        errors.append(retrieval["error"])
        final["answer"] = "Searching the knowledge base failed. Please try again."
        return final

    if check_interpretations and not domain_hint:
        clarification = clarification_agent.check_interpretations(understanding, retrieval, bool(domain))
        if clarification:
            trace.steps.append({"agent": "clarification", "ms": 0.0})
            memory_agent.set_pending(session_id, clarification)
            final.update(status="needs_clarification", answer=clarification["question"],
                         clarification=clarification)
            return final

    try:
        response = trace.run("response_generation", response_agent.generate, understanding, retrieval,
                             conversation)
    except Exception as error:
        errors.append(f"Response generation failed: {error}")
        final["answer"] = "The answer could not be generated. Please try again."
        return final
    final["response"] = response
    if response["error"]:
        errors.append(response["error"])
    mark_citations(retrieval, response)

    final["status"] = response["status"]
    final["answer"] = response["answer"]
    final["sources"] = response["sources"]
    final["confidence"] = response["confidence"]
    return final


def answer_parts(questions, domain, top_k, min_score, trace, final):
    for i in range(1, len(questions)):
        q = questions[i]["query"]
        if memory_agent.is_follow_up(q, [{"resolved_query": questions[i - 1]["query"]}]):
            questions[i]["query"], _ = memory_agent.rewrite(
                [{"resolved_query": questions[i - 1]["query"], "answer": ""}], q)
    results = []
    for q in questions:
        part = empty_final(q["query"])
        answer(understand_safely(q["query"], trace, part["errors"]), q["domain"] or domain,
               top_k, min_score, trace, part)
        results.append(part)
    if len(results) == 1:
        single = results[0]
        for key in ("status", "answer", "query_type", "sources", "confidence",
                    "understanding", "retrieval", "response"):
            final[key] = single[key]
        final["errors"] += single["errors"]
    else:
        final["parts"] = results
        final["status"] = "answered" if any(r["status"] == "answered" for r in results) else results[0]["status"]
        final["answer"] = "\n\n".join(f"{r['query']}\n{r['answer']}" for r in results)
        final["query_type"] = "multi_part"
        final["understanding"] = results[0]["understanding"]
    return final


def handle_query(query, domain=None, top_k=TOP_K, min_score=MIN_SCORE,
                 session_id=None, clarification_reply=False, input_mode="text"):
    started = time.perf_counter()
    session_id = session_id or uuid.uuid4().hex[:12]
    trace = Trace()
    final = empty_final(query)
    final["session_id"] = session_id

    if not query or not query.strip():
        final["errors"].append("Empty query.")
        final["answer"] = "Please type a question."
        return final

    pending = memory_agent.pop_pending(session_id) if clarification_reply else None
    if pending:
        questions = trace.run("clarification", clarification_agent.refine, pending, query)
        final["clarification"] = {**pending, "status": "resolved", "reply": query,
                                  "refined_queries": [q["query"] for q in questions]}
        answer_parts(questions, domain, top_k, min_score, trace, final)
        final["clarification"]["refined_queries"] = [q["query"] for q in questions]
        resolved = " | ".join(q["query"] for q in questions)
        memory = {"agent": "conversation_memory", "session_id": session_id, "query": query,
                  "resolved_query": resolved, "is_follow_up": False, "missing_context": False,
                  "method": "clarification", "used_turns": [], "domain_hint": None,
                  "history_turns": len(memory_agent.get_history(session_id))}
    else:
        memory = trace.run("conversation_memory", memory_agent.resolve, session_id, query)
        resolved = memory["resolved_query"]

        understanding = understand_safely(resolved, trace, final["errors"])
        final["understanding"] = understanding
        final["query_type"] = understanding["query_type"]

        kind, parts = clarification_agent.detect(understanding, memory)
        reason = ""
        if kind == "multi_part":
            together, reason = clarification_agent.plan_parts(parts, domain)
            if together:
                final["clarification"] = {"agent": "clarification", "kind": "multi_part",
                                          "status": "resolved_together", "parts": parts, "reason": reason,
                                          "refined_queries": parts}
                answer_parts([{"query": p, "domain": None} for p in parts], domain, top_k, min_score,
                             trace, final)
                kind = None
                parts = None
        if kind:
            clarification = trace.run("clarification", clarification_agent.ask, understanding, kind,
                                      parts, domain, reason)
            memory_agent.set_pending(session_id, clarification)
            final["clarification"] = clarification
            final["status"] = "needs_clarification"
            final["answer"] = clarification["question"]
        elif parts is not None:
            answer(understanding, domain, top_k, min_score, trace, final,
                   domain_hint=None if domain else memory.get("domain_hint"),
                   conversation=memory.get("context_for_response", ""),
                   check_interpretations=True, session_id=session_id)

    final["memory"] = memory
    final["trace"] = trace.steps

    used = final["parts"] or [final]
    documents, sections, turn_domain = [], [], None
    for item in used:
        for src in item.get("sources", []):
            if src["filename"] not in documents:
                documents.append(src["filename"])
            sections.append(src.get("section"))
        chunks = (item.get("retrieval") or {}).get("chunks", [])
        if chunks and not turn_domain:
            turn_domain = next((c["domain"] for c in chunks if c.get("cited")), chunks[0]["domain"])
    topics = memory_agent.extract_topics(resolved + " " + final["answer"], sections)
    memory_agent.save_turn(session_id, query, resolved, final["answer"], final["status"], final["query_type"],
                           documents=documents, domain=turn_domain, topics=topics,
                           clarification_reply=query if pending else None)
    final["memory"]["stored"] = {"documents": documents, "domain": turn_domain, "topics": topics}

    final["suggestions"] = suggestions_for(final)
    final["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
    final["analytics"] = analytics.record_turn(final, input_mode=input_mode, selected_domain=domain,
                                               latency_ms=final["latency_ms"])
    return final
