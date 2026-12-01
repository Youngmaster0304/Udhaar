// Browser STT with one-tap listening and automatic stop after silence.
export function speechSupported() {
  return typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function createRecognizer({
  language = "hi-IN",
  onInterim,
  onFinal,
  onError,
  onEnd,
  silenceMs = 1500,
}) {
  const Ctor = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Ctor) return null;
  const recognition = new Ctor();
  recognition.lang = language;
  recognition.interimResults = true;
  recognition.continuous = true;
  recognition.maxAlternatives = 3;

  let finalText = "";
  let alternatives = [];
  let sent = false;
  let silenceTimer = null;

  const scheduleSilence = () => {
    if (silenceTimer) clearTimeout(silenceTimer);
    silenceTimer = setTimeout(() => {
      try {
        recognition.stop();
      } catch {
        /* already stopped */
      }
    }, silenceMs);
  };

  const flush = () => {
    if (sent) return;
    sent = true;
    if (silenceTimer) clearTimeout(silenceTimer);
    const text = finalText.trim();
    if (text && onFinal) onFinal(text, alternatives);
  };

  recognition.onresult = (event) => {
    let interim = "";
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      const result = event.results[i];
      const text = result[0]?.transcript || "";
      if (result.isFinal) {
        finalText = `${finalText} ${text}`.trim();
        for (let j = 0; j < result.length; j += 1) {
          alternatives.push({
            transcript: result[j].transcript,
            confidence: result[j].confidence || 0.8,
          });
        }
      } else {
        interim += text;
      }
    }
    if (onInterim) onInterim(`${finalText} ${interim}`.trim());
    scheduleSilence();
  };
  recognition.onerror = (event) => {
    if (silenceTimer) clearTimeout(silenceTimer);
    onError && onError(event.error || "recognition-error");
  };
  recognition.onend = () => {
    flush();
    onEnd && onEnd();
  };
  return recognition;
}

export function mockRecognizer(transcript, confidence = 0.9) {
  return {
    start() {
      setTimeout(() => {}, 0);
    },
    stop() {},
    result: { transcript, confidence },
  };
}
