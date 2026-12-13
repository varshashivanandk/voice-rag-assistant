# Query analytics and knowledge gaps (separate SQLite file)

import csv
import io
import logging
import sqlite3
import threading
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

import config
from text_utils import content_terms, jaccard

log = logging.getLogger(__name__)

DB_PATH = config.ANALYTICS_DB_PATH
_write_lock = threading.Lock()

GROUPABLE = {"domain", "query_type", "status", "resolution", "confidence_level", "input_mode",
             "theme", "clarification_kind", "flag_reason"}
FILTER_COLUMNS = ("domain", "query_type", "status", "resolution", "input_mode", "clarification_kind",
                  "flag_reason")
PERIODS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}

SCHEMA = """
CREATE TABLE IF NOT EXISTS queries (
    id                        TEXT PRIMARY KEY,
    turn_id                   TEXT NOT NULL,
    session_id                TEXT,
    created_at                TEXT NOT NULL,
    query                     TEXT NOT NULL,
    resolved_query            TEXT NOT NULL,
    terms                     TEXT NOT NULL,
    theme                     TEXT,
    query_type                TEXT,
    classification_confidence REAL,
    routing_path              TEXT,
    selected_domain           TEXT,
    domain                    TEXT,
    status                    TEXT NOT NULL,
    resolution                TEXT NOT NULL,
    confidence_level          TEXT,
    confidence_score          REAL,
    top_score                 REAL,
    chunks_kept               INTEGER,
    filtered_out              INTEGER,
    clarification_kind        TEXT,
    is_follow_up              INTEGER DEFAULT 0,
    input_mode                TEXT DEFAULT 'text',
    latency_ms                REAL,
    flag_reason               TEXT,
    error                     TEXT
);
CREATE TABLE IF NOT EXISTS query_sources (
    query_id  TEXT NOT NULL REFERENCES queries(id) ON DELETE CASCADE,
    role      TEXT NOT NULL,
    doc_id    TEXT,
    filename  TEXT,
    domain    TEXT,
    section   TEXT,
    page      INTEGER,
    chunk_id  TEXT,
    score     REAL
);
CREATE TABLE IF NOT EXISTS voice_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    event      TEXT NOT NULL,
    error_code TEXT,
    lang       TEXT,
    confidence REAL
);
CREATE INDEX IF NOT EXISTS idx_queries_created ON queries(created_at);
CREATE INDEX IF NOT EXISTS idx_queries_status ON queries(status);
CREATE INDEX IF NOT EXISTS idx_queries_domain ON queries(domain);
CREATE INDEX IF NOT EXISTS idx_sources_query ON query_sources(query_id);
"""


# Connection and setup
def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def select(sql, params=()):
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


# Recording
def flag_reason(status, level):
    if status == "not_found":
        return "unanswered"
    if status == "error":
        return "error"
    if status == "answered" and level == "Low":
        return "low_confidence"
    return None


def resolution_of(final, part_count):
    clarification = final.get("clarification") or {}
    if final.get("status") == "needs_clarification":
        return "clarification_requested"
    if clarification.get("status") == "resolved":
        return "clarified"
    if part_count > 1 or clarification.get("status") == "resolved_together":
        return "multi_part"
    if (final.get("memory") or {}).get("is_follow_up"):
        return "follow_up"
    return "direct"


def row_domain(item, retrieval, selected_domain):
    chunks = retrieval.get("chunks") or []
    for chunk in chunks:
        if chunk.get("cited"):
            return chunk["domain"]
    if chunks:
        return chunks[0]["domain"]
    rejected = retrieval.get("rejected") or []
    if rejected:
        return rejected[0].get("domain")
    return selected_domain or None


def build_row(item, final, turn_id, resolution, input_mode, selected_domain, latency_ms, multi):
    retrieval = item.get("retrieval") or {}
    understanding = item.get("understanding") or {}
    confidence = item.get("confidence") or {}
    memory = final.get("memory") or {}
    clarification = final.get("clarification") or {}

    if multi:
        resolved = item.get("query") or final["query"]
    else:
        resolved = memory.get("resolved_query") or final["query"]

    terms = sorted(set(content_terms(resolved)))
    sections = [s.get("section") for s in item.get("sources", []) if s.get("section")]
    status = item.get("status") or final["status"]
    level = confidence.get("level", "None")

    return {
        "id": uuid.uuid4().hex[:12],
        "turn_id": turn_id,
        "session_id": final.get("session_id"),
        "created_at": now_iso(),
        "query": item.get("query") or final["query"],
        "resolved_query": resolved,
        "terms": " ".join(terms),
        "theme": sections[0] if sections else " ".join(terms[:3]),
        "query_type": item.get("query_type") or understanding.get("query_type"),
        "classification_confidence": understanding.get("confidence"),
        "routing_path": (understanding.get("routing") or {}).get("path"),
        "selected_domain": selected_domain,
        "domain": row_domain(item, retrieval, selected_domain),
        "status": status,
        "resolution": resolution,
        "confidence_level": level,
        "confidence_score": confidence.get("score"),
        "top_score": retrieval.get("top_score") if retrieval else None,
        "chunks_kept": len(retrieval.get("chunks") or []),
        "filtered_out": retrieval.get("filtered_out", 0),
        "clarification_kind": clarification.get("kind") if status == "needs_clarification" else None,
        "is_follow_up": 1 if memory.get("is_follow_up") else 0,
        "input_mode": input_mode,
        "latency_ms": latency_ms,
        "flag_reason": flag_reason(status, level),
        "error": "; ".join(item.get("errors") or []) or None,
    }


def source_rows(query_id, retrieval):
    rows = []
    for chunk in retrieval.get("chunks") or []:
        rows.append((chunk, "cited" if chunk.get("cited") else "retrieved"))
    for chunk in retrieval.get("rejected") or []:
        rows.append((chunk, "rejected"))
    return [{"query_id": query_id, "role": role, "doc_id": str(c["chunk_id"]).split("_")[0],
             "filename": c.get("filename"), "domain": c.get("domain"), "section": c.get("section"),
             "page": c.get("page"), "chunk_id": c.get("chunk_id"), "score": c.get("score")}
            for c, role in rows]


def record_turn(final, input_mode="text", selected_domain=None, latency_ms=None):
    """Store one turn (a row per resolved question). Never raises."""
    try:
        items = final.get("parts") or [final]
        multi = len(items) > 1
        turn_id = uuid.uuid4().hex[:12]
        resolution = resolution_of(final, len(items))
        ids = []
        with _write_lock, get_connection() as conn:
            for item in items:
                row = build_row(item, final, turn_id, resolution, input_mode or "text", selected_domain,
                                latency_ms, multi)
                conn.execute(f"INSERT INTO queries ({', '.join(row)}) VALUES ({', '.join(':' + k for k in row)})", row)
                for source in source_rows(row["id"], item.get("retrieval") or {}):
                    conn.execute(f"INSERT INTO query_sources ({', '.join(source)}) "
                                 f"VALUES ({', '.join(':' + k for k in source)})", source)
                ids.append(row["id"])
        return {"turn_id": turn_id, "ids": ids}
    except Exception:
        log.exception("Could not record analytics for the query")
        return None


def record_voice_event(event, error_code=None, lang=None, confidence=None):
    with _write_lock, get_connection() as conn:
        conn.execute("INSERT INTO voice_events (created_at, event, error_code, lang, confidence) "
                     "VALUES (?, ?, ?, ?, ?)", (now_iso(), event, error_code, lang, confidence))


# Filtering
def build_where(filters):
    filters = filters or {}
    clauses, params = [], []
    for column in FILTER_COLUMNS:
        if filters.get(column):
            clauses.append(f"{column} = ?")
            params.append(filters[column])
    if filters.get("confidence"):
        clauses.append("confidence_level = ?")
        params.append(str(filters["confidence"]).capitalize())
    if filters.get("theme"):
        clauses.append("theme = ?")
        params.append(filters["theme"])
    if filters.get("q"):
        clauses.append("(query LIKE ? OR resolved_query LIKE ?)")
        params += [f"%{filters['q']}%"] * 2
    if filters.get("flagged"):
        clauses.append("flag_reason IN ('unanswered', 'low_confidence')")
    period = PERIODS.get(filters.get("period"))
    if period:
        clauses.append("created_at >= ?")
        params.append((datetime.now(timezone.utc) - period).strftime("%Y-%m-%dT%H:%M:%S"))
    if filters.get("date_from"):
        clauses.append("created_at >= ?")
        params.append(filters["date_from"])
    if filters.get("date_to"):
        end = datetime.strptime(filters["date_to"][:10], "%Y-%m-%d") + timedelta(days=1)
        clauses.append("created_at < ?")
        params.append(end.strftime("%Y-%m-%d"))
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def percentile(values, p):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(p / 100 * (len(ordered) - 1))))
    return round(ordered[index], 1)


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None


# Reports
def summary(filters=None):
    where, params = build_where(filters)
    rows = select(f"SELECT turn_id, status, resolution, confidence_level, confidence_score, top_score, "
                  f"latency_ms, is_follow_up, input_mode, flag_reason FROM queries{where}", params)
    count = Counter(r["status"] for r in rows)
    turns = {}
    for r in rows:
        turns.setdefault(r["turn_id"], r)
    clarifying = sum(1 for r in turns.values() if r["status"] == "needs_clarification")
    resolvable = count["answered"] + count["not_found"] + count["error"]
    latencies = [r["latency_ms"] for r in turns.values() if r["latency_ms"] is not None]
    answered = [r for r in rows if r["status"] == "answered"]
    return {
        "interactions": len(turns),
        "questions": len(rows),
        "answered": count["answered"],
        "unanswered": count["not_found"],
        "errors": count["error"],
        "clarifications": clarifying,
        "low_confidence": sum(1 for r in rows if r["flag_reason"] == "low_confidence"),
        "resolution_rate": round(count["answered"] / resolvable, 3) if resolvable else None,
        "clarification_rate": round(clarifying / len(turns), 3) if turns else None,
        "follow_up_rate": round(sum(r["is_follow_up"] for r in rows) / len(rows), 3) if rows else None,
        "voice_share": round(sum(1 for r in turns.values() if r["input_mode"] == "voice") / len(turns), 3) if turns else None,
        "avg_confidence": mean(r["confidence_score"] for r in answered),
        "avg_top_score": mean(r["top_score"] for r in rows),
        "confidence_distribution": {level: sum(1 for r in answered if r["confidence_level"] == level)
                                    for level in ("High", "Medium", "Low")},
        "latency_ms": {"avg": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
                       "p50": percentile(latencies, 50), "p95": percentile(latencies, 95)},
    }


def grouped(by, filters=None):
    if by not in GROUPABLE:
        raise ValueError(f"Cannot group by {by}")
    where, params = build_where(filters)
    return select(
        f"SELECT COALESCE(NULLIF({by}, ''), 'unknown') AS key, COUNT(*) AS questions, "
        f"ROUND(AVG(CASE WHEN status = 'answered' THEN confidence_score END), 3) AS avg_confidence, "
        f"SUM(status = 'not_found') AS unanswered, SUM(flag_reason = 'low_confidence') AS low_confidence "
        f"FROM queries{where} GROUP BY key ORDER BY questions DESC, key", params)


def trend(filters=None, bucket="day"):
    width = 13 if bucket == "hour" else 10
    where, params = build_where(filters)
    return select(
        f"SELECT substr(created_at, 1, {width}) AS bucket, COUNT(*) AS questions, "
        f"SUM(status = 'answered') AS answered, SUM(status = 'not_found') AS unanswered, "
        f"ROUND(AVG(CASE WHEN status = 'answered' THEN confidence_score END), 3) AS avg_confidence "
        f"FROM queries{where} GROUP BY bucket ORDER BY bucket", params)


def themes(filters=None, limit=10):
    where, params = build_where(filters)
    clause = (where + " AND " if where else " WHERE ") + "theme IS NOT NULL AND theme != '' AND status != 'needs_clarification'"
    return select(
        f"SELECT theme, COUNT(*) AS questions, SUM(status = 'not_found') AS unanswered, "
        f"ROUND(AVG(CASE WHEN status = 'answered' THEN confidence_score END), 3) AS avg_confidence, "
        f"COALESCE(NULLIF(MAX(domain), ''), 'unknown') AS domain "
        f"FROM queries{clause} GROUP BY theme ORDER BY questions DESC, theme LIMIT ?", params + [limit])


def frequent_questions(filters=None, limit=10):
    where, params = build_where(filters)
    clause = (where + " AND " if where else " WHERE ") + "status != 'needs_clarification' AND terms != ''"
    rows = select(f"SELECT terms, resolved_query, status, confidence_score, domain, created_at "
                  f"FROM queries{clause} ORDER BY created_at", params)
    groups = {}
    for r in rows:
        groups.setdefault(r["terms"], []).append(r)
    result = []
    for members in groups.values():
        latest = members[-1]
        result.append({"question": latest["resolved_query"], "count": len(members), "domain": latest["domain"],
                       "last_status": latest["status"], "last_asked": latest["created_at"],
                       "avg_confidence": mean(m["confidence_score"] for m in members if m["status"] == "answered")})
    result.sort(key=lambda g: (-g["count"], g["question"]))
    return result[:limit]


def attach_sources(rows):
    if not rows:
        return rows
    marks = ",".join("?" * len(rows))
    sources = select(f"SELECT * FROM query_sources WHERE query_id IN ({marks}) ORDER BY score DESC",
                     [r["id"] for r in rows])
    by_query = {}
    for s in sources:
        by_query.setdefault(s.pop("query_id"), []).append(s)
    for r in rows:
        r["sources"] = by_query.get(r["id"], [])
    return rows


def list_queries(filters=None, limit=50, offset=0):
    where, params = build_where(filters)
    total = select(f"SELECT COUNT(*) AS n FROM queries{where}", params)[0]["n"]
    items = select(f"SELECT * FROM queries{where} ORDER BY created_at DESC, id LIMIT ? OFFSET ?",
                   params + [limit, offset])
    return {"total": total, "items": attach_sources(items)}


def get_query(query_id):
    rows = attach_sources(select("SELECT * FROM queries WHERE id = ?", (query_id,)))
    return rows[0] if rows else None


# Knowledge gaps
def cluster_flagged(rows, similarity):
    clusters = []
    for row in rows:
        terms = row["terms"].split()
        if not terms:
            continue
        for cluster in clusters:
            if any(jaccard(terms, member) >= similarity for member in cluster["member_terms"]):
                cluster["rows"].append(row)
                cluster["member_terms"].append(terms)
                break
        else:
            clusters.append({"rows": [row], "member_terms": [terms]})
    return clusters


def closest_source(ids):
    if not ids:
        return None
    marks = ",".join("?" * len(ids))
    rows = select(f"SELECT filename, domain, section, score FROM query_sources WHERE query_id IN ({marks}) "
                  f"AND score IS NOT NULL ORDER BY score DESC LIMIT 1", ids)
    return rows[0] if rows else None


def describe_cluster(cluster):
    rows = cluster["rows"]
    n = len(rows)
    term_counts = Counter(t for terms in cluster["member_terms"] for t in set(terms))
    key_terms = [t for t, c in term_counts.most_common() if c >= max(1, n / 2)][:5] or cluster["member_terms"][0][:5]
    label = sorted(Counter(r["resolved_query"] for r in rows).items(), key=lambda kv: (-kv[1], len(kv[0])))[0][0]
    unanswered = sum(1 for r in rows if r["flag_reason"] == "unanswered")
    low = n - unanswered
    top_scores = [r["top_score"] for r in rows if r["top_score"] is not None]
    nearest = closest_source([r["id"] for r in rows])
    advice = f"Add or expand documentation covering: {', '.join(key_terms[:4])}."
    if nearest and nearest["filename"]:
        advice += f" Closest existing content: {nearest['filename']}."
    return {
        "key": "-".join(sorted(key_terms))[:60],
        "label": label,
        "key_terms": key_terms,
        "count": n,
        "sessions": len({r["session_id"] for r in rows}),
        "unanswered": unanswered,
        "low_confidence": low,
        "kind": "missing_coverage" if unanswered >= low else "weak_coverage",
        "priority": "High" if n >= 5 else "Medium" if n >= 3 else "Low",
        "avg_top_score": mean(top_scores),
        "first_seen": min(r["created_at"] for r in rows),
        "last_seen": max(r["created_at"] for r in rows),
        "domains": sorted({r["domain"] for r in rows if r["domain"]}),
        "sample_queries": sorted({r["resolved_query"] for r in rows})[:3],
        "closest_source": nearest,
        "recommendation": advice,
    }


def gaps(filters=None, min_queries=None, similarity=None):
    """Recurring unanswered or low-confidence questions about the same topic."""
    filters = dict(filters or {}, flagged=True)
    where, params = build_where(filters)
    rows = select(f"SELECT id, session_id, created_at, resolved_query, terms, flag_reason, top_score, domain "
                  f"FROM queries{where} ORDER BY created_at", params)
    clusters = cluster_flagged(rows, similarity or config.GAP_SIMILARITY)
    minimum = min_queries or config.GAP_MIN_QUERIES
    result = [describe_cluster(c) for c in clusters if len(c["rows"]) >= minimum]
    result.sort(key=lambda g: (-g["count"], g["avg_top_score"] or 0, g["label"]))
    return result


RECHECK_MARGIN = 0.10


def recheck_gaps(search, filters=None, min_score=None):
    """Search again for each gap to see if new documents cover it."""
    threshold = config.MIN_SCORE if min_score is None else min_score
    result = []
    for gap in gaps(filters):
        hits = search(gap["label"], top_k=1, domain=None)
        top = hits[0] if hits else None
        score = top["score"] if top else 0.0
        source = top["filename"] if top else None
        baseline = gap["avg_top_score"] or 0.0
        # Covered only when the best match is above threshold and is new or clearly stronger
        previous = (gap["closest_source"] or {}).get("filename")
        improved = source != previous or score >= baseline + RECHECK_MARGIN
        result.append({**gap, "covered_now": score >= threshold and improved, "current_top_score": score,
                       "current_source": source})
    return result


# Voice
def voice_summary(filters=None):
    where, params = build_where({"period": (filters or {}).get("period")})
    rows = select(f"SELECT event, error_code, confidence, lang FROM voice_events{where}", params)
    events = Counter(r["event"] for r in rows)
    total = len(rows)
    return {
        "total": total,
        "success_rate": round(events["success"] / total, 3) if total else None,
        "events": dict(events),
        "errors": dict(Counter(r["error_code"] for r in rows if r["error_code"])),
        "avg_confidence": mean(r["confidence"] for r in rows if r["event"] in ("success", "low_confidence")),
    }


# Export and reset
EXPORT_COLUMNS = ["created_at", "session_id", "query", "resolved_query", "query_type", "domain", "status",
                  "resolution", "confidence_level", "confidence_score", "top_score", "chunks_kept",
                  "clarification_kind", "input_mode", "latency_ms", "flag_reason"]


def export_csv(filters=None):
    where, params = build_where(filters)
    rows = select(f"SELECT {', '.join(EXPORT_COLUMNS)} FROM queries{where} ORDER BY created_at", params)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def clear():
    with _write_lock, get_connection() as conn:
        conn.execute("DELETE FROM query_sources")
        conn.execute("DELETE FROM queries")
        conn.execute("DELETE FROM voice_events")


create_tables()
