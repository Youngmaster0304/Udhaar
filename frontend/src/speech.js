// Text-to-speech wrapper. Voice choice is best-effort across browsers.
export function speak(text, language = "hi", rate = 0.95) {
  if (!text || typeof window === "undefined" || !window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = language === "en" ? "en-IN" : "hi-IN";
  utterance.rate = rate;
  const voices = window.speechSynthesis.getVoices();
  const match =
    voices.find((v) => v.lang === utterance.lang) ||
    voices.find((v) => v.lang && v.lang.startsWith(language === "en" ? "en" : "hi"));
  if (match) utterance.voice = match;
  window.speechSynthesis.speak(utterance);
}

export function stopSpeaking() {
  if (typeof window !== "undefined" && window.speechSynthesis) {
    window.speechSynthesis.cancel();
  }
}
