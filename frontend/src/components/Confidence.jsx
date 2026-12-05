const FILLED = { High: 3, Medium: 2, Low: 1, None: 0 };

export default function Confidence({ confidence }) {
  const filled = FILLED[confidence.level] ?? 0;
  return (
    <span className={`confidence ${confidence.level.toLowerCase()}`}
          title={`${confidence.reason} Score ${Math.round(confidence.score * 100)}%`}>
      <span className="meter" aria-hidden="true">
        {[1, 2, 3].map((n) => <i key={n} className={n <= filled ? "on" : ""} />)}
      </span>
      {confidence.level === "None" ? "No confidence" : `${confidence.level} confidence`}
    </span>
  );
}
