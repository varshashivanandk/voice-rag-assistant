import { useEffect, useRef, useState } from "react";
import { askQuestion, clearSession } from "../api";
import { LANGUAGES, useSpeechRecognition, useSpeechSynthesis } from "../hooks/useSpeech";
import Turn from "./Turn";

function newSessionId() {
  return Math.random().toString(36).slice(2, 12);
}

export default function ChatPanel({ domains }) {
  const [question, setQuestion] = useState("");
  const [domain, setDomain] = useState("");
  const [turns, setTurns] = useState([]);
  const [busy, setBusy] = useState(false);
  const [sessionId, setSessionId] = useState(newSessionId);
  const [heard, setHeard] = useState(null);

  const [lang, setLang] = useState("en-IN");
  const [voiceName, setVoiceName] = useState("");
  const [rate, setRate] = useState(1);
  const [autoRead, setAutoRead] = useState(true);
  const [autoSend, setAutoSend] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const bottomRef = useRef(null);

  const tts = useSpeechSynthesis();
  const mic = useSpeechRecognition((text, confidence) => {
    setQuestion(text);
    setHeard({ text, confidence });
    if (autoSend && confidence >= 0.6) send(text);
  }, lang);
  const speakOptions = { lang, voiceName, rate };
  const matchingVoices = tts.voices.filter((v) => v.lang.replace("_", "-").startsWith(lang.slice(0, 2)));

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns]);

  const lastTurn = turns[turns.length - 1];
  const awaitingClarification = lastTurn?.result.status === "needs_clarification";

  async function send(text, clarificationReply = awaitingClarification) {
    if (!text.trim() || busy) return;
    setBusy(true);
    setHeard(null);
    try {
      const result = await askQuestion(text, domain, sessionId, clarificationReply);
      const id = Date.now();
      setTurns((previous) => [...previous, { id, result }]);
      setQuestion("");

      if (autoRead) tts.speak(result.answer, id, speakOptions);
    } catch {
      alert("Could not reach the backend. Is python app.py running?");
    }
    setBusy(false);
  }

  async function newConversation() {
    tts.stop();
    await clearSession(sessionId);
    setSessionId(newSessionId());
    setTurns([]);
    setHeard(null);
  }

  return (
    <section className="panel wide">
      <div className="chat-header">
        <h2>Conversation</h2>
        <button className="secondary" onClick={newConversation}>New conversation</button>
      </div>
      <div className="turns">
        {turns.length === 0 && (
          <p className="hint">
            Ask a question by typing or with the 🎤 button. Follow-up questions like "what about
            casual leave?" use the earlier conversation.
          </p>
        )}
        {turns.map((turn) => (
          <Turn
            key={turn.id}
            turn={turn}
            canReply={awaitingClarification && turn === lastTurn}
            onReply={(text) => send(text, true)}
            tts={tts}
            speakOptions={speakOptions}
          />
        ))}
        <div ref={bottomRef} />
      </div>
      <div className="row composer">
        <select value={domain} onChange={(e) => setDomain(e.target.value)}>
          <option value="">All domains</option>
          {domains.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <input
          className="question"
          placeholder={awaitingClarification ? "Answer the question above, or ask something new"
                                             : "Type a question or press 🎤 and speak"}
          value={mic.listening ? mic.interim : question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send(question)}
          disabled={mic.listening}
        />
        {mic.listening ? (
          <>
            <button className="mic listening" onClick={mic.stop} title="Stop listening">■ Stop</button>
            <button className="secondary" onClick={mic.cancel} title="Cancel">Cancel</button>
          </>
        ) : (
          <button
            className="mic"
            onClick={mic.start}
            disabled={busy}
            title={mic.supported ? "Speak your question" : "Voice input needs Chrome or Edge"}
          >
            🎤
          </button>
        )}
        <button onClick={() => send(question)} disabled={busy || mic.listening}>
          {busy ? "Thinking…" : "Ask"}
        </button>
      </div>
      <div className="row voice-status">
        {mic.listening && <span className="listening-dot">● Listening ({lang})… speak now</span>}
        {heard && !mic.listening && (
          <span className={heard.confidence < 0.6 ? "warning" : "hint"}>
            Heard: “{heard.text}”
            {heard.confidence < 0.6 ? " (not sure I heard that right) " : " "}
            — check or edit it, then press Ask.{" "}
            <button className="link" onClick={mic.start}>🎤 Try again</button>
          </span>
        )}
        {mic.error && (
          <span className="error">
            {mic.error} {mic.supported && <button className="link" onClick={mic.start}>Retry</button>}
          </span>
        )}
        {!mic.supported && !mic.error && <span className="hint">Voice input needs Chrome or Edge.</span>}
      </div>
      <div className="row voice-options">
        <label className="inline">
          <input type="checkbox" checked={autoRead} onChange={(e) => setAutoRead(e.target.checked)} />
          Read answers aloud
        </label>
        {tts.speakingId && (
          <span className="playback">
            {tts.paused ? (
              <button className="link" onClick={tts.resume}>▶ Resume</button>
            ) : (
              <button className="link" onClick={tts.pause}>⏸ Pause</button>
            )}
            <button className="link" onClick={tts.stop}>■ Stop</button>
          </span>
        )}
        <button className="link" onClick={() => setShowSettings(!showSettings)}>
          ⚙ Voice settings
        </button>
      </div>
      {showSettings && (
        <div className="voice-settings">
          <label>
            Language (speech recognition and reading)
            <select value={lang} onChange={(e) => { setLang(e.target.value); setVoiceName(""); }}>
              {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
            </select>
          </label>
          <label>
            Voice
            <select value={voiceName} onChange={(e) => setVoiceName(e.target.value)}>
              <option value="">Browser default</option>
              {matchingVoices.map((v) => <option key={v.name} value={v.name}>{v.name}</option>)}
            </select>
          </label>
          <label>
            Reading speed: {rate}×
            <input type="range" min="0.5" max="1.5" step="0.1" value={rate}
                   onChange={(e) => setRate(Number(e.target.value))} />
          </label>
          <label className="inline">
            <input type="checkbox" checked={autoSend} onChange={(e) => setAutoSend(e.target.checked)} />
            Send spoken questions automatically (otherwise review them first)
          </label>
        </div>
      )}
    </section>
  );
}
