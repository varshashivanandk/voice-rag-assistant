import { useEffect, useRef, useState } from "react";
import { askQuestion, clearSession, reportVoiceEvent, restoreSession } from "../api";
import { LANGUAGES, useSpeechRecognition, useSpeechSynthesis, voiceSupport } from "../hooks/useSpeech";
import { domainName } from "../format";
import {
  clearConversations, getActiveId, loadConversations, memoryTurns, removeConversation, saveConversation, setActiveId,
} from "../conversations";
import HistoryPanel from "./HistoryPanel";
import Icon from "./Icon";
import Turn, { answersOf } from "./Turn";
import TransparencyPanel from "./TransparencyPanel";

const EXAMPLES = {
  hr_policy: ["How many days of casual leave do I get?", "How do I apply for leave?"],
  smart_home_support: ["How do I reset the thermostat?", "What does the warranty cover?"],
  banking_support: ["What is the UPI daily limit?", "How do I block a lost credit card?"],
};

function newSessionId() {
  return Math.random().toString(36).slice(2, 12);
}

export default function ChatPanel({ domains, documents, onOpenLibrary }) {
  const [question, setQuestion] = useState("");
  const [saved] = useState(() => loadConversations().find((c) => c.id === getActiveId()) || null);
  const [domain, setDomain] = useState(saved?.domain || "");
  const [turns, setTurns] = useState(saved?.turns || []);
  const [history, setHistory] = useState(loadConversations);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [pending, setPending] = useState(null);
  const [failure, setFailure] = useState("");
  const [sessionId, setSessionId] = useState(() => saved?.id || newSessionId());
  const [heard, setHeard] = useState(null);
  const [selection, setSelection] = useState(null); // { id, citation, tick }
  const [evidenceOpen, setEvidenceOpen] = useState(false);

  const [lang, setLang] = useState("en-IN");
  const [voiceName, setVoiceName] = useState("");
  const [rate, setRate] = useState(1);
  const [autoRead, setAutoRead] = useState(true);
  const [autoSend, setAutoSend] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const lastTurnRef = useRef(null);
  const pendingRef = useRef(null);
  const busy = pending !== null;

  const tts = useSpeechSynthesis();
  const mic = useSpeechRecognition((text, confidence) => {
    setQuestion(text);
    setHeard({ text, confidence });
    if (autoSend && confidence >= 0.6) send(text, undefined, "voice");
  }, lang, (e) => reportVoiceEvent(e.event, { error_code: e.code, lang, confidence: e.confidence }));
  const speakOptions = { lang, voiceName, rate };
  const matchingVoices = tts.voices.filter((v) => v.lang.replace("_", "-").startsWith(lang.slice(0, 2)));

  useEffect(() => {
    lastTurnRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [turns]);

  useEffect(() => {
    if (pending) pendingRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [pending]);

  // Rebuild the server's memory for a conversation restored from storage
  async function syncServer(id, list) {
    if (list.length === 0) return;
    try {
      const { restored } = await restoreSession(id, memoryTurns(list));
      const last = list[list.length - 1];
      if (restored > 0 && last.result.status === "needs_clarification") {
        setTurns((now) => now.map((t) => (t.id === last.id ? { ...t, stale: true } : t)));
      }
    } catch {
      // The next question reports any connection problem
    }
  }

  useEffect(() => {
    if (saved) syncServer(saved.id, saved.turns);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setActiveId(sessionId);
    if (turns.length === 0) return;
    saveConversation({ id: sessionId, domain, turns });
    setHistory(loadConversations());
  }, [turns, domain, sessionId]);

  const lastTurn = turns[turns.length - 1];
  const awaitingClarification = lastTurn?.result.status === "needs_clarification" && !lastTurn.stale;

  // The evidence column shows the answer the reader picked, otherwise the newest one.
  const allAnswers = turns.flatMap(answersOf);
  const shown = selection
    ? allAnswers.find((a) => a.id === selection.id)
    : lastTurn && answersOf(lastTurn)[0];

  function showEvidence(id, citation = null) {
    setSelection({ id, citation, tick: Date.now() });
    setEvidenceOpen(true);
  }

  async function send(text, clarificationReply = awaitingClarification, mode = heard ? "voice" : "text") {
    if (!text.trim() || busy) return;
    setPending(text);
    setHeard(null);
    setFailure("");
    setQuestion("");
    try {
      const result = await askQuestion(text, domain, sessionId, clarificationReply, mode);
      const id = Date.now();
      setTurns((previous) => [...previous, { id, result }]);
      setSelection(null);
      if (autoRead) tts.speak(result.answer, id, speakOptions);
    } catch (error) {
      setQuestion(text);
      setFailure(error.status === 429
        ? "Too many questions in a short time. Wait a moment, then ask again."
        : "Could not reach the server. Check your connection, then ask again.");
    }
    setPending(null);
  }

  async function newConversation() {
    tts.stop();
    try {
      await clearSession(sessionId);
    } catch {
      // A fresh session id below starts a clean conversation either way.
    }
    resetChat();
  }

  function openConversation(conversation) {
    tts.stop();
    setSessionId(conversation.id);
    setTurns(conversation.turns);
    setDomain(conversation.domain || "");
    setSelection(null);
    setEvidenceOpen(false);
    setHeard(null);
    setFailure("");
    setHistoryOpen(false);
    syncServer(conversation.id, conversation.turns);
  }

  function deleteConversation(id) {
    removeConversation(id);
    setHistory(loadConversations());
    if (id === sessionId) {
      clearSession(id).catch(() => {});
      resetChat();
    }
  }

  function clearHistory() {
    clearConversations();
    setHistory([]);
    clearSession(sessionId).catch(() => {});
    resetChat();
    setHistoryOpen(false);
  }

  function resetChat() {
    setSessionId(newSessionId());
    setTurns([]);
    setSelection(null);
    setEvidenceOpen(false);
    setHeard(null);
    setFailure("");
  }

  const examples = domains.flatMap((d) => EXAMPLES[d] || []);

  return (
    <>
      <main className="conversation">
        <header className="topbar">
          <button className="icon-button menu-button" onClick={onOpenLibrary} aria-label="Open library">
            <Icon name="menu" />
          </button>
          <label className="scope">
            <span>Search in</span>
            <select value={domain} onChange={(e) => setDomain(e.target.value)}>
              <option value="">All knowledge bases</option>
              {domains.map((d) => <option key={d} value={d}>{domainName(d)}</option>)}
            </select>
          </label>
          <div className="topbar-actions">
            {shown && (
              <button className="button quiet evidence-button" aria-label="Evidence" onClick={() => setEvidenceOpen(true)}>
                <Icon name="search" size={16} /> <span>Evidence</span>
              </button>
            )}
            <div className="history-wrap">
              <button className="button quiet" aria-label="History" aria-expanded={historyOpen}
                      onClick={() => setHistoryOpen((open) => !open)}>
                <Icon name="history" size={16} /> <span>History</span>
              </button>
              {historyOpen && (
                <HistoryPanel conversations={history} activeId={sessionId} onOpen={openConversation}
                              onDelete={deleteConversation} onClear={clearHistory} onClose={() => setHistoryOpen(false)} />
              )}
            </div>
            <button className="button quiet" aria-label="New conversation" onClick={newConversation} disabled={busy}>
              <Icon name="plus" size={16} /> <span>New conversation</span>
            </button>
          </div>
        </header>

        <div className="thread">
          <div className="column">
            {turns.length === 0 && !busy && (
              <div className="welcome">
                <h2>Ask your documents, out loud or in writing.</h2>
                <p>
                  Every answer is drawn from your uploaded files and marked with its sources.
                  Follow-up questions use the earlier conversation.
                </p>
                {examples.length > 0 && (
                  <ul className="examples">
                    {examples.map((e) => (
                      <li key={e}><button onClick={() => send(e)}>{e}</button></li>
                    ))}
                  </ul>
                )}
                {documents.length === 0 && <p className="note">Start by adding a document to the library.</p>}
              </div>
            )}
            {turns.map((turn) => (
              <div key={turn.id} ref={turn === lastTurn ? lastTurnRef : null}>
                <Turn
                  turn={turn}
                  canReply={awaitingClarification && turn === lastTurn && !busy}
                  onReply={(text) => send(text, true)}
                  tts={tts}
                  speakOptions={speakOptions}
                  shownId={shown?.id}
                  onEvidence={showEvidence}
                />
              </div>
            ))}
            {busy && (
              <div className="turn" ref={pendingRef} aria-live="polite">
                <p className="user-message">{pending}</p>
                <p className="thinking"><span className="wave"><i /><i /><i /><i /></span>Searching your documents…</p>
              </div>
            )}
          </div>
        </div>

        <div className="dock">
          <div className="column">
            {failure && <p className="alert" role="alert">{failure}</p>}
            <div className="voice-status" aria-live="polite">
              {heard && !mic.listening && (
                <p className={heard.confidence < 0.6 ? "caution" : ""}>
                  Heard “{heard.text}”.{" "}
                  {heard.confidence < 0.6 ? "I may have misheard, so check it" : "Check or edit it"}, then send.{" "}
                  <button className="text-button" onClick={mic.start}>Try again</button>
                </p>
              )}
              {mic.error && (
                <p className="failed">
                  {mic.error}{" "}
                  {mic.supported && <button className="text-button" onClick={mic.start}>Retry</button>}
                </p>
              )}
            </div>

            <div className={`composer ${mic.listening ? "listening" : ""}`}>
              {mic.listening && <span className="wave live" aria-hidden="true"><i /><i /><i /><i /></span>}
              <textarea
                rows={1}
                aria-label="Your question"
                placeholder={mic.listening ? `Listening (${lang}), speak now`
                  : awaitingClarification ? "Reply, or ask something new"
                  : "Ask a question"}
                value={mic.listening ? mic.interim : question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    send(question);
                  }
                }}
                readOnly={mic.listening}
              />
              {mic.listening ? (
                <>
                  <button className="button quiet" onClick={mic.cancel}>Cancel</button>
                  <button className="round recording" onClick={mic.stop} aria-label="Stop listening" title="Stop listening">
                    <Icon name="stop" />
                  </button>
                </>
              ) : (
                <>
                  <button className="round mic" onClick={mic.start} disabled={busy} aria-label="Speak your question"
                          title={mic.supported ? "Speak your question" : "Voice input needs Chrome or Edge"}>
                    <Icon name="mic" />
                  </button>
                  <button className="round send" onClick={() => send(question)} disabled={busy || !question.trim()}
                          aria-label="Send question" title="Send question">
                    <Icon name="send" />
                  </button>
                </>
              )}
            </div>

            <div className="voice-bar">
              <label className="switch">
                <input type="checkbox" checked={autoRead} onChange={(e) => setAutoRead(e.target.checked)} />
                Read answers aloud
              </label>
              {tts.speakingId && (
                <span className="playback">
                  <button className="text-button" onClick={tts.paused ? tts.resume : tts.pause}>
                    <Icon name={tts.paused ? "play" : "pause"} size={14} /> {tts.paused ? "Resume" : "Pause"}
                  </button>
                  <button className="text-button" onClick={tts.stop}><Icon name="stop" size={14} /> Stop</button>
                </span>
              )}
              {!mic.supported && !mic.error && <span>Voice input needs Chrome or Edge over https</span>}
              <button className="text-button settings-toggle" aria-expanded={showSettings}
                      onClick={() => setShowSettings(!showSettings)}>
                <Icon name="sliders" size={14} /> Voice settings
              </button>
            </div>

            {showSettings && (
              <div className="voice-settings">
                <label className="field">
                  Language
                  <select value={lang} onChange={(e) => { setLang(e.target.value); setVoiceName(""); }}>
                    {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
                  </select>
                </label>
                <label className="field">
                  Voice
                  <select value={voiceName} onChange={(e) => setVoiceName(e.target.value)}>
                    <option value="">Browser default</option>
                    {matchingVoices.map((v) => <option key={v.name} value={v.name}>{v.name}</option>)}
                  </select>
                </label>
                <label className="field">
                  Reading speed: {rate}×
                  <input type="range" min="0.5" max="1.5" step="0.1" value={rate}
                         onChange={(e) => setRate(Number(e.target.value))} />
                </label>
                <p className="support">
                  Voice input: {voiceSupport.recognition && voiceSupport.secure ? "available" : "not available in this browser"}.
                  {" "}Read aloud: {voiceSupport.synthesis ? "available" : "not available"}.
                </p>
                <label className="switch">
                  <input type="checkbox" checked={autoSend} onChange={(e) => setAutoSend(e.target.checked)} />
                  Send spoken questions without reviewing them
                </label>
              </div>
            )}
          </div>
        </div>
      </main>

      {evidenceOpen && <div className="scrim evidence-scrim" onClick={() => setEvidenceOpen(false)} />}
      <TransparencyPanel
        key={shown?.id ?? "none"}
        result={shown?.result}
        selection={selection}
        open={evidenceOpen}
        onClose={() => setEvidenceOpen(false)}
      />
    </>
  );
}
