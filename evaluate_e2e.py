# Milestone 4 end-to-end evaluation (3 domains)
#   python evaluate_e2e.py
# Writes evaluation/milestone4_e2e_results.md and milestone4_metrics.json

import json
import os
import re
import shutil
import statistics
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
os.environ["RAG_DATA_DIR"] = os.path.join(BASE, "data_eval_m4")
shutil.rmtree(os.environ["RAG_DATA_DIR"], ignore_errors=True)

import analytics                                              # noqa: E402
import vector_store                                           # noqa: E402
from app import ingest_file                                   # noqa: E402
from agents import llm                                        # noqa: E402
from agents.orchestrator import handle_query                  # noqa: E402

DOMAINS = ("hr_policy", "smart_home_support", "banking_support")
OK, NO = "✔", "✘"
HISTORY = []          # every result returned by the pipeline in this run, in order


def pct(a, b):
    return round(100 * a / b, 1) if b else 0.0


def mark(flag):
    return OK if flag else NO


def ask(message, **kwargs):
    result = handle_query(message, **kwargs)
    HISTORY.append(result)
    return result


def load_documents():
    for domain in DOMAINS:
        for name in sorted(os.listdir(os.path.join("sample_docs", domain))):
            with open(os.path.join("sample_docs", domain, name), "rb") as f:
                ingest_file(name, f.read(), domain)


def chunks_of(result):
    items = result["parts"] or [result]
    return (items[-1].get("retrieval") or {}).get("chunks", [])


def top_file(result):
    chunks = chunks_of(result)
    return chunks[0]["filename"] if chunks else None


def hit(result, expected):
    return any(c["filename"] == e["file"] and e["text"].lower() in c["text"].lower()
               for c in chunks_of(result) for e in expected)


def transparency_ok(result):
    """Sources, chunks, scores and citation flags of an answer must agree with each other."""
    chunks = result["retrieval"]["chunks"]
    numbers = {int(n) for n in re.findall(r"\[(\d+)\]", result["answer"])}
    for s in result["sources"]:
        if not 1 <= s["number"] <= len(chunks):
            return False
        c = chunks[s["number"] - 1]
        if (c["chunk_id"], c["filename"], c["score"], c["page"]) != (s["chunk_id"], s["filename"], s["score"], s["page"]):
            return False
        if not c.get("cited"):
            return False
    cited_chunks = {c["chunk_id"] for c in chunks if c.get("cited")}
    return cited_chunks == {s["chunk_id"] for s in result["sources"]} and numbers >= {s["number"] for s in result["sources"]}


def stats(values):
    if not values:
        return {"avg": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}
    ordered = sorted(values)
    return {"avg": round(statistics.mean(values), 1), "p50": round(statistics.median(values), 1),
            "p95": round(ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))], 1), "max": round(ordered[-1], 1)}


# 1. Retrieval, routing, confidence, latency
def evaluate_queries(lines, metrics):
    data = json.load(open("evaluation/test_queries.json")) + json.load(open("evaluation/e2e_queries.json"))["banking_queries"]
    rows, per = [], defaultdict(lambda: Counter())
    latencies, by_domain_latency = [], defaultdict(list)
    levels = Counter()
    trace_ms = defaultdict(list)
    transparency = [0, 0]
    unnecessary = 0
    answerable = 0
    false_refusals = 0
    cited_expected = [0, 0]

    for item in data:
        r = ask(item["question"], session_id=f"q-{item['id']}")
        key = (item["domain"], item["type"])
        latencies.append(r["latency_ms"])
        by_domain_latency[item["domain"]].append(r["latency_ms"])
        for step in r["trace"]:
            trace_ms[step["agent"]].append(step["ms"])

        if item["type"] == "unavailable":
            ok = r["status"] == "not_found"
            result_text = "not found (correct)" if ok else f"{r['status']} (wrong)"
        else:
            answerable += 1
            asked = r["status"] == "needs_clarification"
            unnecessary += asked
            false_refusals += r["status"] == "not_found"
            ok = hit(r, item["expected"])
            result_text = "relevant chunk kept" if ok else ("clarification asked" if asked else "MISSED")
            per[key]["top1"] += bool(chunks_of(r)) and any(
                chunks_of(r)[0]["filename"] == e["file"] and e["text"].lower() in chunks_of(r)[0]["text"].lower()
                for e in item["expected"])
            per[key]["routing"] += r["query_type"] == item["type"]
            if r["status"] == "answered":
                levels[r["confidence"]["level"]] += 1
                transparency[1] += 1
                transparency[0] += transparency_ok(r)
                cited_expected[1] += 1
                cited_expected[0] += any(s["filename"] == e["file"] for s in r["sources"] for e in item["expected"])
        per[key]["ok"] += ok
        per[key]["n"] += 1
        rows.append(f"| {item['id']} | {item['question']} | {r['query_type']} | {r['status']} | "
                    f"{r['retrieval']['top_score'] if r['retrieval'] else ''} | {result_text} | {r['latency_ms']} |")

    total_ok = sum(c["ok"] for c in per.values())
    total_n = sum(c["n"] for c in per.values())
    routed = sum(c["routing"] for c in per.values())
    routed_n = sum(c["n"] for (d, t), c in per.items() if t != "unavailable")
    top1 = sum(c["top1"] for c in per.values())

    lines += ["## 1. Retrieval, routing and confidence across three domains", "",
              f"{total_n} labelled questions run through the full pipeline with all three domains loaded and no domain filter.", "",
              "| Domain | Type | Correct | Top-1 | Routing |", "|---|---|---|---|---|"]
    for (domain, qtype), c in sorted(per.items()):
        top = f"{c['top1']}/{c['n']}" if qtype != "unavailable" else "n/a"
        route = f"{c['routing']}/{c['n']}" if qtype != "unavailable" else "n/a"
        lines.append(f"| {domain} | {qtype} | {c['ok']} of {c['n']} | {top} | {route} |")
    lines += ["", "Correct means a relevant chunk was retrieved (answerable questions) or the question was "
              "refused as not found (unavailable questions).", "",
              "| Metric | Value |", "|---|---|",
              f"| Retrieval accuracy (all questions) | {total_ok} of {total_n} ({pct(total_ok, total_n)}%) |",
              f"| Top-1 accuracy (answerable) | {top1} of {answerable} ({pct(top1, answerable)}%) |",
              f"| Query routing accuracy (answerable) | {routed} of {routed_n} ({pct(routed, routed_n)}%) |",
              f"| Unnecessary clarification requests (answerable) | {unnecessary} of {answerable} ({pct(unnecessary, answerable)}%) |",
              f"| False refusals (answerable returned not found) | {false_refusals} of {answerable} |"]
    if llm.is_available():
        lines += [f"| Answers citing the expected document | {cited_expected[0]} of {cited_expected[1]} ({pct(*cited_expected)}%) |",
                  f"| Confidence of answered questions | High {levels['High']}, Medium {levels['Medium']}, Low {levels['Low']} |",
                  f"| Transparency data consistent (sources, chunks, scores, citations) | {transparency[0]} of {transparency[1]} ({pct(*transparency)}%) |"]
    lines += ["", "### Response time", "", "| Scope | Average (ms) | p50 | p95 | Max |", "|---|---|---|---|---|"]
    overall = stats(latencies)
    lines.append(f"| All questions | {overall['avg']} | {overall['p50']} | {overall['p95']} | {overall['max']} |")
    for domain, values in sorted(by_domain_latency.items()):
        s = stats(values)
        lines.append(f"| {domain} | {s['avg']} | {s['p50']} | {s['p95']} | {s['max']} |")
    lines += ["", "| Agent | Average time (ms) |", "|---|---|"]
    lines += [f"| {agent.replace('_', ' ')} | {round(statistics.mean(v), 1)} |" for agent, v in sorted(trace_ms.items())]
    lines += ["", "<details><summary>All questions</summary>", "",
              "| ID | Question | Type | Status | Top score | Result | ms |", "|---|---|---|---|---|---|---|"]
    lines += rows + ["", "</details>", ""]

    metrics.update({
        "questions": total_n, "retrieval_accuracy": pct(total_ok, total_n), "top1_accuracy": pct(top1, answerable),
        "routing_accuracy": pct(routed, routed_n), "unnecessary_clarifications": pct(unnecessary, answerable),
        "false_refusals": false_refusals, "latency_ms": overall,
        "transparency_consistency": pct(*transparency) if transparency[1] else None,
        "citing_expected_document": pct(*cited_expected) if cited_expected[1] else None})


# 2. Answer grounding (needs the LLM)
def evaluate_answers(lines, metrics):
    lines += ["## 2. Response grounding", ""]
    if not llm.is_available():
        lines += ["Skipped: GROQ_API_KEY is not set. Add it to .env and run this script again.", ""]
        return
    checks = json.load(open("evaluation/e2e_queries.json"))["answer_checks"]
    rows, passed = [], 0
    for c in checks:
        r = ask(c["question"], session_id="answers")
        plain = (r["answer"].lower().replace(",", "").replace("\u202f", " ").replace("\u00a0", " ").replace("\u2011", "-"))
        correct = all(any(o.lower() in plain for o in w.split("|")) for w in c["must_contain"])
        attributed = c["file"] is None or any(s["filename"] == c["file"] for s in r["sources"])
        ok = r["status"] == c["status"] and correct and attributed
        passed += ok
        rows.append(f"| {c['question']} | {r['status']} | {r['confidence']['level']} | {len(r['sources'])} | {mark(ok)} |")
    lines += [f"**{passed} of {len(checks)} ({pct(passed, len(checks))}%)** answers had the expected status, contained the key "
              "fact and cited the expected document. Unavailable questions must be refused.", "",
              "| Question | Status | Confidence | Sources | Pass |", "|---|---|---|---|---|"] + rows + [""]
    metrics["grounded_answers"] = pct(passed, len(checks))


# 3. Clarification
def evaluate_clarification(lines, metrics):
    cases = json.load(open("evaluation/e2e_queries.json"))["clarification"]
    detect_ok, resolve_ok, resolve_n, rows = 0, 0, 0, []
    for i, c in enumerate(cases):
        session = f"clar-{i}"
        r = ask(c["query"], session_id=session)
        clar = r.get("clarification") or {}
        kind = "multi_part_together" if clar.get("status") == "resolved_together" else clar.get("kind")
        ok = kind == c["expected_kind"]
        detect_ok += ok
        after = ""
        if c["reply"] and r["status"] == "needs_clarification":
            second = ask(c["reply"], session_id=session, clarification_reply=True)
            resolve_n += 1
            good = top_file(second) == c["expected_file"]
            resolve_ok += good
            after = f"{top_file(second)} {mark(good)}"
        rows.append(f"| {c['query']} | {c['expected_kind']} | {kind} | {mark(ok)} | {after} |")
    n = len(cases)
    lines += ["## 3. Clarification behaviour", "",
              f"**Detection: {detect_ok} of {n} ({pct(detect_ok, n)}%)**, including questions that must not trigger a clarification. "
              f"**Resolution: {resolve_ok} of {resolve_n} ({pct(resolve_ok, resolve_n)}%)** refined questions reached the expected document.", "",
              "| Query | Expected | Detected | | After reply |", "|---|---|---|---|---|"] + rows + [""]
    metrics.update({"clarification_detection": pct(detect_ok, n), "clarification_resolution": pct(resolve_ok, resolve_n)})


# 4. Multi-turn memory and context switching
def evaluate_conversations(lines, metrics):
    conversations = json.load(open("evaluation/e2e_queries.json"))["conversations"]
    total, correct, leaks, switches = 0, 0, 0, 0
    lines += ["## 4. Multi-turn memory and context switching", ""]
    for conv in conversations:
        lines += [f"### {conv['name']}", "", "| Message | Understood as | Follow-up | Top document | Expected | |", "|---|---|---|---|---|---|"]
        session = "conv-" + conv["name"]
        for t in conv["turns"]:
            r = ask(t["message"], session_id=session, clarification_reply=t["reply"])
            memory = r["memory"] or {}
            got = top_file(r)
            if t["expected_file"] is None:
                ok = r["status"] == "needs_clarification"
            else:
                ok = got == t["expected_file"]
            ok = ok and bool(memory.get("is_follow_up")) == t["follow_up"]
            if not t["follow_up"] and not t["reply"] and total:
                switches += 1
                leaks += bool(memory.get("used_turns"))
            total += 1
            correct += ok
            lines.append(f"| {t['message']} | {memory.get('resolved_query', '')} | {memory.get('is_follow_up')} | "
                         f"{got} | {t['expected_file']} | {mark(ok)} |")
        lines.append("")
    lines += [f"**Memory consistency: {correct} of {total} turns ({pct(correct, total)}%)** found the expected document "
              "and treated the turn correctly as a follow-up or a new question.",
              f"**Context leakage: {leaks} of {switches}** new questions received history from an earlier turn.", ""]
    metrics.update({"memory_consistency": pct(correct, total), "context_leaks": leaks})


# 5. Voice transcripts
def evaluate_voice(lines, metrics):
    cases = json.load(open("evaluation/e2e_queries.json"))["voice_transcripts"]
    rows, ok_count = [], 0
    for i, c in enumerate(cases):
        r = ask(c["spoken"], session_id=f"voice-{i}", input_mode="voice")
        ok = top_file(r) == c["expected_file"]
        ok_count += ok
        rows.append(f"| {c['spoken']} | {r['understanding']['normalized_query'] if r['understanding'] else ''} | "
                    f"{top_file(r)} | {c['expected_file']} | {mark(ok)} |")
    lines += ["## 5. Voice transcripts", "",
              "Typical speech recognition output (lower case, no punctuation, filler words) sent with `input_mode=voice`. "
              "Microphone capture, recognition accuracy and playback are browser features and are tested manually "
              "(`docs/voice_test_checklist.md`).", "",
              f"**{ok_count} of {len(cases)} ({pct(ok_count, len(cases))}%)** transcripts reached the expected document.", "",
              "| Spoken | Understood as | Top document | Expected | |", "|---|---|---|---|---|"] + rows + [""]
    metrics["voice_transcripts"] = pct(ok_count, len(cases))


# 6. Analytics accuracy and knowledge gap validation
def evaluate_analytics(lines, metrics):
    queries = json.load(open("evaluation/test_queries.json")) + json.load(open("evaluation/e2e_queries.json"))["banking_queries"]
    unavailable = [q["question"] for q in queries if q["type"] == "unavailable"]
    answerable = {q["question"] for q in queries if q["type"] != "unavailable"}

    for i, question in enumerate(unavailable):          # a second user asks the same unavailable questions
        ask(question, session_id=f"repeat-{i}")

    observed = Counter()
    for r in HISTORY:
        for item in (r["parts"] or [r]):
            observed[item["status"]] += 1
    summary = analytics.summary()
    checks = [
        ("Interactions recorded", len(HISTORY), summary["interactions"]),
        ("Questions recorded", sum(observed.values()), summary["questions"]),
        ("Answered", observed["answered"], summary["answered"]),
        ("Unanswered", observed["not_found"], summary["unanswered"]),
        ("Clarification requests", observed["needs_clarification"], summary["clarifications"]),
        ("Errors", observed["error"], summary["errors"]),
        ("Voice interactions", sum(1 for r in HISTORY if r["memory"] and r["session_id"].startswith("voice-")),
         round(summary["voice_share"] * summary["interactions"])),
    ]
    lines += ["## 6. Query analytics and knowledge gap detection", "",
              "### Recorded activity compared with actual interactions", "",
              "| Measure | Actual | Recorded | |", "|---|---|---|---|"]
    lines += [f"| {name} | {a} | {b} | {mark(a == b)} |" for name, a, b in checks]
    accurate = all(a == b for _, a, b in checks)

    gaps = analytics.gaps()
    found = lambda text: any(text.lower() in [s.lower() for s in g["sample_queries"] + [g["label"]]] for g in gaps)
    recalled = sum(found(q) for q in unavailable)
    false_gaps = [g for g in gaps if any(s in answerable for s in g["sample_queries"])]
    lines += ["", "### Knowledge gaps", "",
              f"Each unavailable question was asked twice, by two different sessions. **{recalled} of {len(unavailable)}** "
              f"known gaps were detected, with **{len(false_gaps)}** false gaps among {len(gaps)} reported.", "",
              "| Gap | Count | Kind | Priority | Closest document | Average best score |", "|---|---|---|---|---|---|"]
    for g in gaps:
        nearest = (g["closest_source"] or {}).get("filename", "")
        lines.append(f"| {g['label']} | {g['count']} | {g['kind']} | {g['priority']} | {nearest} | {g['avg_top_score']} |")

    text = (b"FIXED DEPOSIT RATES\nOrbit Bank fixed deposits pay 6.8% per year for 1 year and 7.1% per year for "
            b"2 to 3 years. The minimum deposit is Rs 10,000 and premature withdrawal carries a 1% penalty.\n")
    added = ingest_file("fixed_deposit_rates.txt", text, "banking_support")
    rechecked = analytics.recheck_gaps(vector_store.search)
    covered = [g["label"] for g in rechecked if g["covered_now"]]
    fd_ok = any("fixed deposit" in label.lower() for label in covered)
    others = [label for label in covered if "fixed deposit" not in label.lower()]
    lines += ["", "### Gap re-check after adding content", "",
              f"A document on fixed deposit rates (`{added['filename']}`) was added to the banking domain, then every gap was searched again. "
              f"Fixed deposit gap now covered: **{mark(fd_ok)}**. Other gaps wrongly reported as covered: **{len(others)}**.", ""]

    metrics.update({"analytics_accurate": accurate, "gap_recall": pct(recalled, len(unavailable)),
                    "false_gaps": len(false_gaps), "gap_recheck_ok": fd_ok and not others})


if __name__ == "__main__":
    load_documents()
    lines = ["# Milestone 4 End-to-End Test Results", "",
             f"Domains: {', '.join(DOMAINS)}. Documents: {len(os.listdir(os.path.join('sample_docs', DOMAINS[0])))} per domain "
             f"(PDF, DOCX, TXT, CSV). Answer generation: "
             f"{'Groq ' + os.environ.get('GROQ_MODEL', 'openai/gpt-oss-120b') if llm.is_available() else 'not run (no GROQ_API_KEY)'}.", ""]
    metrics = {"llm": llm.is_available()}
    evaluate_queries(lines, metrics)
    evaluate_answers(lines, metrics)
    evaluate_clarification(lines, metrics)
    evaluate_conversations(lines, metrics)
    evaluate_voice(lines, metrics)
    evaluate_analytics(lines, metrics)
    with open("evaluation/milestone4_e2e_results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open("evaluation/milestone4_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(json.dumps(metrics, indent=2))
    print("Full report: evaluation/milestone4_e2e_results.md")
