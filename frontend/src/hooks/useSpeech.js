import { useEffect, useRef, useState } from "react";



const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export const LANGUAGES = [
  { code: "en-IN", label: "English (India)" },
  { code: "en-US", label: "English (US)" },
  { code: "en-GB", label: "English (UK)" },
];

export function useSpeechRecognition(onResult, lang) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState("");
  const recognitionRef = useRef(null);
  const onResultRef = useRef(onResult);
  onResultRef.current = onResult;

  function start() {
    if (!Recognition) {
      setError("Voice input is not supported in this browser. Please use Chrome or Edge.");
      return;
    }
    window.speechSynthesis?.cancel();
    recognitionRef.current?.abort();
    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;

    let finalText = "";
    let confidence = 1;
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
      const messages = {
        "not-allowed": "Microphone permission was denied. Allow the microphone in the browser's address bar and try again.",
        "service-not-allowed": "Microphone permission was denied. Allow the microphone and try again.",
        "no-speech": "No speech was detected. Press the microphone and try again.",
        "audio-capture": "No microphone was found. Check that a microphone is connected.",
        network: "The speech service needs an internet connection.",
        aborted: "",
      };
      setError(messages[event.error] ?? `Speech error: ${event.error}. Please try again.`);
    };
    recognition.onend = () => {
      setListening(false);
      setInterim("");
      if (finalText.trim()) onResultRef.current(finalText.trim(), confidence);
    };

    setError("");
    recognitionRef.current = recognition;
    recognition.start();
    setListening(true);
  }

  function stop() {
    recognitionRef.current?.stop();
  }

  function cancel() {
    recognitionRef.current?.abort();
    setListening(false);
    setInterim("");
  }

  useEffect(() => () => recognitionRef.current?.abort(), []);

  return { supported: Boolean(Recognition), listening, interim, error, start, stop, cancel, setError };
}

export function useSpeechSynthesis() {
  const supported = "speechSynthesis" in window;
  const [voices, setVoices] = useState([]);
  const [speakingId, setSpeakingId] = useState(null);
  const [paused, setPaused] = useState(false);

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
    const clean = text
      .replace(/\[\d+\]/g, "")
      .replace(/[*#_`|]/g, " ");
    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.lang = lang;
    utterance.rate = rate;
    const voice = voices.find((v) => v.name === voiceName);
    if (voice) utterance.voice = voice;
    utterance.onend = utterance.onerror = () => {
      setSpeakingId(null);
      setPaused(false);
    };
    setSpeakingId(id);
    setPaused(false);
    window.speechSynthesis.speak(utterance);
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
    window.speechSynthesis.cancel();
    setSpeakingId(null);
    setPaused(false);
  }

  return { supported, voices, speakingId, paused, speak, pause, resume, stop };
}
