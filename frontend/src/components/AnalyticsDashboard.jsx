import { Fragment, useCallback, useEffect, useState } from "react";
import {
  ApiError, clearAnalytics, downloadExport, getOverview, getQueries, recheckGaps,
} from "../api";
import { domainName, plural } from "../format";
import TokenPrompt from "./TokenPrompt";

const PERIODS = [["24h", "Last 24 hours"], ["7d", "Last 7 days"], ["30d", "Last 30 days"], ["", "All time"]];
const TYPES = ["factual", "procedural", "comparative", "ambiguous", "multi_part"];
const STATUSES = [["answered", "Answered"], ["not_found", "Unanswered"], ["needs_clarification", "Clarification asked"], ["error", "Error"]];
const RESOLUTIONS = ["direct", "follow_up", "clarified", "multi_part", "clarification_requested"];
const LEVELS = ["High", "Medium", "Low"];
const PAGE = 15;

const label = (text = "") => text.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const percent = (value) => (value == null ? "n/a" : `${Math.round(value * 100)}%`);
const when = (iso) => (iso ? iso.replace("T", " ").slice(0, 16) : "");

export default function AnalyticsDashboard({ domains }) {
  const [filters, setFilters] = useState({ period: "7d" });
  const [data, setData] = useState(null);
  const [state, setState] = useState("loading"); // loading | ready | locked | error
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setState("loading");
    try {
      setData(await getOverview(filters));
      setState("ready");
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setState("locked");
      else { setError(e.message); setState("error"); }
    }
  }, [filters]);

  useEffect(() => { load(); }, [load]);

  const setFilter = (key, value) => setFilters((f) => ({ ...f, [key]: value || "" }));
  const active = Object.entries(filters).filter(([k, v]) => v && k !== "period");

  return (
    <main className="analytics">
      <header className="analytics-head">
        <div>
          <h2>Query analytics</h2>
          <p className="note">Usage, answer quality and knowledge gaps, from every question asked.</p>
        </div>
        <div className="analytics-actions">
          <button className="button quiet" onClick={load}>Refresh</button>
          <button className="button quiet" onClick={() => downloadExport(filters).catch((e) => setError(e.message))}>
            Export CSV
          </button>
        </div>
      </header>

      {state === "locked" && <TokenPrompt onSubmit={load} message="Analytics are restricted. Enter the admin token to continue." />}
      {state === "error" && <p className="alert" role="alert">{error || "Analytics could not be loaded."}</p>}

      {state !== "locked" && (
        <>
          <div className="filters" role="group" aria-label="Filters">
            <Select label="Period" value={filters.period} onChange={(v) => setFilter("period", v)} options={PERIODS} blank={false} />
            <Select label="Knowledge base" value={filters.domain} onChange={(v) => setFilter("domain", v)}
                    options={domains.map((d) => [d, domainName(d)])} />
            <Select label="Question type" value={filters.query_type} onChange={(v) => setFilter("query_type", v)}
                    options={TYPES.map((t) => [t, label(t)])} />
            <Select label="Status" value={filters.status} onChange={(v) => setFilter("status", v)} options={STATUSES} />
            <Select label="Confidence" value={filters.confidence} onChange={(v) => setFilter("confidence", v)}
                    options={LEVELS.map((l) => [l.toLowerCase(), l])} />
            <Select label="Resolution" value={filters.resolution} onChange={(v) => setFilter("resolution", v)}
                    options={RESOLUTIONS.map((r) => [r, label(r)])} />
            <Select label="Input" value={filters.input_mode} onChange={(v) => setFilter("input_mode", v)}
                    options={[["text", "Typed"], ["voice", "Voice"]]} />
            {active.length > 0 && (
              <button className="text-button" onClick={() => setFilters({ period: filters.period })}>Clear filters</button>
            )}
          </div>

          {state === "loading" && !data && <p className="note">Loading analytics…</p>}
          {data && (
            <div className={state === "loading" ? "dim" : ""}>
              <Overview data={data} />
              <Charts data={data} filters={filters} onPick={setFilter} />
              <Topics data={data} onPick={setFilter} />
              <Gaps data={data} filters={filters} />
              <QueryLog filters={filters} />
              <Voice voice={data.voice} />
              <Maintenance onCleared={load} />
            </div>
          )}
        </>
      )}
    </main>
  );
}

function Select({ label: text, value, onChange, options, blank = true }) {
  return (
    <label className="field">
      {text}
      <select value={value || ""} onChange={(e) => onChange(e.target.value)}>
        {blank && <option value="">All</option>}
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  );
}

function Overview({ data }) {
  const s = data.summary;
  const cards = [
    ["Questions", s.questions, `${plural(s.interactions, "interaction")}`],
    ["Resolution rate", percent(s.resolution_rate), `${s.answered} answered`],
    ["Unanswered", s.unanswered, "no sufficient evidence"],
    ["Low confidence", s.low_confidence, "answered with weak evidence"],
    ["Clarifications", percent(s.clarification_rate), "of interactions"],
    ["Average confidence", percent(s.avg_confidence), "answered questions"],
    ["Response time", `${Math.round(s.latency_ms.p50)} ms`, `p95 ${Math.round(s.latency_ms.p95)} ms`],
    ["Voice questions", percent(s.voice_share), "of interactions"],
  ];
  return (
    <section className="cards" aria-label="Summary">
      {cards.map(([name, value, note]) => (
        <div className="stat" key={name}>
          <span>{name}</span>
          <strong>{value}</strong>
          <small>{note}</small>
        </div>
      ))}
    </section>
  );
}

function Charts({ data, filters, onPick }) {
  const dist = data.summary.confidence_distribution;
  const levelRows = ["High", "Medium", "Low"].map((l) => ({ key: l, questions: dist[l] || 0 }));
  return (
    <div className="grid-2">
      <section className="panel">
        <h3>Questions over time</h3>
        <Trend points={data.trend} bucket={data.bucket} />
      </section>
      <section className="panel">
        <h3>Answer confidence</h3>
        <Bars rows={levelRows} tone={{ High: "good", Medium: "warn", Low: "bad" }}
              onPick={(k) => onPick("confidence", k.toLowerCase())} selected={filters.confidence} lower />
      </section>
      <section className="panel">
        <h3>By question type</h3>
        <Bars rows={data.by_type} format={label} onPick={(k) => onPick("query_type", k)} selected={filters.query_type} />
      </section>
      <section className="panel">
        <h3>By knowledge base</h3>
        <Bars rows={data.by_domain} format={domainName} flag="unanswered" onPick={(k) => onPick("domain", k)}
              selected={filters.domain} />
      </section>
      <section className="panel">
        <h3>How questions were resolved</h3>
        <Bars rows={data.by_resolution} format={label} onPick={(k) => onPick("resolution", k)} selected={filters.resolution} />
      </section>
    </div>
  );
}

function Bars({ rows, format = (k) => k, flag, onPick, selected, tone = {}, lower = false }) {
  const max = Math.max(1, ...rows.map((r) => r.questions));
  if (!rows.length || rows.every((r) => !r.questions)) return <p className="note">No data for these filters.</p>;
  return (
    <ul className="bars">
      {rows.map((r) => {
        const isSelected = selected && (lower ? selected === r.key.toLowerCase() : selected === r.key);
        return (
          <li key={r.key}>
            <button onClick={() => onPick?.(r.key)} aria-pressed={Boolean(isSelected)} className={isSelected ? "selected" : ""}>
              <span className="bar-label">{format(r.key)}</span>
              <span className="bar-track">
                <i className={tone[r.key] || ""} style={{ width: `${(r.questions / max) * 100}%` }} />
              </span>
              <b>{r.questions}</b>
              {flag && r[flag] > 0 && <small className="bar-flag">{r[flag]} unanswered</small>}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

function Trend({ points, bucket }) {
  if (!points.length) return <p className="note">No questions in this period.</p>;
  const w = 520, h = 160, pad = 24;
  const max = Math.max(1, ...points.map((p) => p.questions));
  const step = (w - pad * 2) / points.length;
  const bar = Math.min(34, step * 0.62);
  const text = (b) => (bucket === "hour" ? b.slice(11, 13) + ":00" : b.slice(5));
  const every = Math.ceil(points.length / 8);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" className="trend"
         aria-label={`Questions per ${bucket}: ${points.map((p) => `${p.bucket} ${p.questions}`).join(", ")}`}>
      <line x1={pad} x2={w - pad} y1={h - pad} y2={h - pad} className="axis" />
      {points.map((p, i) => {
        const x = pad + step * i + (step - bar) / 2;
        const total = ((h - pad * 2) * p.questions) / max;
        const miss = ((h - pad * 2) * (p.unanswered || 0)) / max;
        return (
          <g key={p.bucket}>
            <title>{`${p.bucket}: ${p.questions} questions, ${p.unanswered || 0} unanswered`}</title>
            <rect x={x} y={h - pad - total} width={bar} height={total} rx="3" className="bar-all" />
            {miss > 0 && <rect x={x} y={h - pad - miss} width={bar} height={miss} rx="3" className="bar-miss" />}
            {i % every === 0 && <text x={x + bar / 2} y={h - 8} textAnchor="middle">{text(p.bucket)}</text>}
          </g>
        );
      })}
    </svg>
  );
}

function Topics({ data, onPick }) {
  return (
    <div className="grid-2">
      <section className="panel">
        <h3>Common themes</h3>
        {data.themes.length === 0 ? <p className="note">No themes yet.</p> : (
          <ul className="rows">
            {data.themes.map((t) => (
              <li key={t.theme}>
                <button onClick={() => onPick("theme", t.theme)}>
                  <span>{t.theme}<small>{domainName(t.domain)}</small></span>
                  <b>{t.questions}</b>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="panel">
        <h3>Frequently asked questions</h3>
        {data.frequent.length === 0 ? <p className="note">No questions yet.</p> : (
          <ul className="rows">
            {data.frequent.map((q) => (
              <li key={q.question}>
                <div>
                  <span>{q.question}</span>
                  <small>{q.last_status === "answered" ? `Confidence ${percent(q.avg_confidence)}` : label(q.last_status)}</small>
                </div>
                <b>{q.count}×</b>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Gaps({ data, filters }) {
  const [rechecked, setRechecked] = useState(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const gaps = rechecked || data.gaps;

  useEffect(() => setRechecked(null), [data]);

  async function recheck() {
    setBusy(true);
    setFailure("");
    try { setRechecked(await recheckGaps(filters)); } catch (e) { setFailure(e.message); }
    setBusy(false);
  }

  return (
    <section className="panel wide">
      <div className="panel-head">
        <div>
          <h3>Knowledge gaps</h3>
          <p className="note">Topics asked about repeatedly that the knowledge base could not answer well.</p>
        </div>
        <button className="button quiet" onClick={recheck} disabled={busy || data.gaps.length === 0}>
          {busy ? "Checking…" : "Re-check against current documents"}
        </button>
      </div>
      {failure && <p className="alert">{failure}</p>}
      {gaps.length === 0 ? (
        <p className="note">No recurring gaps in this period.</p>
      ) : (
        <ul className="gaps">
          {gaps.map((g) => (
            <li key={g.key + g.label} className={g.covered_now ? "covered" : ""}>
              <div className="gap-top">
                <strong>{g.label}</strong>
                <span className={`badge ${g.priority.toLowerCase()}`}>{g.priority} priority</span>
                <span className="badge">{g.kind === "missing_coverage" ? "Missing coverage" : "Weak coverage"}</span>
                {g.covered_now === true && <span className="badge good">Now covered</span>}
                {g.covered_now === false && <span className="badge">Still open</span>}
              </div>
              <p className="note">
                Asked {g.count}× by {plural(g.sessions, "session")}, last on {when(g.last_seen)}.
                {g.avg_top_score != null && ` Best match averaged ${g.avg_top_score}.`}
              </p>
              <p>{g.recommendation}</p>
              {g.covered_now != null && (
                <p className="note">Current best match: {g.current_source || "none"} ({g.current_top_score})</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function QueryLog({ filters }) {
  const [flagged, setFlagged] = useState(true);
  const [page, setPage] = useState(0);
  const [result, setResult] = useState({ total: 0, items: [] });
  const [open, setOpen] = useState(null);
  const [text, setText] = useState("");

  const scope = { ...filters, q: text, flagged: flagged ? "1" : "" };
  const key = JSON.stringify(scope);
  useEffect(() => setPage(0), [key]);
  useEffect(() => {
    let live = true;
    getQueries(scope, PAGE, page * PAGE).then((r) => live && setResult(r)).catch(() => {});
    return () => { live = false; };
  }, [key, page]);

  const pages = Math.max(1, Math.ceil(result.total / PAGE));
  return (
    <section className="panel wide">
      <div className="panel-head">
        <h3>{flagged ? "Unanswered and low-confidence questions" : "All questions"}</h3>
        <div className="log-tools">
          <input aria-label="Search questions" placeholder="Search questions" value={text} onChange={(e) => setText(e.target.value)} />
          <label className="switch">
            <input type="checkbox" checked={flagged} onChange={(e) => setFlagged(e.target.checked)} /> Needs attention only
          </label>
        </div>
      </div>
      {result.items.length === 0 ? <p className="note">No questions match.</p> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>When</th><th>Question</th><th>Type</th><th>Knowledge base</th><th>Status</th><th>Confidence</th><th>Best score</th></tr></thead>
            <tbody>
              {result.items.map((r) => (
                <Fragment key={r.id}>
                  <tr onClick={() => setOpen(open === r.id ? null : r.id)} className="clickable">
                    <td>{when(r.created_at)}</td>
                    <td>{r.resolved_query}</td>
                    <td>{label(r.query_type || "")}</td>
                    <td>{r.domain ? domainName(r.domain) : "none"}</td>
                    <td><span className={`badge ${r.flag_reason || r.status}`}>{r.flag_reason ? label(r.flag_reason) : label(r.status)}</span></td>
                    <td>{r.confidence_level}</td>
                    <td>{r.top_score ?? ""}</td>
                  </tr>
                  {open === r.id && (
                    <tr className="detail">
                      <td colSpan="7">
                        <p className="note">{label(r.resolution)}, {r.latency_ms} ms, {plural(r.chunks_kept, "passage")} kept{r.input_mode === "voice" ? ", asked by voice" : ""}.</p>
                        {r.sources.length === 0 ? <p className="note">No related passages were found.</p> : (
                          <ul>
                            {r.sources.map((s, i) => (
                              <li key={i}><b>{label(s.role)}</b> {s.filename}{s.section ? `, ${s.section}` : ""} <small>score {s.score}</small></li>
                            ))}
                          </ul>
                        )}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="pager">
        <span className="note">{plural(result.total, "question")}</span>
        <button className="text-button" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
        <span className="note">Page {page + 1} of {pages}</span>
        <button className="text-button" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </section>
  );
}

function Voice({ voice }) {
  return (
    <section className="panel wide">
      <h3>Voice reliability</h3>
      {voice.total === 0 ? <p className="note">No voice sessions recorded yet.</p> : (
        <ul className="voice-stats">
          <li><span>Voice attempts</span><strong>{voice.total}</strong></li>
          <li><span>Recognised cleanly</span><strong>{percent(voice.success_rate)}</strong></li>
          <li><span>Average recognition confidence</span><strong>{percent(voice.avg_confidence)}</strong></li>
          {Object.entries(voice.errors).map(([code, n]) => <li key={code}><span>{label(code.replaceAll("-", "_"))}</span><strong>{n}</strong></li>)}
        </ul>
      )}
    </section>
  );
}

function Maintenance({ onCleared }) {
  const [confirm, setConfirm] = useState(false);
  async function clear() {
    await clearAnalytics().catch(() => {});
    setConfirm(false);
    onCleared();
  }
  return (
    <div className="maintenance">
      {confirm ? (
        <>
          <span className="note">Delete all recorded analytics? This cannot be undone.</span>
          <button className="button danger" onClick={clear}>Delete analytics</button>
          <button className="button quiet" onClick={() => setConfirm(false)}>Cancel</button>
        </>
      ) : <button className="text-button" onClick={() => setConfirm(true)}>Reset analytics data</button>}
    </div>
  );
}
