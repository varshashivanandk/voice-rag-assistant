import { useEffect } from "react";
import { domainName, plural } from "../format";
import Icon from "./Icon";

const when = (time) => new Date(time).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export default function HistoryPanel({ conversations, activeId, onOpen, onDelete, onClear, onClose }) {
  useEffect(() => {
    const close = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);

  return (
    <>
      <div className="history-scrim" onClick={onClose} />
      <section className="history-pop" aria-label="Conversation history">
        <header>
          <h3>History</h3>
          {conversations.length > 0 && <button className="text-button" onClick={onClear}>Clear all</button>}
        </header>
        {conversations.length === 0 ? (
          <p className="note">Your conversations will appear here.</p>
        ) : (
          <ul>
            {conversations.map((c) => (
              <li key={c.id} className={c.id === activeId ? "current" : ""}>
                <button className="history-item" onClick={() => onOpen(c)}>
                  <strong>{c.title}</strong>
                  <small>
                    {plural(c.turns.length, "question")} · {c.domain ? domainName(c.domain) : "All knowledge bases"} · {when(c.updated)}
                  </small>
                </button>
                <button className="icon-button" aria-label={`Delete ${c.title}`} onClick={() => onDelete(c.id)}>
                  <Icon name="close" size={14} />
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="note">Saved in this browser only.</p>
      </section>
    </>
  );
}
