import { useEffect, useRef, useState } from "react";
import { domainName, location, plural } from "../format";
import Confidence from "./Confidence";
import Icon from "./Icon";

export default function TransparencyPanel({ result, selection, open, onClose }) {
  const [openChunk, setOpenChunk] = useState(null);
  const refs = useRef({});
  const retrieval = result?.retrieval;
  const chunks = retrieval ? retrieval.chunks : [];
  const documents = [...new Set(chunks.map((c) => c.filename))];
  const highlight = selection?.citation ?? null;

  useEffect(() => {
    if (highlight == null) return;
    const chunk = chunks.find((c) => (c.citation ?? c.rank) === highlight);
    if (!chunk) return;
    setOpenChunk(chunk.chunk_id);
    const timer = setTimeout(
      () => refs.current[chunk.chunk_id]?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 80);
    return () => clearTimeout(timer);
  }, [selection?.tick]);

  const cited = chunks.filter((c) => c.cited).length;
  const showRejected = retrieval && (chunks.length === 0 || result.confidence.level === "Low")
    && retrieval.rejected?.length > 0;

  return (
    <aside className={`evidence ${open ? "open" : ""}`} aria-label="Evidence">
      <div className="evidence-head">
        <h2>Evidence</h2>
        <button className="icon-button drawer-close" onClick={onClose} aria-label="Close evidence">
          <Icon name="close" />
        </button>
      </div>

      <div className="evidence-scroll">
        {!result && <p className="note">Passages found for an answer appear here, with their relevance scores.</p>}
        {result && !retrieval && <p className="note">No search was run for this reply.</p>}

        {retrieval && (
          <>
            <p className="evidence-query">{result.query}</p>
            <p className="summary">
              {plural(chunks.length, "passage")} from {plural(documents.length, "document")}, {cited} cited
            </p>
            <Confidence confidence={result.confidence} />
            {result.confidence.reason && <p className="note">{result.confidence.reason}</p>}

            {chunks.length === 0 && (
              <p className="notice">No passage scored above {retrieval.min_score}, so no answer was generated.</p>
            )}

            {chunks.map((chunk) => {
              const number = chunk.citation ?? chunk.rank;
              const expanded = openChunk === chunk.chunk_id;
              return (
                <div key={chunk.chunk_id} ref={(el) => (refs.current[chunk.chunk_id] = el)}
                     className={`passage ${chunk.cited ? "cited" : ""} ${highlight === number ? "highlighted" : ""}`}>
                  <button className="passage-head" aria-expanded={expanded}
                          onClick={() => setOpenChunk(expanded ? null : chunk.chunk_id)}>
                    <b>{number}</b>
                    <span>
                      {chunk.filename}
                      {location(chunk) && <small>{location(chunk)}</small>}
                    </span>
                    <em>{chunk.cited ? "Cited" : "Not cited"}</em>
                  </button>
                  <p className={`excerpt ${expanded ? "open" : ""}`}>{chunk.text}</p>
                  <Score score={chunk.score} />
                  {expanded && <p className="note">Chunk {chunk.chunk_id} in {domainName(chunk.domain)}</p>}
                </div>
              );
            })}

            {showRejected && (
              <>
                <h3>Closest rejected matches</h3>
                {retrieval.rejected.map((r) => (
                  <div key={r.chunk_id} className="passage rejected">
                    <p className="passage-title">{r.filename}{r.section ? `, ${r.section}` : ""}</p>
                    <p className="excerpt">{r.text}</p>
                    <Score score={r.score} />
                  </div>
                ))}
              </>
            )}

            <details className="diagnostics">
              <summary>How this was retrieved</summary>
              <dl>
                <dt>Best score</dt><dd>{retrieval.top_score}</dd>
                <dt>Minimum score</dt><dd>{retrieval.min_score}</dd>
                <dt>Passages filtered out</dt><dd>{retrieval.filtered_out}</dd>
                {retrieval.domain_hint && (<><dt>Searched first in</dt><dd>{retrieval.domain_hint}</dd></>)}
              </dl>
              {result.trace?.length > 0 && (
                <ol className="trace">
                  {result.trace.map((step, i) => (
                    <li key={i}><span>{step.agent.replaceAll("_", " ")}</span><span>{step.ms} ms</span></li>
                  ))}
                </ol>
              )}
            </details>
          </>
        )}
      </div>
    </aside>
  );
}

function Score({ score }) {
  return (
    <div className="score">
      <span className="track"><i style={{ width: `${Math.max(0, Math.min(100, Math.round(score * 100)))}%` }} /></span>
      <span>Relevance {score.toFixed(3)}</span>
    </div>
  );
}
