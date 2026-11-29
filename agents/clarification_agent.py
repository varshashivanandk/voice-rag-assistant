# M3.1 Clarification Agent
#
# Decides when to ask the user a follow-up question instead of answering straight away.
#
# Kinds of clarification
#   ambiguous                 too vague / unclear terminology          "leave", "warranty"
#   incomplete                key information missing                  "How do I apply?", "What is the price?"
#   missing_context           refers to something never mentioned      "How do I install it?" (new conversation)
#   multiple_interpretations  search finds equally good answers in     "How long does a replacement take?"
#                             different knowledge bases                 (laptop replacement vs product replacement)
#   multi_part                several questions in one                 "What is the T2's price and how many days
#                             - answered together when all parts are     of casual leave do I get?"
#                               about the same document
#                             - otherwise the user is asked
#
# For each kind it writes a targeted follow-up question asking only for what is missing (options are
# taken from the knowledge base), keeps the original question while waiting, and after the reply
# combines both into refined question(s) that go back through Query Understanding -> Retrieval -> Response.

import json
import re

import vector_store
from agents import llm, prompts
from config import MIN_SCORE

AGENT = "clarification"
ALL_PARTS = "Answer all parts"
QUESTION_START = r"(?:how|what|when|where|who|which|why|can|could|do|does|is|are|should|will)"
MAX_PARTS_TOGETHER = 3
CLOSE_SCORES = 0.08       # two domains whose best scores differ less than this are equally likely

# Words that say WHAT is asked but not ABOUT WHAT ("How do I apply?" -> apply for what?)
GENERIC_WORDS = {
    "apply", "application", "reset", "install", "installation", "claim", "request", "connect", "setup",
    "set", "up", "submit", "return", "cancel", "change", "renew", "price", "cost", "fee", "charge",
    "warranty", "period", "notice", "days", "day", "time", "deadline", "limit", "steps", "step",
    "process", "procedure", "policy", "rules", "rule", "number", "contact", "eligible", "eligibility",
    "allowance", "budget", "amount", "duration", "approve", "approval", "work", "works", "take",
    "takes", "need", "allowed", "available", "start", "end", "it", "this", "that", "one",
}
STOPWORDS = {"a", "an", "the", "is", "are", "was", "of", "to", "in", "on", "for", "and", "or", "do", "does",
             "did", "i", "me", "my", "we", "our", "you", "your", "what", "how", "when", "where", "which",
             "who", "why", "can", "could", "should", "would", "will", "with", "about", "get", "many", "much",
             "long", "often", "there", "be", "any", "please", "tell", "much", "if", "so"}


# ---------------------------------------------------------------- detection helpers
def tidy(part):
    """'and what is its warranty' -> 'What is its warranty?'"""
    part = re.sub(r"^(and|also|plus)\s+", "", part.strip(), flags=re.I).rstrip("?").strip()
    return part[:1].upper() + part[1:] + "?"


def split_parts(text):
    """Split a multi-part query into its questions. Returns [] if it is a single question."""
    t = re.sub(r"\s*\(about:.*\)", "", text).strip()     # ignore context added by the memory rule
    parts = [p.strip() for p in re.split(r"\?\s+", t) if p.strip()]     # "...? ...?"
    if len(parts) >= 2:
        return [tidy(p) for p in parts]
    # "... and how/what/when ..." joins two questions (but not "between A and B")
    match = re.split(rf",?\s+(?:and|also|plus)\s+(?:also\s+)?(?={QUESTION_START}\b)", t, maxsplit=1, flags=re.I)
    if len(match) == 2 and len(match[0].split()) >= 3 and len(match[1].split()) >= 3:
        return [tidy(p) for p in match]
    return []


def is_incomplete(text):
    """True when every content word is generic: the user says what they want to do or know,
    but not which policy/product/topic it is about."""
    content = [w for w in re.findall(r"[a-z0-9][a-z0-9\-]*", text.lower()) if w not in STOPWORDS]
    return len(content) >= 1 and all(w in GENERIC_WORDS for w in content)


def detect(understanding, memory=None):
    """Returns (kind, parts) where kind is None when no clarification is needed before retrieval.
    (multiple_interpretations is checked after retrieval, see check_interpretations.)"""
    text = understanding["normalized_query"]
    if memory and memory.get("missing_context"):
        return "missing_context", []
    if understanding["query_type"] == "ambiguous":
        return "ambiguous", []
    parts = split_parts(text)
    if len(parts) >= 2:
        return "multi_part", parts
    if is_incomplete(text):
        return "incomplete", []
    return None, []


# ---------------------------------------------------------------- multi-part: together or ask?
def plan_parts(parts, domain=None):
    """Decide whether the parts of a multi-part question can be answered together.
    Together = at most MAX_PARTS_TOGETHER parts and every part's best match comes from the
    same document with a good score. Otherwise the user is asked which part(s) they want."""
    if len(parts) > MAX_PARTS_TOGETHER:
        return False, f"{len(parts)} parts is too many to answer at once"
    documents = set()
    for part in parts:
        hits = vector_store.search(part, top_k=1, domain=domain)
        if not hits or hits[0]["score"] < MIN_SCORE:
            return False, f'no clear match for "{part}"'
        documents.add(hits[0]["filename"])
    if len(documents) == 1:
        return True, f"all parts are answered by {documents.pop()}"
    return False, "the parts are about different documents: " + ", ".join(sorted(documents))


# ---------------------------------------------------------------- multiple interpretations (after retrieval)
def check_interpretations(understanding, retrieval, domain_selected):
    """If no knowledge base was selected and the best chunks come from different knowledge bases with
    almost the same score, the question can be read in more than one way -> ask which one."""
    chunks = retrieval.get("chunks", [])
    if domain_selected or len(chunks) < 2:
        return None
    best_per_domain = {}
    for chunk in chunks:
        best_per_domain.setdefault(chunk["domain"], chunk)
    if len(best_per_domain) < 2:
        return None
    first, second = sorted(best_per_domain.values(), key=lambda c: c["score"], reverse=True)[:2]
    if first["score"] - second["score"] >= CLOSE_SCORES:
        return None
    options, option_domains = [], {}
    for chunk in (first, second):
        label = f"{chunk.get('section') or topic_label(chunk['text'])} ({chunk['domain'].replace('_', ' ')})"
        options.append(label)
        option_domains[label] = chunk["domain"]
    return {"agent": AGENT, "status": "needs_clarification", "error": None, "kind": "multiple_interpretations",
            "original_query": understanding["query"], "refined_base": understanding["normalized_query"],
            "question": "I found matching information in more than one place. Which one do you mean?",
            "options": options, "option_domains": option_domains, "parts": [], "method": "rules",
            "reason": f"best matches {first['score']:.2f} vs {second['score']:.2f} in different knowledge bases"}


# ---------------------------------------------------------------- follow-up question
def topic_label(chunk_text):
    """A short label for a chunk, used as an answer option:
    a CSV row -> its first value ("T2 (Product Specifications)"),
    a document chunk -> its heading in CAPITALS ("Sick Leave")."""
    first_line = chunk_text.split("\n")[0]
    if " | " in first_line and ": " in first_line:
        table, row = first_line.split(": ", 1)
        value = row.split(" | ")[0].split(": ", 1)[-1]
        table = table.replace("TABLE", "").strip()
        return f"{value} ({table})" if table else value
    first_word = r"[A-Z][A-Z0-9&/'-]*(?![a-z])"
    next_word = r"[A-Z][A-Z0-9&/'-]+(?![a-z])"            # 2+ letters, so "A factory..." is not included
    for heading in re.findall(rf"\b{first_word}(?:[ ,]+{next_word})*", chunk_text):
        heading = re.sub(r"\s+\d+$", "", heading).strip(" ,")
        heading = re.sub(r"^\d+[.)]?\s*", "", heading)          # "10. SEPARATION" -> "SEPARATION"
        if sum(c.isalpha() for c in heading) >= 4 and heading != "TABLE":
            return " ".join(heading.title().split()[:4])        # keep labels short
    return " ".join(chunk_text.split()[:6])


def find_topics(text, domain=None, limit=4):
    """Topics in the knowledge base related to the query words (used as answer options)."""
    topics = []
    for hit in vector_store.search(text, top_k=8, domain=domain):
        label = hit.get("section") or topic_label(hit["text"])
        if label == "Table":
            label = topic_label(hit["text"].replace("TABLE", "", 1).strip())
        if label and label.lower() not in [t.lower() for t in topics]:
            topics.append(label)
        if len(topics) == limit:
            break
    return topics


TEMPLATES = {
    "ambiguous": '"{text}" could mean several things. Which of these are you asking about?',
    "incomplete": "Your question is missing some detail. Which policy, product or topic is it about?",
    "missing_context": ("I'm not sure what \"{pointer}\" refers to, because we haven't discussed anything "
                        "yet. Which policy, product or topic do you mean?"),
}


def ask(understanding, kind, parts, domain=None, reason=""):
    """Builds the targeted follow-up question for the user."""
    text = understanding["normalized_query"]
    result = {"agent": AGENT, "status": "needs_clarification", "error": None, "kind": kind,
              "original_query": understanding["query"], "refined_base": text, "question": "",
              "options": [], "option_domains": {}, "parts": parts, "method": "rules", "reason": reason}

    if kind == "multi_part":
        numbered = " ".join(f"({i}) {p}" for i, p in enumerate(parts, start=1))
        result["question"] = (f"Your question has {len(parts)} parts that need different sources: {numbered} "
                              "Should I answer all of them, or just one?")
        result["options"] = [ALL_PARTS] + parts
        return result

    # ambiguous / incomplete / missing_context: options are knowledge-base topics near the query
    try:
        topics = find_topics(text, domain)
    except Exception as error:
        topics = []
        result["error"] = f"Topic search failed: {error}"

    if topics and llm.is_available():
        try:
            reply = llm.chat(prompts.CLARIFY_SYSTEM,
                             prompts.CLARIFY_USER.format(query=text, kind=kind, topics="; ".join(topics)),
                             max_tokens=150)
            data = json.loads(re.search(r"\{.*\}", reply, re.S).group(0))
            if data.get("question") and data.get("options"):
                result.update(question=data["question"], options=[str(o) for o in data["options"]][:4],
                              method="llm")
                return result
        except Exception:
            pass   # fall back to the template below

    match = (re.search(r"\b(it|its|they|them|those|these|that one|this one|the same)\b", text.lower())
             or re.search(r"\w+", text))
    pointer = match.group(0) if match else "this"
    result["question"] = TEMPLATES[kind].format(text=text, pointer=pointer)
    result["options"] = topics
    return result


# ---------------------------------------------------------------- refinement after the user's reply
def refine(pending, reply):
    """Combines the original question (kept while waiting) with the user's reply.
    Returns a list of {"query": ..., "domain": ...} to answer (more than one for multi-part)."""
    reply = reply.strip()
    kind = pending["kind"]

    if kind == "multi_part":
        parts = pending["parts"]
        chosen = None
        if reply.lower() in (ALL_PARTS.lower(), "all", "both", "all of them", "answer both", "answer all"):
            chosen = parts
        else:
            for part in parts:
                if reply.lower() == part.lower():
                    chosen = [part]
            numbers = re.findall(r"\d+", reply)          # "2", "part 1"
            if not chosen and numbers and 1 <= int(numbers[0]) <= len(parts):
                chosen = [parts[int(numbers[0]) - 1]]
            if not chosen and re.search(r"\bfirst\b", reply, re.I):
                chosen = [parts[0]]
            if not chosen and re.search(r"\b(second|last)\b", reply, re.I):
                chosen = [parts[-1] if "last" in reply.lower() else parts[1]]
        return [{"query": q, "domain": None} for q in (chosen or [reply])]

    if kind == "multiple_interpretations":
        domain = pending["option_domains"].get(reply)
        if domain:      # the user picked one of the options
            topic = reply.rsplit(" (", 1)[0]
            return [{"query": f"{pending['refined_base'].rstrip('?')} ({topic})?", "domain": domain}]

    # ambiguous / incomplete / missing_context (or a typed reply): combine original + reply
    if llm.is_available():
        try:
            refined = llm.chat(prompts.REFINE_SYSTEM,
                               prompts.REFINE_USER.format(original=pending["original_query"],
                                                          asked=pending["question"], reply=reply),
                               max_tokens=80)
            return [{"query": refined.strip().strip('"'), "domain": None}]
        except llm.LLMError:
            pass
    original = pending["refined_base"].rstrip("?")
    if kind == "missing_context":
        pointer = r"\b(it|its|they|them|those|these|that one|this one|the same)\b"
        if re.search(pointer, original, re.I):
            return [{"query": re.sub(pointer, reply, original, count=1, flags=re.I) + "?", "domain": None}]
    if kind == "incomplete":
        return [{"query": f"{original} - {reply}?", "domain": None}]
    if re.match(rf"^{QUESTION_START}\b", reply, re.I) or reply.endswith("?"):
        return [{"query": reply, "domain": None}]          # the reply is already a full question
    return [{"query": f"What does the knowledge base say about {reply}?", "domain": None}]
