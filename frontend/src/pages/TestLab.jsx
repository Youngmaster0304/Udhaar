import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

const PRESETS = [
  { label: "450 credit (noisy)", text: "Sarma ji char so pachas udhar", confidence: 0.88 },
  { label: "250 credit", text: "Sarma ji dhai sau udhar", confidence: 0.9 },
  { label: "Devanagari 450", text: "शर्मा जी चार सौ पचास उधार", confidence: 0.92 },
  { label: "150 credit", text: "Ramesh ko dedh sau udhar", confidence: 0.9 },
  { label: "350 credit", text: "Sunita ko saade teen sau udhar", confidence: 0.88 },
  { label: "2000 credit", text: "Lakshmi ko 2 hazaar udhar", confidence: 0.9 },
  { label: "250 payment", text: "Imran ko 250 paid", confidence: 0.92 },
  { label: "300 payment", text: "Lakshmi ne 300 diya", confidence: 0.9 },
  { label: "Balance query", text: "Sharma ka balance kitna hai", confidence: 0.95 },
  { label: "Daily summary", text: "aaj ka hisab batao", confidence: 0.95 },
  { label: "Reminder", text: "Sharma ko reminder bhej do", confidence: 0.9 },
  { label: "Undo intent", text: "undo karo", confidence: 0.9 },
  { label: "Low confidence 0.55", text: "Sharma ji 450 udhar", confidence: 0.55 },
  {
    label: "Alternative amount 400/450",
    text: "Sharma ji char so udhar",
    confidence: 0.85,
    alternatives: "Sharma ji char so pachas udhar",
  },
  { label: "New customer Gopal", text: "Gopal ko 200 udhar", confidence: 0.9 },
  { label: "Missing name", text: "200 udhar", confidence: 0.85 },
];

export default function TestLab() {
  const [text, setText] = useState(PRESETS[0].text);
  const [confidence, setConfidence] = useState(0.9);
  const [alternatives, setAlternatives] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState(false);

  const applyPreset = (preset) => {
    setText(preset.text);
    setConfidence(preset.confidence);
    setAlternatives(preset.alternatives || "");
    setResult(null);
    setSaved("");
    setError("");
  };

  const simulate = async () => {
    setBusy(true);
    setError("");
    setSaved("");
    try {
      const alts = alternatives
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => ({ transcript: line, confidence: Math.min(confidence, 0.8) }));
      const body = await api.parse({ transcript: text, confidence, alternatives: alts });
      setResult(body);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    if (!result?.should_save) return;
    setBusy(true);
    try {
      const entry = await api.createEntry({
        intent: result.intent,
        customer_id: result.customer.id,
        amount: result.amount,
        confidence: result.confidence,
        transcript: result.transcript,
        alternatives: result.alternatives || [],
      });
      setSaved(`Saved entry #${entry.id} for ${entry.customer_name}`);
      setResult(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="px-4 pt-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-leaf/70">Hidden test page</p>
          <h1 className="text-2xl font-black">Simulate voice</h1>
        </div>
        <Link to="/" className="rounded-full bg-leaf px-3 py-2 text-xs font-bold text-white">
          Back
        </Link>
      </div>

      <section className="rounded-3xl bg-white p-4 shadow-sm">
        <label className="block text-xs font-bold text-ink/60">Utterance</label>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={3}
          className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base"
        />
        <label className="mt-3 block text-xs font-bold text-ink/60">Alternative transcript (optional, one per line)</label>
        <textarea
          value={alternatives}
          onChange={(e) => setAlternatives(e.target.value)}
          rows={2}
          className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-sm"
        />
        <label className="mt-3 block text-xs font-bold text-ink/60">STT confidence: {Number(confidence).toFixed(2)}</label>
        <input
          type="range"
          min="0.2"
          max="1"
          step="0.05"
          value={confidence}
          onChange={(e) => setConfidence(Number(e.target.value))}
          className="mt-1 w-full accent-leaf"
        />
        <button
          type="button"
          onClick={simulate}
          disabled={busy || !text.trim()}
          className="mt-3 min-h-[52px] w-full rounded-2xl bg-leaf font-black text-white disabled:opacity-60"
        >
          Simulate voice
        </button>
      </section>

      <section className="mt-4">
        <h2 className="mb-2 text-sm font-black">15+ presets</h2>
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => applyPreset(preset)}
              className="min-h-[44px] rounded-full border border-ink/20 bg-white px-3 text-xs font-bold"
            >
              {preset.label}
            </button>
          ))}
        </div>
      </section>

      {error && <p className="mt-3 rounded-xl bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{error}</p>}
      {saved && <p className="mt-3 rounded-xl bg-mint px-3 py-2 text-sm font-semibold text-leaf">{saved}</p>}

      {result && (
        <section className="mt-4 rounded-3xl border-2 border-leaf/30 bg-white p-4">
          <p className="text-xs font-bold uppercase tracking-wide text-leaf">Parsed result</p>
          <p className="mt-2 text-lg font-black">
            {result.intent} · {result.customer?.name || "no customer"} · {result.amount ?? "no amount"}
          </p>
          <p className="text-sm text-ink/70">{result.reply_text}</p>
          <p className="mt-1 text-xs font-semibold">
            confidence {result.confidence} · save: {String(result.should_save)}
          </p>
          {result.clarification && (
            <div className="mt-2 rounded-xl bg-mint p-3 text-sm">
              <p className="font-bold">{result.clarification.question}</p>
              <p className="mt-1 text-xs">{result.clarification.options.map((o) => o.label).join(" | ")}</p>
            </div>
          )}
          {result.should_save && (
            <button type="button" onClick={save} disabled={busy} className="mt-3 min-h-[52px] w-full rounded-2xl bg-leaf font-black text-white">
              Save this entry
            </button>
          )}
          <pre className="mt-3 max-h-56 overflow-auto rounded-xl bg-ink p-3 text-[10px] leading-relaxed text-cream">
            {JSON.stringify(result, null, 2)}
          </pre>
        </section>
      )}
    </div>
  );
}
