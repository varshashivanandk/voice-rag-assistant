import os
import shutil

os.environ["RAG_DATA_DIR"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_eval")
shutil.rmtree(os.environ["RAG_DATA_DIR"], ignore_errors=True)

from app import ingest_file
from agents import llm
from agents.orchestrator import handle_query

LP, HB, RW, HOL = "leave_policy.docx", "employee_handbook.pdf", "remote_work_it_faq.txt", "holiday_calendar_2026.csv"
MAN, TRB, WAR, SPC = ("thermostat_t2_user_manual.pdf", "troubleshooting_guide.docx",
                      "warranty_and_returns.txt", "product_specifications.csv")

CORE_DOMAINS = ("hr_policy", "smart_home_support")   # Milestones 1-3 evaluate these two domains

CLARIFICATION_CASES = [
    ("leave", "ambiguous", "Sick leave", LP),
    ("warranty", "ambiguous", "T2 Pro warranty period", (WAR, SPC)),
    ("policy", "ambiguous", "password policy", RW),
    ("help", "ambiguous", "How do I contact AeroHome support?", TRB),
    ("How do I apply?", "incomplete", "Earned leave", LP),
    ("What is the price?", "incomplete", "AirPure P5", SPC),
    ("What is the notice period?", "incomplete", "during probation", HB),
    ("How do I reset it?", "missing_context", "the thermostat", MAN),
    ("How do I install it?", "missing_context", "the smart thermostat", MAN),
    ("What is its warranty?", "missing_context", "the T2 Pro", WAR),
    ("Can I carry them forward?", "missing_context", "unused sick leave days", LP),
    ("What is the helpdesk phone number?", "multiple_interpretations", "@hr_policy", RW),
    ("How many days of sick leave do I get and how do I apply for leave?", "multi_part_together", None, None),
    ("How do I factory reset the thermostat? And how long does the reset take?", "multi_part_together", None, None),
    ("What is the price of the AirPure P5 and how many days of casual leave do I get?",
     "multi_part", "Answer all parts", None),
    ("When is the Diwali holiday? How do I claim warranty for a faulty device?", "multi_part", "2", WAR),
    ("How many days of casual leave do I get?", None, None, None),
    ("How do I factory reset the thermostat?", None, None, None),
    ("What is the difference between casual leave and sick leave?", None, None, None),
    ("What is the toll free support number?", None, None, None),
    ("When is the Diwali holiday this year?", None, None, None),
    ("What should I do if my laptop is stolen?", None, None, None),
    ("How long do refunds take?", None, None, None),
    ("Which purifier covers a bigger room, AirPure P3 or AirPure P5?", None, None, None),
]

CONVERSATIONS = {
    "Follow-up questions (HR)": [
        ("How many days of sick leave do I get?", False, LP),
        ("what about casual leave?", False, LP),
        ("can I carry it forward to next year?", False, LP),
    ],
    "Topic continuation (smart home)": [
        ("How do I install the smart thermostat?", False, MAN),
        ("and how do I connect it to Wi-Fi?", False, MAN),
        ("what does error E3 mean for it?", False, TRB),
    ],
    "Clarification reply inside a conversation": [
        ("What is the price of the AirPure P5?", False, SPC),
        ("warranty", False, None),
        ("AirPure P5 warranty", True, WAR),
    ],
    "Context switching between domains": [
        ("How many days of earned leave do I get?", False, LP),
        ("How do I factory reset the thermostat?", False, MAN),
        ("and how long does it take?", False, MAN),
        ("When is the Diwali holiday?", False, HOL),
    ],
}


def pct(a, b):
    return round(100 * a / b, 1) if b else 0


def load_documents():
    for domain in CORE_DOMAINS:
        for name in sorted(os.listdir(os.path.join("sample_docs", domain))):
            with open(os.path.join("sample_docs", domain, name), "rb") as f:
                ingest_file(name, f.read(), domain)


def top_file(result):
    items = result["parts"] or [result]
    chunks = (items[-1].get("retrieval") or {}).get("chunks", [])
    return chunks[0]["filename"] if chunks else None


def predicted_kind(result):
    c = result.get("clarification")
    if not c:
        return None
    if c.get("status") == "resolved_together":
        return "multi_part_together"
    return c["kind"]


def evaluate_clarification(lines):
    detect_ok, resolve_ok, resolve_n, rows = 0, 0, 0, []
    for i, (query, expected, reply, expected_file) in enumerate(CLARIFICATION_CASES):
        session = f"clar-{i}"
        result = handle_query(query, session_id=session)
        kind = predicted_kind(result)
        ok = kind == expected
        detect_ok += ok
        resolved = ""
        if reply and result["status"] == "needs_clarification":
            if reply.startswith("@"):
                domain = reply[1:]
                reply = next(o for o, d in result["clarification"]["option_domains"].items() if d == domain)
            second = handle_query(reply, session_id=session, clarification_reply=True)
            refined = " | ".join(second["clarification"]["refined_queries"])
            if expected_file:
                resolve_n += 1
                good = top_file(second) in (expected_file if isinstance(expected_file, tuple) else (expected_file,))
                resolve_ok += good
                resolved = f"{refined} → {top_file(second)} {'✔' if good else '✘'}"
            else:
                resolved = f"{refined} → {len(second['parts'])} answers"
        question = (result["clarification"] or {}).get("question", "") if result["status"] == "needs_clarification" else ""
        rows.append(f"| {query} | {expected} | {kind} | {'✔' if ok else '✘'} | {question[:90]} | {resolved} |")
    n = len(CLARIFICATION_CASES)
    lines += ["## 1. Clarification detection", "",
              f"**{detect_ok} of {n} ({pct(detect_ok, n)}%)** queries handled correctly "
              "(asked with the right kind of question, answered together, or answered directly).", "",
              f"## 2. Clarification resolution", "",
              f"**{resolve_ok} of {resolve_n} ({pct(resolve_ok, resolve_n)}%)** refined queries found the expected "
              "document after the user's reply.", "",
              "| Query | Expected | Detected | | Follow-up question | After reply |", "|---|---|---|---|---|---|"]
    lines += rows + [""]
    return pct(detect_ok, n), pct(resolve_ok, resolve_n)


def evaluate_conversations(lines):
    method = "LLM rewriting" if llm.is_available() else "rule fallback (no GROQ_API_KEY)"
    lines += ["## 3. Multi-turn conversations", "", f"Follow-ups resolved with: {method}.", ""]
    total, correct = 0, 0
    for name, turns in CONVERSATIONS.items():
        session = "conv-" + name
        lines += [f"### {name}", "", "| Message | Understood as | Follow-up | Status | Top document | Expected | |",
                  "|---|---|---|---|---|---|---|"]
        for message, is_reply, expected_file in turns:
            result = handle_query(message, session_id=session, clarification_reply=is_reply)
            memory = result["memory"] or {}
            got = top_file(result)
            if expected_file is None:
                ok = result["status"] == "needs_clarification"
                expected_text = "clarification"
            else:
                ok = got == expected_file
                expected_text = expected_file
            total += 1
            correct += ok
            lines.append(f"| {message} | {memory.get('resolved_query', '')} | {memory.get('is_follow_up')} | "
                         f"{result['status']} | {got} | {expected_text} | {'✔' if ok else '✘'} |")
        lines.append("")
    lines.insert(lines.index(f"Follow-ups resolved with: {method}.") + 1,
                 f"\n**{correct} of {total} turns ({pct(correct, total)}%)** found the expected document "
                 "(or asked for clarification where expected).")
    return pct(correct, total)


if __name__ == "__main__":
    load_documents()
    lines = ["# Milestone 3 Evaluation Results", ""]
    detection, resolution = evaluate_clarification(lines)
    conversation = evaluate_conversations(lines)
    lines += ["## 4. Voice and transparency", "",
              "Voice input/output is tested manually in the browser: see `docs/voice_test_checklist.md`. "
              "Transparency data (citation mapping, scores, rejected chunks) is checked by `tests/test_conversation.py`."]
    with open("evaluation/milestone3_results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Clarification detection: {detection}%  resolution: {resolution}%  multi-turn: {conversation}%")
    print("Full report: evaluation/milestone3_results.md")
