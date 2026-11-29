import { useState } from "react";

const KIND_LABELS = {
  ambiguous: "Needs clarification: unclear question",
  incomplete: "Needs clarification: missing detail",
  missing_context: "Needs clarification: missing context",
  multiple_interpretations: "Needs clarification: more than one meaning",
  multi_part: "Multi-part question",
};


export default function ClarificationCard({ result, canReply, onReply }) {
  const [reply, setReply] = useState("");
  const clarification = result.clarification || {};

  return (
    <div className="answer needs_clarification">
      <div className="badges">
        <span className="badge confidence medium">{KIND_LABELS[clarification.kind] || "Needs clarification"}</span>
      </div>
      <p className="text">{result.answer}</p>
      {clarification.reason && <p className="meta">Why: {clarification.reason}</p>}

      {canReply ? (
        <>
          <div className="options">
            {(clarification.options || []).map((option) => (
              <button key={option} className="option" onClick={() => onReply(option)}>
                {option}
              </button>
            ))}
          </div>
          <div className="row">
            <input
              className="question"
              placeholder="Or type your answer"
              value={reply}
              onChange={(e) => setReply(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && onReply(reply)}
            />
            <button onClick={() => onReply(reply)}>Reply</button>
          </div>
        </>
      ) : (
        <p className="hint">Answered below.</p>
      )}
    </div>
  );
}
