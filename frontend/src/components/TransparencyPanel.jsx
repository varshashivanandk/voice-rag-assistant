import { useEffect, useRef, useState } from "react";



export default function TransparencyPanel({ result, highlight }) {
  const [open, setOpen] = useState(false);
  const [openChunk, setOpenChunk] = useState(null);
  const refs = useRef({});
  const retrieval = result.retrieval;
  const chunks = retrieval ? retrieval.chunks : [];
  const documents = [...new Set(chunks.map((c) => c.filename))];

  useEffect(() => {
    if (highlight == null) return;
    setOpen(true);
    const chunk = chunks.find((c) => (c.citation ?? c.rank) === highlight);
    if (chunk) {
      setOpenChunk(chunk.chunk_id);
      setTimeout(() => refs.current[chunk.chunk_id]?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 50);
    }
  }, [highlight]);

  if (!retrieval) {
    return (
      <aside className="transparency">
        <h3>Evidence</h3>
        <p className="hint">No search was run for this reply.</p>
      </aside>
    );
  }

  const cited = chunks.filter((c) => c.cited).length;
  return (
    <aside className="transparency">
      <button className="panel-toggle" onClick={() => setOpen(!open)}>
        {open ? "▾" : "▸"} Evidence: {chunks.length} chunk(s) from {documents.length} document(s)
        {cited ? ` · ${cited} cited` : ""} · confidence {result.confidence.level}
      </button>
      {open && (
        <div className="panel-body">
          <p className="meta">
            {retrieval.filtered_out} chunk(s) filtered out (score &lt; {retrieval.min_score}) · best score{" "}
            {retrieval.top_score}
            {retrieval.domain_hint ? ` · searched first in: ${retrieval.domain_hint}` : ""}
          </p>
          {result.confidence.reason && <p className="meta">Confidence: {result.confidence.reason}</p>}

          {documents.length > 0 && (
            <p className="meta"><strong>Source documents:</strong> {documents.join(", ")}</p>
          )}

          {chunks.map((chunk) => {
            const number = chunk.citation ?? chunk.rank;
            return (
              <div key={chunk.chunk_id} ref={(el) => (refs.current[chunk.chunk_id] = el)}
                   className={`source-chunk ${chunk.cited ? "cited" : ""} ${highlight === number ? "highlighted" : ""}`}>
                <div className="chunk-head" onClick={() => setOpenChunk(openChunk === chunk.chunk_id ? null : chunk.chunk_id)}>
                  <span className="citation">[{number}]</span>
                  <span className="file">
                    {chunk.filename}
                    {chunk.section ? ` · ${chunk.section}` : ""}
                    {chunk.page ? `, p.${chunk.page}` : ""}
                  </span>
                  {chunk.cited ? <span className="badge cited-badge">cited</span>
                               : <span className="badge">not cited</span>}
                </div>
                <ScoreBar score={chunk.score} />
                <p className="meta">chunk {chunk.chunk_id} · domain {chunk.domain}</p>
                <p className={`chunk-text ${openChunk === chunk.chunk_id ? "open" : ""}`}
                   onClick={() => setOpenChunk(openChunk === chunk.chunk_id ? null : chunk.chunk_id)}>
                  {chunk.text}
                </p>
              </div>
            );
          })}

          {chunks.length === 0 && (
            <p className="warning">No chunk scored above {retrieval.min_score}, so no answer was generated.</p>
          )}
          {(chunks.length === 0 || result.confidence.level === "Low") && retrieval.rejected?.length > 0 && (
            <>
              <p className="meta"><strong>Closest matches that were rejected (below {retrieval.min_score}):</strong></p>
              {retrieval.rejected.map((r) => (
                <div key={r.chunk_id} className="source-chunk rejected">
                  <div className="chunk-head">
                    <span className="file">{r.filename}{r.section ? ` · ${r.section}` : ""}</span>
                    <span className="badge">rejected</span>
                  </div>
                  <ScoreBar score={r.score} />
                  <p className="chunk-text">{r.text}</p>
                </div>
              ))}
            </>
          )}

          {result.trace && result.trace.length > 0 && (
            <p className="meta trace">
              Agents: {result.trace.map((step) => `${step.agent.replaceAll("_", " ")} (${step.ms} ms)`).join(" → ")}
            </p>
          )}
        </div>
      )}
    </aside>
  );
}

function ScoreBar({ score }) {
  return (
    <div className="score-row" title={`Relevance score ${score}`}>
      <div className="score-bar">
        <div style={{ width: `${Math.max(0, Math.round(score * 100))}%` }} />
      </div>
      <span>{score.toFixed(3)}</span>
    </div>
  );
}
