// STT adapter: browser Web Speech today; the same interface can wrap a cloud
// Indic STT or a mock. The server also exposes an STT adapter for audio uploads.
export function speechSupported() {
  return typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function createRecognizer({ language = "hi-IN", onInterim, onFinal, onError, onEnd }) {
  const Ctor = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Ctor) return null;
  const recognition = new Ctor();
  recognition.lang = language;
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.maxAlternatives = 3;

  recognition.onresult = (event) => {
    let finalText = "";
    const alternatives = [];
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      const result = event.results[i];
      if (result.isFinal) {
        finalText += result[0].transcript;
        for (let j = 0; j < result.length; j += 1) {
          alternatives.push({
            transcript: result[j].transcript,
            confidence: result[j].confidence || 0.8,
          });
        }
      } else if (onInterim) {
        onInterim(result[0].transcript);
      }
    }
    if (finalText.trim() && onFinal) {
      onFinal(finalText.trim(), alternatives);
    }
  };
  recognition.onerror = (event) => onError && onError(event.error || "recognition-error");
  recognition.onend = () => onEnd && onEnd();
  return recognition;
}

export function mockRecognizer(transcript, confidence = 0.9) {
  // Used by /test and automated demos; same output shape as a real adapter.
  return {
    start() {
      setTimeout(() => {}, 0);
    },
    stop() {},
    result: { transcript, confidence },
  };
}
