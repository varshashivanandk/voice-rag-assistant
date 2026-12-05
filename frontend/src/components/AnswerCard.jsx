import { location } from "../format";
import Confidence from "./Confidence";
import Icon from "./Icon";

export default function AnswerCard({ result, id, tts, speakOptions, title, selected, onEvidence }) {
  const { understanding, confidence } = result;
  const speaking = tts.speakingId === id;

  const pieces = result.answer.split(/(\[\d+\])/g).map((piece, i) => {
    const match = piece.match(/^\[(\d+)\]$/);
    if (!match) return piece;
    return (
      <button key={i} className="cite" onClick={() => onEvidence(Number(match[1]))}
              aria-label={`Show source ${match[1]}`} title="Show this source">
        {match[1]}
      </button>
    );
  });

  return (
    <div className={`answer ${result.status} ${selected ? "selected" : ""}`}>
      {title && <h3 className="part-title">{title}</h3>}
      <p className={`answer-text ${speaking ? "speaking" : ""}`}><span>{pieces}</span></p>

      {confidence.level === "Low" && (
        <p className="notice">Low confidence. The best matching source is only weakly related, so check the evidence.</p>
      )}
      {result.errors?.length > 0 && <p className="alert">{result.errors.join(" ")}</p>}

      {result.sources.length > 0 && (
        <ol className="sources" aria-label="Sources">
          {result.sources.map((s) => (
            <li key={s.chunk_id}>
              <button onClick={() => onEvidence(s.number)}>
                <b>{s.number}</b>
                <span>
                  {s.filename}
                  {location(s) && <small>{location(s)}</small>}
                </span>
              </button>
            </li>
          ))}
        </ol>
      )}

      <div className="answer-footer">
        <Confidence confidence={confidence} />
        {understanding && (
          <span className="query-type" title={`Classification confidence ${Math.round(understanding.confidence * 100)}%`}>
            {understanding.query_type.replace("_", " ")} question ({Math.round(understanding.confidence * 100)}%)
          </span>
        )}
        <span className="answer-actions">
          {tts.supported && !speaking && (
            <button className="text-button" onClick={() => tts.speak(result.answer, id, speakOptions)}>
              <Icon name="speaker" size={15} /> Read aloud
            </button>
          )}
          {speaking && (
            <>
              <button className="text-button" onClick={tts.paused ? tts.resume : tts.pause}>
                <Icon name={tts.paused ? "play" : "pause"} size={14} /> {tts.paused ? "Resume" : "Pause"}
              </button>
              <button className="text-button" onClick={tts.stop}><Icon name="stop" size={14} /> Stop</button>
            </>
          )}
          <button className="text-button" onClick={() => onEvidence(null)}>
            <Icon name="search" size={15} /> Evidence
          </button>
        </span>
      </div>
    </div>
  );
}
