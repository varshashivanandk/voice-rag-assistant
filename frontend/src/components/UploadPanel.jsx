import { useRef, useState } from "react";
import { ApiError, deleteDocument, uploadFiles } from "../api";
import { domainName, plural } from "../format";
import Icon from "./Icon";
import TokenPrompt from "./TokenPrompt";

const ACCEPT = [".pdf", ".docx", ".txt", ".csv"];

export default function UploadPanel({ documents, domains, connection, onRetry, onUploaded, open, onClose, view, onView }) {
  const [domain, setDomain] = useState("general");
  const [files, setFiles] = useState([]);
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [locked, setLocked] = useState(false);
  const [removing, setRemoving] = useState(null);
  const inputRef = useRef(null);

  function choose(list) {
    setFiles([...list]);
    setMessages([]);
  }

  async function handleUpload() {
    if (files.length === 0) return;
    setBusy(true);
    setMessages([]);
    try {
      setMessages(await uploadFiles(files, domain));
      setFiles([]);
      if (inputRef.current) inputRef.current.value = "";
      await onUploaded();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setLocked(true);
      else setMessages([{ ok: false, filename: "Upload failed", error: "Check that the backend is running and the files total under 25 MB." }]);
    }
    setBusy(false);
  }

  async function remove(doc) {
    try {
      await deleteDocument(doc.id);
      setRemoving(null);
      await onUploaded();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setLocked(true);
      setRemoving(null);
    }
  }

  const groups = documents.reduce((all, d) => {
    (all[d.domain] ||= []).push(d);
    return all;
  }, {});
  const totalChunks = documents.reduce((sum, d) => sum + d.num_chunks, 0);

  return (
    <aside className={`library ${open ? "open" : ""}`}>
      <div className="brand">
        <span className="logo" aria-hidden="true"><i /><i /><i /><i /></span>
        <h1>Knowledge Assistant</h1>
        <button className="icon-button drawer-close" onClick={onClose} aria-label="Close library">
          <Icon name="close" />
        </button>
      </div>

      <nav className="views" aria-label="Views">
        <button className={view === "chat" ? "active" : ""} onClick={() => onView("chat")}>Assistant</button>
        <button className={view === "analytics" ? "active" : ""} onClick={() => onView("analytics")}>Analytics</button>
      </nav>

      <div className="library-scroll">
        <section>
          <h2>Add documents</h2>
          {locked && <TokenPrompt onSubmit={() => setLocked(false)} message="Adding or removing documents needs the admin token." />}
          <label className="field">
            Knowledge base
            <input list="domain-list" value={domain} onChange={(e) => setDomain(e.target.value)} />
          </label>
          <datalist id="domain-list">
            {domains.map((d) => <option key={d} value={d} />)}
          </datalist>

          <label
            className={`dropzone ${dragging ? "dragging" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); choose(e.dataTransfer.files); }}
          >
            <Icon name="upload" size={22} />
            <span>
              {files.length ? `${plural(files.length, "file")} selected` : "Drop files here or browse"}
            </span>
            <small>{files.length ? files.map((f) => f.name).join(", ") : "PDF, DOCX, TXT or CSV"}</small>
            <input ref={inputRef} className="visually-hidden" type="file" multiple accept={ACCEPT.join(",")}
                   onChange={(e) => choose(e.target.files)} />
          </label>
          <button className="button upload-button" onClick={handleUpload} disabled={busy || !files.length}>
            {busy ? "Uploading…" : "Upload"}
          </button>
          <div aria-live="polite">
            {messages.map((m, i) => (
              <p key={i} className={`upload-message ${m.ok ? "ok" : "failed"}`}>
                <strong>{m.filename}</strong>
                {m.ok ? `Uploaded, ${plural(m.num_chunks, "chunk")} indexed` : m.error}
              </p>
            ))}
          </div>
        </section>

        <section>
          <h2>Library</h2>
          {connection === "loading" && <p className="library-note">Loading documents…</p>}
          {connection === "online" && documents.length === 0 && (
            <p className="library-note">No documents yet. Upload one above to start asking questions.</p>
          )}
          {Object.keys(groups).sort().map((name) => (
            <details key={name} className="group" open>
              <summary>
                <span>{domainName(name)}</span>
                <small>{plural(groups[name].length, "file")}</small>
              </summary>
              <ul>
                {groups[name].map((d) => (
                  <li key={d.id}>
                    <Icon name="file" size={16} />
                    <span className="doc-name" title={d.filename}>{d.filename}</span>
                    <small title={plural(d.num_chunks, "chunk")}>{d.num_chunks}</small>
                    {removing === d.id ? (
                      <button className="text-button confirm" onClick={() => remove(d)}>Remove?</button>
                    ) : (
                      <button className="icon-button doc-remove" aria-label={`Remove ${d.filename}`} onClick={() => setRemoving(d.id)}>
                        <Icon name="close" size={14} />
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </section>
      </div>

      <div className={`connection ${connection}`}>
        <span className="dot" />
        {connection === "online" && `${plural(documents.length, "document")}, ${plural(totalChunks, "chunk")}`}
        {connection === "loading" && "Connecting…"}
        {connection === "offline" && (
          <>
            Backend not reachable
            <button className="text-button" onClick={onRetry}>Retry</button>
          </>
        )}
      </div>
    </aside>
  );
}
