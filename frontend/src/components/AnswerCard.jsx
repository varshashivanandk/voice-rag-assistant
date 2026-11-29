export default function AnswerCard({ result, id, tts, speakOptions, title, onCitationClick }) {
  const { understanding, confidence } = result;
  const speaking = tts.speakingId === id;

  const pieces = result.answer.split(/(\[\d+\])/g).map((piece, i) => {
    const match = piece.match(/^\[(\d+)\]$/);
    if (!match) return piece;
    return (
      <button key={i} className="cite" onClick={() => onCitationClick(Number(match[1]))}
              title="Show this source in the transparency panel">
        {piece}
      </button>
    );
  });

  return (
    <div className={`answer ${result.status}`}>
      {title && <p className="part-title">{title}: {result.query}</p>}

      <div className="badges">
        {understanding && (
          <span className="badge">
            Type: {understanding.query_type} ({Math.round(understanding.confidence * 100)}%)
          </span>
        )}
        <span className={`badge confidence ${confidence.level.toLowerCase()}`} title={confidence.reason}>
          Confidence: {confidence.level}
        </span>
        {tts.supported && (
          <span className="playback">
            {!speaking && <button className="link" onClick={() => tts.speak(result.answer, id, speakOptions)}>🔊 Read aloud</button>}
            {speaking && !tts.paused && <button className="link" onClick={tts.pause}>⏸ Pause</button>}
            {speaking && tts.paused && <button className="link" onClick={tts.resume}>▶ Resume</button>}
            {speaking && <button className="link" onClick={tts.stop}>■ Stop</button>}
          </span>
        )}
      </div>
      <div className="bar" title={confidence.reason}>
        <div style={{ width: `${Math.round(confidence.score * 100)}%` }} />
      </div>
      <p className={`text ${speaking ? "speaking" : ""}`}>{pieces}</p>
      {confidence.level === "Low" && (
        <p className="warning">Low confidence: the best matching source is only weakly related. Check the evidence.</p>
      )}

      {result.sources.length > 0 && (
        <div className="sources">
          <strong>Sources</strong>
          <ul>
            {result.sources.map((s) => (
              <li key={s.chunk_id}>
                <button className="cite" onClick={() => onCitationClick(s.number)}>[{s.number}]</button>{" "}
                {s.filename}
                {s.section ? ` · ${s.section}` : ""}
                {s.page ? `, page ${s.page}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.errors && result.errors.length > 0 && <p className="error">{result.errors.join(" ")}</p>}
    </div>
  );
}
