# Milestone 4 optimisation study
#   python evaluate_optimization.py
# Writes evaluation/milestone4_optimization.md and .json

import json
import os
import shutil
import statistics
import time

BASE = os.path.dirname(os.path.abspath(__file__))
os.environ["RAG_DATA_DIR"] = os.path.join(BASE, "data_eval_opt")
shutil.rmtree(os.environ["RAG_DATA_DIR"], ignore_errors=True)

import config                                                 # noqa: E402
import vector_store                                           # noqa: E402
from agents import llm, prompts                               # noqa: E402
from agents.orchestrator import handle_query                  # noqa: E402
from agents.query_understanding import understand            # noqa: E402
from agents.retrieval_agent import gather_hits, rank_and_filter   # noqa: E402
from ingestion import file_to_chunks                          # noqa: E402

DOMAINS = ("hr_policy", "smart_home_support", "banking_support")
TOP_K = config.TOP_K
BASELINE = {"size": 800, "overlap": 120, "min_score": 0.45, "lexical": 0.0, "cutoff": 9.0}
FINAL = {"size": config.CHUNK_SIZE, "overlap": config.CHUNK_OVERLAP, "min_score": config.MIN_SCORE,
         "lexical": config.LEXICAL_WEIGHT, "cutoff": config.RELATIVE_CUTOFF}

MILESTONE3_ANSWER_SYSTEM = f"""You are a knowledge base assistant. Answer the user's question using ONLY the
numbered context passages provided. Rules:
1. Use only facts that appear in the context. Do not use outside knowledge and do not guess.
2. After every sentence that uses a passage, cite it with its number in square brackets, e.g. [1] or [1][3].
3. If the context does not contain enough information to answer, reply with exactly: {prompts.NOT_FOUND_TOKEN}
4. If the context answers only part of the question, answer that part and say clearly what is missing.
5. Keep the answer clear and easy to read. Do not mention "the context" or "the passages"."""


def pct(a, b):
    return round(100 * a / b, 1) if b else 0.0


def load_queries():
    data = json.load(open("evaluation/test_queries.json")) + json.load(open("evaluation/e2e_queries.json"))["banking_queries"]
    for item in data:
        item["understanding"] = understand(item["question"])
    return data


def build_collection(size, overlap):
    name = f"opt_{size}_{overlap}"
    collection = vector_store.client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})
    if collection.count():
        return collection
    n = 0
    for domain in DOMAINS:
        for filename in sorted(os.listdir(os.path.join("sample_docs", domain))):
            with open(os.path.join("sample_docs", domain, filename), "rb") as f:
                chunks = file_to_chunks(filename, f.read(), size, overlap)
            n += 1
            vector_store.add_chunks(f"d{n:02d}", filename, domain, chunks, target=collection)
    return collection


_cache = {}


def hits_for(size, overlap, queries):
    key = (size, overlap)
    if key not in _cache:
        collection = build_collection(size, overlap)
        out, times = [], []
        for item in queries:
            start = time.perf_counter()
            out.append(gather_hits(item["understanding"], None, TOP_K, collection))
            times.append((time.perf_counter() - start) * 1000)
        _cache[key] = (out, statistics.mean(times), collection.count())
    return _cache[key]


def score_config(params, queries):
    hits_list, search_ms, chunk_count = hits_for(params["size"], params["overlap"], queries)
    answerable = hit_n = top1 = unavailable_n = rejected = 0
    reciprocal, kept_total = 0.0, 0
    for item, hits in zip(queries, hits_list):
        multi = item["understanding"]["routing"]["path"] == "multi_search"
        kept, _, _ = rank_and_filter(hits, item["understanding"]["normalized_query"], multi, TOP_K,
                                     params["min_score"], params["lexical"], params["cutoff"])
        if item["type"] == "unavailable":
            unavailable_n += 1
            rejected += not kept
            continue
        answerable += 1
        kept_total += len(kept)
        matches = [i for i, h in enumerate(kept)
                   if any(h["filename"] == e["file"] and e["text"].lower() in h["text"].lower() for e in item["expected"])]
        hit_n += bool(matches)
        top1 += bool(matches) and matches[0] == 0
        reciprocal += 1 / (matches[0] + 1) if matches else 0
    return {"chunks_indexed": chunk_count, "hit_rate": pct(hit_n, answerable), "top1": pct(top1, answerable),
            "mrr": round(reciprocal / answerable, 3), "unavailable_rejected": pct(rejected, unavailable_n),
            "kept_per_question": round(kept_total / answerable, 2), "search_ms": round(search_ms, 1)}


def row(label, r):
    return (f"| {label} | {r['chunks_indexed']} | {r['hit_rate']}% | {r['top1']}% | {r['mrr']} | "
            f"{r['unavailable_rejected']}% | {r['kept_per_question']} | {r['search_ms']} |")


HEADER = ["| Setting | Chunks | Hit rate | Top-1 | MRR | Unavailable refused | Kept per question | Search ms |",
          "|---|---|---|---|---|---|---|---|"]


def calibration(queries):
    hits_list, _, _ = hits_for(FINAL["size"], FINAL["overlap"], queries)
    buckets = {"below 0.45": [0, 0], "0.45 to 0.55": [0, 0], "0.55 to 0.65": [0, 0], "0.65 and above": [0, 0]}
    for item, hits in zip(queries, hits_list):
        if item["type"] == "unavailable" or not hits:
            continue
        top = max(h["score"] for h in hits)
        key = ("below 0.45" if top < 0.45 else "0.45 to 0.55" if top < 0.55
               else "0.55 to 0.65" if top < 0.65 else "0.65 and above")
        kept, _, _ = rank_and_filter(hits, item["understanding"]["normalized_query"],
                                     item["understanding"]["routing"]["path"] == "multi_search", TOP_K, 0.0,
                                     FINAL["lexical"], FINAL["cutoff"])
        ok = any(h["filename"] == e["file"] and e["text"].lower() in h["text"].lower() for h in kept for e in item["expected"])
        buckets[key][0] += ok
        buckets[key][1] += 1
    return buckets


def prompt_comparison(lines, summary):
    lines += ["## 5. Answer prompt: before and after", ""]
    if not llm.is_available():
        lines += ["Skipped: GROQ_API_KEY is not set. Add it to .env and run this script again.", ""]
        return
    checks = json.load(open("evaluation/e2e_queries.json"))["answer_checks"]
    from app import ingest_file
    for d in DOMAINS:
        for name in sorted(os.listdir(os.path.join("sample_docs", d))):
            with open(os.path.join("sample_docs", d, name), "rb") as f:
                ingest_file(name, f.read(), d)
    results, original = {}, prompts.ANSWER_SYSTEM
    for label, system in (("Milestone 3 prompt", MILESTONE3_ANSWER_SYSTEM), ("Final prompt", prompts.ANSWER_SYSTEM)):
        prompts.ANSWER_SYSTEM = system
        passed = cited = words = 0
        times = []
        for c in checks:
            r = handle_query(c["question"], session_id=f"p-{label}")
            plain = r["answer"].lower().replace(",", "").replace("\u202f", " ").replace("\u00a0", " ")
            ok = (r["status"] == c["status"] and all(any(o.lower() in plain for o in w.split("|")) for w in c["must_contain"])
                  and (c["file"] is None or any(s["filename"] == c["file"] for s in r["sources"])))
            passed += ok
            cited += bool(r["sources"]) if r["status"] == "answered" else 0
            words += len(r["answer"].split())
            times.append(r["latency_ms"])
        results[label] = {"passed": pct(passed, len(checks)), "avg_words": round(words / len(checks), 1),
                          "avg_latency_ms": round(statistics.mean(times), 1)}
    prompts.ANSWER_SYSTEM = original
    lines += ["| Prompt | Correct and grounded | Average words | Average latency (ms) |", "|---|---|---|---|"]
    lines += [f"| {k} | {v['passed']}% | {v['avg_words']} | {v['avg_latency_ms']} |" for k, v in results.items()]
    lines.append("")
    summary["prompts"] = results


def main():
    queries = load_queries()
    summary, lines = {}, ["# Milestone 4 Optimisation Results", "",
                          f"{len(queries)} labelled questions over three domains, searched without a domain filter. "
                          "Hit rate counts answerable questions whose expected passage is kept; unavailable questions "
                          "should keep nothing.", ""]

    before, after = score_config(BASELINE, queries), score_config(FINAL, queries)
    summary["baseline"], summary["final"] = before, after
    lines += ["## 1. Baseline and final configuration", ""] + HEADER + [row("Milestone 3 baseline", before), row("Final", after), "",
              f"Baseline: {BASELINE}. Final: {FINAL}.", ""]

    lines += ["## 2. Chunk size and overlap", ""] + HEADER
    grid = []
    for size in (400, 600, 800, 1200):
        for overlap in (60, 120, 200):
            r = score_config({**FINAL, "size": size, "overlap": overlap}, queries)
            grid.append(((size, overlap), r))
            lines.append(row(f"size {size}, overlap {overlap}", r))
    summary["chunk_grid"] = {f"{k[0]}/{k[1]}": v for k, v in grid}
    best = max(grid, key=lambda kv: (kv[1]["hit_rate"] + kv[1]["unavailable_rejected"], kv[1]["mrr"]))
    lines += ["", f"Best combination in this sweep: size {best[0][0]}, overlap {best[0][1]}.", ""]

    for title, key, values in (("3a. Similarity threshold", "min_score", (0.35, 0.40, 0.45, 0.50, 0.55)),
                               ("3b. Lexical re-ranking weight", "lexical", (0.0, 0.05, 0.10, 0.20)),
                               ("3c. Relative cutoff (0 to 9; 9 = off)", "cutoff", (9.0, 0.40, 0.30, 0.20, 0.15))):
        lines += [f"## {title}", ""] + HEADER
        for v in values:
            lines.append(row(f"{key} = {v}", score_config({**FINAL, key: v}, queries)))
        lines.append("")

    lines += ["## 4. Confidence calibration", "", "| Best score | Questions | Expected passage kept |", "|---|---|---|"]
    cal = calibration(queries)
    lines += [f"| {k} | {n} | {pct(ok, n)}% |" for k, (ok, n) in cal.items()]
    lines += ["", f"Confidence levels: High at {config.HIGH_CONFIDENCE} and above, Medium at {config.MEDIUM_CONFIDENCE} and above, Low below.", ""]
    summary["calibration"] = {k: pct(ok, n) for k, (ok, n) in cal.items()}

    prompt_comparison(lines, summary)
    with open("evaluation/milestone4_optimization.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open("evaluation/milestone4_optimization.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({"baseline": before, "final": after}, indent=2))
    print("Full report: evaluation/milestone4_optimization.md")


if __name__ == "__main__":
    main()
