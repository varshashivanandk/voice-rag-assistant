import AnswerCard from "./AnswerCard";
import ClarificationCard from "./ClarificationCard";
import { plural } from "../format";

// The answers inside one turn: none for a follow-up question, several for a multi-part question.
export function answersOf(turn) {
  const { result } = turn;
  if (result.status === "needs_clarification") return [];
  if (result.parts?.length) return result.parts.map((part, i) => ({ id: `${turn.id}-${i}`, result: part }));
  return [{ id: turn.id, result }];
}

export default function Turn({ turn, canReply, onReply, tts, speakOptions, shownId, onEvidence }) {
  const { result } = turn;
  const { memory, clarification } = result;
  const answers = answersOf(turn);

  return (
    <article className="turn">
      <p className="user-message">{result.query}</p>
      {memory?.is_follow_up && (
        <p className="understood">
          Understood as “{memory.resolved_query}”, using {plural(memory.used_turns.length, "earlier turn")}
        </p>
      )}
      {clarification?.status === "resolved" && (
        <p className="understood">
          Clarified as {clarification.refined_queries.map((q) => `“${q}”`).join(" and ")}
        </p>
      )}
      {clarification?.status === "resolved_together" && (
        <p className="understood">Multi-part question answered together: {clarification.reason}.</p>
      )}

      {result.status === "needs_clarification" ? (
        <>
          <ClarificationCard result={result} canReply={canReply} onReply={onReply} />
          {turn.stale && <p className="note">This conversation was restored, so please ask the question again.</p>}
        </>
      ) : (
        answers.map((answer, i) => (
          <AnswerCard
            key={answer.id}
            id={answer.id}
            result={answer.result}
            title={answers.length > 1 ? `Part ${i + 1}: ${answer.result.query}` : null}
            tts={tts}
            speakOptions={speakOptions}
            selected={shownId === answer.id}
            onEvidence={(citation) => onEvidence(answer.id, citation)}
          />
        ))
      )}
      {result.suggestions?.length > 0 && (
        <p className="notice suggestions">
          Closest topics in the knowledge base: {result.suggestions.map((x) => `${x.label} (${x.filename})`).join("; ")}.
        </p>
      )}
    </article>
  );
}
