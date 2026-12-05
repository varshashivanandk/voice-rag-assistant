import { useState } from "react";

const KIND_LABELS = {
  ambiguous: "This question is unclear",
  incomplete: "A detail is missing",
  missing_context: "Some context is missing",
  multiple_interpretations: "This could mean more than one thing",
  multi_part: "This is a multi-part question",
};

export default function ClarificationCard({ result, canReply, onReply }) {
  const [reply, setReply] = useState("");
  const clarification = result.clarification || {};

  return (
    <div className="clarification">
      <h3>{KIND_LABELS[clarification.kind] || "I need a little more detail"}</h3>
      <p className="answer-text">{result.answer}</p>
      {clarification.reason && <p className="note">Why I’m asking: {clarification.reason}</p>}

      {canReply && (
        <>
          <div className="options">
            {(clarification.options || []).map((option) => (
              <button key={option} onClick={() => onReply(option)}>{option}</button>
            ))}
          </div>
          <div className="reply">
            <input
              aria-label="Your answer"
              placeholder="Or type your answer"
              value={reply}
              onChange={(e) => setReply(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && onReply(reply)}
            />
            <button className="button" onClick={() => onReply(reply)} disabled={!reply.trim()}>Reply</button>
          </div>
        </>
      )}
    </div>
  );
}
