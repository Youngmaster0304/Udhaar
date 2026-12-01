// Spoken replies: Sarvam TTS first (natural Hindi/Hinglish), browser voice fallback.
import { api } from "./api.js";

let currentAudio = null;
let speakSeq = 0;
let serverTTSDisabled = false;

function hasDevanagari(text) {
  return /[\u0900-\u097F]/.test(text || "");
}

function clampRate(rate) {
  const n = Number(rate);
  if (!Number.isFinite(n)) return 0.95;
  return Math.min(1.2, Math.max(0.7, n));
}

function pickBrowserVoice(language, text) {
  if (typeof window === "undefined" || !window.speechSynthesis) return null;
  const target = hasDevanagari(text) ? "hi-IN" : language === "en" ? "en-IN" : "en-IN";
  const voices = window.speechSynthesis.getVoices() || [];
  const exact = voices.filter((v) => (v.lang || "").toLowerCase() === target.toLowerCase());
  const pool = exact.length
    ? exact
    : voices.filter((v) => (v.lang || "").toLowerCase().startsWith(target.slice(0, 2)));
  return pool.find((v) => v.localService) || pool[0] || null;
}

function browserSpeak(text, language, rate) {
  if (typeof window === "undefined" || !window.speechSynthesis) return;
  const utterance = new SpeechSynthesisUtterance(text);
  const target = hasDevanagari(text) ? "hi-IN" : language === "en" ? "en-IN" : "en-IN";
  utterance.lang = target;
  utterance.rate = clampRate(rate);
  const voice = pickBrowserVoice(language, text);
  if (voice) utterance.voice = voice;
  // Small delay avoids Chrome's cancel-then-speak race that cuts the first word.
  setTimeout(() => window.speechSynthesis.speak(utterance), 60);
}

async function serverSpeak(text, language, rate, seq) {
  const response = await fetch(`${api.base}/tts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, language, rate: clampRate(rate) }),
  });
  if (!response.ok) throw new Error(`TTS failed (${response.status})`);
  const blob = await response.blob();
  if (seq !== speakSeq) return;
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  currentAudio = audio;
  const cleanup = () => {
    URL.revokeObjectURL(url);
    if (currentAudio === audio) currentAudio = null;
  };
  audio.onended = cleanup;
  audio.onerror = cleanup;
  await audio.play();
}

export function speak(text, language = "hi", rate = 0.95) {
  if (!text || typeof window === "undefined") return;
  const seq = ++speakSeq;
  stopAudioOnly();
  if (!serverTTSDisabled) {
    serverSpeak(text, language, rate, seq).catch(() => {
      if (seq !== speakSeq) return;
      serverTTSDisabled = true;
      browserSpeak(text, language, rate);
    });
    return;
  }
  browserSpeak(text, language, rate);
}

function stopAudioOnly() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.currentTime = 0;
    currentAudio = null;
  }
  if (typeof window !== "undefined" && window.speechSynthesis) {
    window.speechSynthesis.cancel();
  }
}

export function stopSpeaking() {
  speakSeq += 1;
  stopAudioOnly();
}
