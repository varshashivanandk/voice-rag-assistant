# M3.2 Conversation Memory Agent
#
# 1. Stores each session's conversation: questions, rewritten questions, answers, clarification
#    replies, the documents the answer used, and the topics/entities that were discussed.
# 2. Detects follow-up questions ("what about casual leave?", "how do I apply for it?").
# 3. Selects only the RELEVANT earlier turns (by shared topics/words, plus the most recent turn),
#    limited to MAX_CONTEXT_TURNS turns and MAX_CONTEXT_CHARS characters, so no irrelevant or
#    excessive history is passed to the LLM.
# 4. Rewrites a follow-up into a standalone question for Query Understanding and Retrieval,
#    gives Retrieval a domain hint, and gives Response Generation a short conversation summary.
# 5. Detects follow-ups whose context is missing (no earlier conversation to refer to).
#
# Memory is separate from the knowledge base: it lives only in the server's memory (never in
# ChromaDB or SQLite). Sessions expire after SESSION_TTL_MINUTES of inactivity, at most MAX_SESSIONS
# are kept, and a session is cleared when the user starts a new conversation.

import re
import threading
import time

from agents import llm, prompts
from config import MAX_SESSIONS, SESSION_TTL_MINUTES

AGENT = "conversation_memory"
MAX_TURNS = 10            # turns stored per session
MAX_CONTEXT_TURNS = 3     # turns passed to the LLM
MAX_CONTEXT_CHARS = 1200  # characters of history passed to the LLM
ANSWER_CHARS = 250        # each stored answer is shortened to this for the LLM

FOLLOW_UP_START = r"^(and|also|then|so|but|what about|how about|what if|same for|and what about)\b"
REFERENCE_WORDS = r"\b(it|its|that|they|them|those|these|this(?! (year|month|week)))\b"
# words that clearly point to something said before (used to detect missing context)
POINTING_WORDS = r"\b(it|its|they|them|those|these|that one|this one|the same)\b"
STOPWORDS = {"a", "an", "the", "is", "are", "of", "to", "in", "on", "for", "and", "or", "do", "does",
             "i", "my", "me", "we", "you", "what", "how", "when", "where", "which", "who", "can", "with",
             "about", "it", "its", "this", "that", "they", "them", "there", "get", "many", "much", "long",
             "tell", "more", "please", "also", "then", "so", "but", "if", "same", "be", "any", "should"}

_sessions = {}            # session_id -> {"turns": [...], "pending": None or dict}
_lock = threading.Lock()


def _evict():
    """Drop sessions idle for longer than the TTL, and the oldest ones beyond MAX_SESSIONS."""
    cutoff = time.time() - SESSION_TTL_MINUTES * 60
    for key in [k for k, v in _sessions.items() if v["used"] < cutoff]:
        del _sessions[key]
    for key in sorted(_sessions, key=lambda k: _sessions[k]["used"])[:max(0, len(_sessions) - MAX_SESSIONS + 1)]:
        del _sessions[key]


def _session(session_id):
    if session_id not in _sessions:
        _evict()
        _sessions[session_id] = {"turns": [], "pending": None, "used": time.time()}
    _sessions[session_id]["used"] = time.time()
    return _sessions[session_id]


def words(text):
    return {w for w in re.findall(r"[a-z0-9][a-z0-9\-]+", (text or "").lower()) if w not in STOPWORDS}


def extract_topics(text, sources_sections=()):
    """Topics/entities of a turn: section headings of the cited chunks, and model names / codes
    such as "T2 Pro", "AirPure P5", "E3"."""
    topics = [s for s in sources_sections if s]
    for entity in re.findall(r"\b(?:[A-Z][a-zA-Z]*\s)?[A-Z]+\d+[A-Za-z]*(?:\s(?:Pro|Lite))?\b", text or ""):
        topics.append(entity.strip())
    unique = []
    for t in topics:
        if t.lower() not in [u.lower() for u in unique]:
            unique.append(t)
    return unique[:6]


# ---------------------------------------------------------------- history
def get_history(session_id):
    with _lock:
        return [dict(t) for t in _session(session_id)["turns"]]


def save_turn(session_id, query, resolved_query, answer, status, query_type,
              documents=(), domain=None, topics=(), clarification_reply=None):
    with _lock:
        turns = _session(session_id)["turns"]
        turns.append({"query": query, "resolved_query": resolved_query, "answer": answer,
                      "status": status, "query_type": query_type,
                      "documents": list(documents), "domain": domain, "topics": list(topics),
                      "clarification_reply": clarification_reply})
        del turns[:-MAX_TURNS]       # keep only the last MAX_TURNS


def restore(session_id, turns):
    """Rebuild a session from client-held history. Does nothing if the session already has turns."""
    with _lock:
        session = _session(session_id)
        if session["turns"] or not isinstance(turns, list):
            return 0
        valid = [t for t in turns if isinstance(t, dict) and str(t.get("query", "")).strip()]
        for t in valid[-MAX_TURNS:]:
            text = lambda key, limit: str(t.get(key) or "")[:limit]
            session["turns"].append({
                "query": text("query", 1000), "resolved_query": text("resolved_query", 1000) or text("query", 1000),
                "answer": text("answer", 1500), "status": text("status", 30), "query_type": text("query_type", 30),
                "documents": [str(d)[:200] for d in (t.get("documents") or [])[:8]],
                "domain": text("domain", 60) or None,
                "topics": [str(x)[:100] for x in (t.get("topics") or [])[:6]],
                "clarification_reply": text("clarification_reply", 1000) or None})
        return len(session["turns"])


def clear(session_id):
    with _lock:
        _sessions.pop(session_id, None)


# ---------------------------------------------------------------- pending clarification
def set_pending(session_id, clarification):
    with _lock:
        _session(session_id)["pending"] = clarification


def pop_pending(session_id):
    with _lock:
        session = _session(session_id)
        pending, session["pending"] = session["pending"], None
        return pending


# ---------------------------------------------------------------- relevance selection
def is_follow_up(query, history):
    """A query is a follow-up if there is history and it starts like a follow-up
    ("and ...", "what about ...") or refers back to something ("it", "that", "they")."""
    if not history:
        return False
    return refers_back(query)


def refers_back(query):
    lower = query.lower().strip()
    return bool(re.search(FOLLOW_UP_START, lower) or re.search(REFERENCE_WORDS, lower))


def select_relevant(history, query):
    """Pick the earlier turns that matter for this query:
    - the most recent turn (follow-ups usually refer to it)
    - plus older turns that share words or topics with the query
    at most MAX_CONTEXT_TURNS turns, in conversation order."""
    if not history:
        return []
    query_words = words(query)
    scored = []
    for i, turn in enumerate(history[:-1]):
        overlap = len(query_words & (words(turn["resolved_query"]) | words(" ".join(turn.get("topics", [])))))
        if overlap:
            scored.append((overlap, i))
    best = sorted(scored, reverse=True)[:MAX_CONTEXT_TURNS - 1]
    chosen = sorted({i for _, i in best} | {len(history) - 1})
    return [history[i] for i in chosen]


def format_history(turns):
    """History text for the LLM, limited to MAX_CONTEXT_CHARS."""
    lines = []
    for turn in turns:
        answer = re.sub(r"\s+", " ", turn.get("answer") or "")[:ANSWER_CHARS]
        line = f"User: {turn['resolved_query']}\nAssistant: {answer}"
        if turn.get("topics"):
            line += f"\n(Topics: {', '.join(turn['topics'])})"
        lines.append(line)
    text = "\n".join(lines)
    return text[-MAX_CONTEXT_CHARS:]


# ---------------------------------------------------------------- follow-up resolution
def rewrite(history, query):
    """Rewrite `query` as a standalone question using `history`. Returns (question, method)."""
    if llm.is_available():
        try:
            rewritten = llm.chat(prompts.REWRITE_SYSTEM,
                                 prompts.REWRITE_USER.format(history=format_history(history), query=query),
                                 max_tokens=80)
            return rewritten.strip().strip('"'), "llm"
        except llm.LLMError:
            pass
    # Fallback rule: attach what the previous turn was about (its topics, or its question)
    previous = history[-1]
    context = ", ".join(previous.get("topics", [])[:2]) or previous["resolved_query"]
    context = re.sub(r"\s*\(about:.*\)", "", context).rstrip("?")
    return f"{query.rstrip('?')} (about: {context})?", "rule"


def resolve(session_id, query):
    """Main function of the agent: returns the standalone question to use for this turn,
    plus the context passed on to the other agents."""
    history = get_history(session_id)
    result = {"agent": AGENT, "status": "ok", "error": None, "session_id": session_id,
              "query": query, "resolved_query": query, "is_follow_up": False,
              "missing_context": False, "method": "none", "history_turns": len(history),
              "used_turns": [], "domain_hint": None, "context_for_response": ""}

    if not history:
        # A question that refers back ("how do I apply for it?") but there is nothing to refer to
        if re.search(POINTING_WORDS, query.lower()):
            result["missing_context"] = True
        return result

    if not is_follow_up(query, history):
        return result      # a new, self-contained question (this also covers switching topic/domain)

    relevant = select_relevant(history, query)
    result["is_follow_up"] = True
    result["used_turns"] = [t["resolved_query"] for t in relevant]
    result["resolved_query"], result["method"] = rewrite(relevant, query)
    result["domain_hint"] = relevant[-1].get("domain")          # search the same knowledge base first
    result["context_for_response"] = format_history(relevant)
    return result
