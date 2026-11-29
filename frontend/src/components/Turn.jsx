import { useState } from "react";
import AnswerCard from "./AnswerCard";
import ClarificationCard from "./ClarificationCard";
import TransparencyPanel from "./TransparencyPanel";

export default function Turn({ turn, canReply, onReply, tts, speakOptions }) {
  const { result } = turn;
  const memory = result.memory;
  const clarification = result.clarification;

  let reply;
  if (result.status === "needs_clarification") {
    reply = <ClarificationCard result={result} canReply={canReply} onReply={onReply} />;
  } else if (result.parts && result.parts.length > 0) {
    reply = result.parts.map((part, i) => (
      <AnswerWithTransparency key={i} result={part} id={`${turn.id}-${i}`} tts={tts}
                              speakOptions={speakOptions} title={`Part ${i + 1}`} />
    ));
  } else {
    reply = <AnswerWithTransparency result={result} id={turn.id} tts={tts} speakOptions={speakOptions} />;
  }

  return (
    <div className="turn">
      <p className="user-message">{result.query}</p>
      {memory && memory.is_follow_up && (
        <p className="understood">
          Understood as: “{memory.resolved_query}” (using {memory.used_turns.length} earlier turn
          {memory.used_turns.length === 1 ? "" : "s"})
        </p>
      )}
      {clarification && clarification.status === "resolved" && (
        <p className="understood">
          Clarified as: {clarification.refined_queries.map((q) => `“${q}”`).join(" and ")}
        </p>
      )}
      {clarification && clarification.status === "resolved_together" && (
        <p className="understood">Multi-part question answered together: {clarification.reason}.</p>
      )}
      {reply}
    </div>
  );
}


function AnswerWithTransparency({ result, id, tts, speakOptions, title }) {
  const [highlight, setHighlight] = useState(null);
  return (
    <div className="answer-row">
      <AnswerCard result={result} id={id} tts={tts} speakOptions={speakOptions} title={title}
                  onCitationClick={setHighlight} />
      <TransparencyPanel result={result} highlight={highlight} />
    </div>
  );
}
