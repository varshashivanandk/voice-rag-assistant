import { useEffect, useRef, useState } from "react";

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const LOW_CONFIDENCE = 0.6;
const CHUNK_CHARS = 180;

export const LANGUAGES = [
  { code: "en-IN", label: "English (India)" },
  { code: "en-US", label: "English (US)" },
  { code: "en-GB", label: "English (UK)" },
  { code: "en-AU", label: "English (Australia)" },
];

export const voiceSupport = {
  recognition: Boolean(Recognition),
  synthesis: "speechSynthesis" in window,
  secure: window.isSecureContext,
};

const ERROR_MESSAGES = {
  "not-allowed": "Microphone permission was denied. Allow the microphone in the browser's address bar and try again.",
  "service-not-allowed": "Speech recognition is blocked for this page. Allow the microphone and try again.",
  "no-speech": "No speech was detected. Press the microphone and try again.",
  "audio-capture": "No microphone was found. Check that a microphone is connected.",
  network: "The speech service needs an internet connection. Check it and try again.",
  "language-not-supported": "This language is not supported for voice input. Choose another in Voice settings.",
  aborted: "",
};

// Sentence-sized speech pieces
function speechChunks(text) {
  const sentences = text.match(/[^.!?\n]+[.!?]*\s*/g) || [text];
  const chunks = [];
  let current = "";
  for (const sentence of sentences) {
    if (current && current.length + sentence.length > CHUNK_CHARS) {
      chunks.push(current.trim());
      current = "";
    }
    current += sentence;
  }
  if (current.trim()) chunks.push(current.trim());
  return chunks;
}

export function useSpeechRecognition(onResult, lang, onEvent) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState("");
  const recognitionRef = useRef(null);
  const onResultRef = useRef(onResult);
  const onEventRef = useRef(onEvent);
  onResultRef.current = onResult;
  onEventRef.current = onEvent;

  const report = (event, extra = {}) => onEventRef.current?.({ event, ...extra });

  function start() {
    if (!Recognition) {
      setError("Voice input is not supported in this browser. Use Chrome or Edge, or type your question.");
      report("unsupported");
      return;
    }
    if (!voiceSupport.secure) {
      setError("Voice input needs a secure (https) connection.");
      report("unsupported", { code: "insecure-context" });
      return;
    }
    window.speechSynthesis?.cancel();
    recognitionRef.current?.abort();

    let recognition;
    try {
      recognition = new Recognition();
    } catch {
      setError("Voice input could not start in this browser. Type your question instead.");
      report("error", { code: "start-failed" });
      return;
    }
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;

    let finalText = "";
    let confidence = 1;
    let failed = false;
    recognition.onresult = (event) => {
      let live = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const alternative = event.results[i][0];
        if (event.results[i].isFinal) {
          finalText += alternative.transcript;
          confidence = Math.min(confidence, alternative.confidence || 1);
        } else {
          live += alternative.transcript;
        }
      }
      setInterim(finalText + live);
    };
    recognition.onerror = (event) => {
      if (event.error === "aborted") return;
      failed = true;
      setError(ERROR_MESSAGES[event.error] ?? `Speech error: ${event.error}. Please try again.`);
      report(event.error === "no-speech" ? "no_speech" : "error", { code: event.error });
    };
    recognition.onend = () => {
      setListening(false);
      setInterim("");
      if (finalText.trim()) {
        report(confidence < LOW_CONFIDENCE ? "low_confidence" : "success", { confidence });
        onResultRef.current(finalText.trim(), confidence);
      } else if (!failed && recognitionRef.current === recognition) {
        setError(ERROR_MESSAGES["no-speech"]);
        report("no_speech", { code: "empty" });
      }
    };

    setError("");
    recognitionRef.current = recognition;
    try {
      recognition.start();
      setListening(true);
    } catch {
      setError("Voice input could not start. Wait a moment and try again.");
      report("error", { code: "start-failed" });
    }
  }

  function stop() {
    recognitionRef.current?.stop();
  }

  function cancel() {
    const current = recognitionRef.current;
    recognitionRef.current = null;
    current?.abort();
    setListening(false);
    setInterim("");
  }

  useEffect(() => () => recognitionRef.current?.abort(), []);

  return { supported: Boolean(Recognition) && voiceSupport.secure, listening, interim, error, start, stop, cancel, setError };
}

export function useSpeechSynthesis() {
  const supported = voiceSupport.synthesis;
  const [voices, setVoices] = useState([]);
  const [speakingId, setSpeakingId] = useState(null);
  const [paused, setPaused] = useState(false);
  const runRef = useRef(0);

  useEffect(() => {
    if (!supported) return;
    const load = () => setVoices(window.speechSynthesis.getVoices());
    load();
    window.speechSynthesis.addEventListener("voiceschanged", load);
    return () => {
      window.speechSynthesis.removeEventListener("voiceschanged", load);
      window.speechSynthesis.cancel();
    };
  }, [supported]);

  function speak(text, id, { lang = "en-IN", voiceName = "", rate = 1 } = {}) {
    if (!supported || !text) return;
    window.speechSynthesis.cancel();
    const clean = text.replace(/\[\d+\]/g, "").replace(/[*#_`|]/g, " ").replace(/\s+/g, " ").trim();
    const chunks = speechChunks(clean);
    if (!chunks.length) return;

    const voice = voices.find((v) => v.name === voiceName)
      || voices.find((v) => v.lang.replace("_", "-") === lang)
      || voices.find((v) => v.lang.replace("_", "-").startsWith(lang.slice(0, 2)));
    const run = ++runRef.current;
    const finish = () => {
      if (runRef.current !== run) return;
      setSpeakingId(null);
      setPaused(false);
    };

    chunks.forEach((piece, index) => {
      const utterance = new SpeechSynthesisUtterance(piece);
      utterance.lang = lang;
      utterance.rate = rate;
      if (voice) utterance.voice = voice;
      utterance.onerror = (event) => {
        if (event.error !== "interrupted" && event.error !== "canceled") finish();
      };
      if (index === chunks.length - 1) utterance.onend = finish;
      window.speechSynthesis.speak(utterance);
    });
    setSpeakingId(id);
    setPaused(false);
  }

  function pause() {
    window.speechSynthesis.pause();
    setPaused(true);
  }

  function resume() {
    window.speechSynthesis.resume();
    setPaused(false);
  }

  function stop() {
    runRef.current++;
    window.speechSynthesis.cancel();
    setSpeakingId(null);
    setPaused(false);
  }

  return { supported, voices, speakingId, paused, speak, pause, resume, stop };
}
