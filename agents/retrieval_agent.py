# M2.2 Retrieval Agent

import vector_store
from config import LEXICAL_WEIGHT, MIN_SCORE, RELATIVE_CUTOFF, TOP_K
from text_utils import overlap_ratio

AGENT = "retrieval"


def gather_hits(understanding, domain=None, top_k=TOP_K, target=None):
    """Semantic search; comparisons search each item too."""
    query = understanding["normalized_query"]
    if understanding["routing"]["path"] == "multi_search":
        hits = []
        for q in [query] + understanding["routing"]["sub_queries"]:
            hits += vector_store.search(q, top_k, domain, target)
        return hits
    return vector_store.search(query, top_k, domain, target)


def rank_value(hit, query, lexical_weight=LEXICAL_WEIGHT):
    """Cosine score plus a small bonus for query words found in the chunk."""
    return hit["score"] + lexical_weight * overlap_ratio(query, hit["text"])


def rank_and_filter(hits, query, multi, top_k=TOP_K, min_score=MIN_SCORE,
                    lexical_weight=LEXICAL_WEIGHT, relative_cutoff=RELATIVE_CUTOFF):
    """De-duplicate, rank and filter. Returns (kept, rejected, top_score)."""
    best = {}
    for hit in hits:
        if hit["chunk_id"] not in best or hit["score"] > best[hit["chunk_id"]]["score"]:
            best[hit["chunk_id"]] = hit

    ranked = sorted(best.values(), key=lambda h: rank_value(h, query, lexical_weight), reverse=True)
    if multi:
        ranked = ranked[:top_k + 2]   # a few extra so both compared items fit
    top_score = max((h["score"] for h in ranked), default=0.0)

    kept = [h for h in ranked if h["score"] >= min_score]
    if not multi:
        kept = [h for h in kept if h["score"] >= top_score - relative_cutoff]
    rejected = sorted((h for h in ranked if h["score"] < min_score), key=lambda h: h["score"], reverse=True)
    return kept, rejected, top_score


def retrieve(understanding, domain=None, top_k=TOP_K, min_score=MIN_SCORE):
    query = understanding["normalized_query"]
    multi = understanding["routing"]["path"] == "multi_search"

    try:
        hits = gather_hits(understanding, domain, top_k)
    except Exception as error:
        return {"agent": AGENT, "status": "error", "error": f"Search failed: {error}",
                "chunks": [], "filtered_out": 0, "rejected": [], "top_score": 0.0, "min_score": min_score}

    kept, rejected, top_score = rank_and_filter(hits, query, multi, top_k, min_score)
    chunks = [{
        "rank": i + 1,
        "chunk_id": h["chunk_id"],
        "chunk_index": h["chunk_index"],
        "filename": h["filename"],
        "domain": h["domain"],
        "page": h["page"],
        "section": h.get("section"),
        "score": h["score"],
        "text": h["text"],
    } for i, h in enumerate(kept)]

    return {
        "agent": AGENT,
        "status": "ok" if chunks else "no_results",
        "error": None,
        "chunks": chunks,
        "filtered_out": len({h["chunk_id"] for h in hits}) - len(kept),
        "rejected": [{"filename": h["filename"], "domain": h["domain"], "page": h["page"],
                      "section": h.get("section"), "chunk_id": h["chunk_id"], "score": h["score"],
                      "text": h["text"]} for h in rejected][:3],
        "top_score": top_score,
        "min_score": min_score,
    }
