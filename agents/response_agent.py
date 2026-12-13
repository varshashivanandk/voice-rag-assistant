import re

from agents import llm, prompts
from config import HIGH_CONFIDENCE, MEDIUM_CONFIDENCE, MIN_GROUNDED_RATIO

AGENT = "response_generation"
NOT_FOUND_MESSAGE = ("Sorry, I couldn't find enough information in the knowledge base to answer this. "
                     "Try rephrasing the question or upload a document that covers it.")


def grounded_ratio(answer):
    """Share of the answer's sentences that carry a citation."""
    units = [u for u in re.split(r"(?<=[.!?])\s+|\n", answer) if len(u.split()) >= 4]
    if not units:
        return 1.0
    return sum(1 for u in units if re.search(r"\[\d+\]", u)) / len(units)


def confidence_indicator(chunks, cited_numbers, grounded=1.0):
    if not chunks:
        return {"level": "None", "score": 0.0, "reason": "No relevant information found."}
    top = max(c["score"] for c in chunks)
    supporting = len(cited_numbers) or 1
    score = round(min(1.0, top + 0.03 * (supporting - 1)), 3)
    if top >= HIGH_CONFIDENCE:
        level = "High"
    elif top >= MEDIUM_CONFIDENCE:
        level = "Medium"
    else:
        level = "Low"
    reason = f"Best match score {top:.2f}; answer supported by {supporting} source(s)."
    if grounded < MIN_GROUNDED_RATIO:
        level = {"High": "Medium", "Medium": "Low"}.get(level, level)
        reason += f" Only {round(grounded * 100)}% of the answer is cited."
    return {"level": level, "score": score, "reason": reason}


def build_context(chunks):
    parts = []
    for i, c in enumerate(chunks, start=1):
        where = c["filename"] + (f", page {c['page']}" if c["page"] else "")
        parts.append(f"[{i}] ({where})\n{c['text']}")
    return "\n\n".join(parts)


def not_found(reason):
    return {"agent": AGENT, "status": "not_found", "error": None, "answer": NOT_FOUND_MESSAGE,
            "sources": [], "confidence": {"level": "None", "score": 0.0, "reason": reason}}


def generate(understanding, retrieval, conversation=""):
    chunks = retrieval["chunks"]
    if not chunks:
        return not_found("No chunk scored above the relevance threshold.")

    query_type = understanding["query_type"]
    user_prompt = prompts.ANSWER_USER.format(
        query_type=query_type,
        instruction=prompts.TYPE_INSTRUCTIONS.get(query_type, prompts.TYPE_INSTRUCTIONS["factual"]),
        context=build_context(chunks),
        query=understanding["normalized_query"],
        conversation=prompts.CONVERSATION_BLOCK.format(history=conversation) if conversation else "",
    )

    try:
        answer = llm.chat(prompts.ANSWER_SYSTEM, user_prompt)
    except llm.LLMError as error:
        return {"agent": AGENT, "status": "error", "error": str(error),
                "answer": "The answer could not be generated. The most relevant sources are listed below.",
                "sources": [source(i, c) for i, c in enumerate(chunks, start=1)],
                "confidence": confidence_indicator(chunks, [])}

    answer = re.sub(r"[【\[]\s*(\d+)\s*[】\]]", r"[\1]", answer)
    answer = answer.replace("\u202f", " ").replace("\u00a0", " ")

    if prompts.NOT_FOUND_TOKEN in answer:
        return not_found("The retrieved passages do not contain the answer.")

    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 1 <= int(n) <= len(chunks)})
    sources = [source(n, chunks[n - 1]) for n in cited]

    return {"agent": AGENT, "status": "answered", "error": None, "answer": answer,
            "sources": sources,
            "confidence": confidence_indicator(chunks, cited, grounded_ratio(answer))}


def source(number, chunk):
    return {"number": number, "filename": chunk["filename"], "page": chunk["page"],
            "section": chunk.get("section"),
            "chunk_id": chunk["chunk_id"], "score": chunk["score"]}
