import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { createRecognizer, speechSupported } from "../stt.js";
import { speak, stopSpeaking } from "../speech.js";
import { loadSettings } from "../settings.js";

const micIcon = (
  <svg viewBox="0 0 24 24" className="h-16 w-16" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
    <rect x="9" y="2.5" width="6" height="12" rx="3" />
    <path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7" strokeLinecap="round" />
  </svg>
);

function rupees(value) {
  return `₹${Number(value || 0).toLocaleString("en-IN")}`;
}

export default function Home() {
  const [settings] = useState(loadSettings);
  const [shop, setShop] = useState(null);
  const [summary, setSummary] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [phase, setPhase] = useState("idle");
  const [transcript, setTranscript] = useState("");
  const [interim, setInterim] = useState("");
  const [result, setResult] = useState(null);
  const [countdown, setCountdown] = useState(3);
  const [failures, setFailures] = useState(0);
  const [error, setError] = useState("");
  const [online, setOnline] = useState(navigator.onLine);
  const [manual, setManual] = useState(false);
  const [reminder, setReminder] = useState(null);
  const [highlight, setHighlight] = useState(null);
  const [busy, setBusy] = useState(false);

  const recognizerRef = useRef(null);
  const timerRef = useRef(null);
  const savingRef = useRef(false);

  const refresh = useCallback(async () => {
    const [today, list] = await Promise.all([api.summary(), api.customers()]);
    setSummary(today);
    setCustomers(list);
  }, []);

  useEffect(() => {
    api.shop().then(setShop).catch(() => {});
    refresh().catch((e) => setError(e.message));
  }, [refresh]);

  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  const lang = (body) => body.reply_lang || settings.language || "hi";

  const reset = useCallback(() => {
    stopSpeaking();
    if (timerRef.current) clearInterval(timerRef.current);
    setResult(null);
    setTranscript("");
    setInterim("");
    setCountdown(3);
    setPhase("idle");
  }, []);

  const loadReminder = useCallback(async (customerId) => {
    try {
      const draft = await api.reminder({ customer_id: customerId, tone: "gentle", language: "auto" });
      setReminder(draft);
    } catch {
      setReminder(null);
    }
  }, []);

  const applyResult = useCallback(
    (body) => {
      setResult(body);
      setTranscript(body.transcript);
      setPhase("confirm");
      speak(body.reply_text, lang(body), settings.rate);
      if (body.intent === "daily_summary" && body.data) setSummary(body.data);
      if (body.intent === "balance_query" && body.data) refresh().catch(() => {});
      if (body.intent === "send_reminder" && body.data && body.data.balance > 0) {
        loadReminder(body.data.customer_id);
      }
      if (body.intent === "undo" && body.data && body.data.entry_id) {
        setHighlight(body.data.entry_id);
      }
      if (body.needs_clarification && body.clarification?.type === "repeat" && body.missing?.length) {
        setFailures((n) => n + 1);
      }
    },
    [loadReminder, refresh, settings.rate]
  );

  const savePending = useCallback(async () => {
    if (!result || !result.should_save || savingRef.current) return;
    savingRef.current = true;
    setBusy(true);
    setPhase("saving");
    try {
      const entry = await api.createEntry({
        intent: result.intent,
        customer_id: result.customer.id,
        amount: result.amount,
        confidence: result.confidence,
        transcript: result.transcript,
        alternatives: result.alternatives || [],
        was_corrected: failures > 0,
      });
      setHighlight(entry.id);
      await refresh();
      speak(
        result.reply_lang === "en" ? "Okay, saved." : "Theek hai, likh diya.",
        result.reply_lang,
        settings.rate
      );
      setResult(null);
      setTranscript("");
      setCountdown(3);
      setFailures(0);
      setPhase("idle");
    } catch (e) {
      setError(e.message);
      setResult(null);
      setPhase("idle");
      speak(
        result.reply_lang === "en" ? "I could not save. Please say it again." : "Save nahi hua. Dobara boliye.",
        result.reply_lang,
        settings.rate
      );
      setFailures((n) => n + 1);
    } finally {
      savingRef.current = false;
      setBusy(false);
    }
  }, [failures, refresh, result, settings.rate]);

  useEffect(() => {
    if (!result || !result.should_save) return undefined;
    setCountdown(3);
    timerRef.current = setInterval(() => {
      setCountdown((prev) => {
        if (prev <= 1) {
          clearInterval(timerRef.current);
          savePending();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timerRef.current);
  }, [result, savePending]);

  const handleSpeech = useCallback(
    async (text, alternatives) => {
      setInterim("");
      setTranscript(text);
      setPhase("parsing");
      setError("");
      const confidence = alternatives?.[0]?.confidence ?? 0.9;
      try {
        const body = await api.parse({
          transcript: text,
          alternatives: alternatives || [],
          confidence,
        });
        applyResult(body);
      } catch (e) {
        setError(e.message);
        setPhase("idle");
        setFailures((n) => n + 1);
      }
    },
    [applyResult]
  );

  const startListening = () => {
    setError("");
    setReminder(null);
    setHighlight(null);
    setResult(null);
    if (!speechSupported()) {
      setError("Speech recognition is not available here. Use /test to simulate voice, or type below.");
      setManual(true);
      return;
    }
    const recognition = createRecognizer({
      language: settings.language === "en" ? "en-IN" : "hi-IN",
      onInterim: (text) => setInterim(text),
      onFinal: (text, alternatives) => {
        if (timerRef.current) clearTimeout(timerRef.current);
        handleSpeech(text, alternatives);
      },
      onError: (code) => {
        if (code === "no-speech") {
          setError("No speech heard. Dobara boliye.");
          setFailures((n) => n + 1);
        } else if (code !== "aborted") {
          setError(`Voice error: ${code}. Try again or use the keypad.`);
          setFailures((n) => n + 1);
        }
        setPhase("idle");
      },
      onEnd: () => setPhase((p) => (p === "listening" ? "idle" : p)),
    });
    if (!recognition) return;
    recognizerRef.current = recognition;
    setPhase("listening");
    setTranscript("");
    setInterim("");
    recognition.start();
    timerRef.current = setTimeout(() => {
      try {
        recognition.stop();
      } catch {
        /* ignore */
      }
      setPhase((p) => {
        if (p === "listening") {
          setError("No speech heard. Dobara boliye.");
          setFailures((n) => n + 1);
          return "idle";
        }
        return p;
      });
    }, 25000);
  };

  const stopListening = () => {
    try {
      recognizerRef.current?.stop();
    } catch {
      /* ignore */
    }
    setPhase("idle");
  };

  const cancelPending = () => {
    const wasHi = result?.reply_lang !== "en";
    reset();
    speak(wasHi ? "Theek hai, nahi likha." : "Okay, not saved.", wasHi ? "hi" : "en", settings.rate);
  };

  const chooseOption = async (option) => {
    if (option.kind === "repeat") {
      reset();
      startListening();
      return;
    }
    setBusy(true);
    setError("");
    try {
      const payload = {
        transcript: result.transcript,
        alternatives: (result.alternatives || []).slice(1).map((t) => ({ transcript: t, confidence: 0.8 })),
      };
      if (option.kind === "amount") payload.resolved_amount = option.value;
      if (option.kind === "customer") payload.resolved_customer_id = option.customer_id;
      if (option.kind === "intent") payload.resolved_intent = option.value;
      if (option.kind === "create_customer") {
        const created = await api.addCustomer({
          name: option.value,
          language: settings.language,
        });
        payload.resolved_customer_id = created.id;
        await refresh();
      }
      const body = await api.parse(payload);
      applyResult(body);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const undoEntry = async (id) => {
    try {
      await api.undo(id);
      await refresh();
      speak(settings.language === "en" ? "Entry removed." : "Entry hata di.", settings.language, settings.rate);
    } catch (e) {
      setError(e.message);
    }
  };

  const saveManual = async (event) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setBusy(true);
    setError("");
    try {
      const entry = await api.createEntry({
        intent: form.get("intent"),
        customer_id: Number(form.get("customer_id")),
        amount: Number(form.get("amount")),
        confidence: 1,
        transcript: "keypad entry",
        alternatives: [],
        source: "keypad",
      });
      await refresh();
      setManual(false);
      setFailures(0);
      setHighlight(entry.id);
      speak(settings.language === "en" ? "Saved from keypad." : "Keypad se likh diya.", settings.language, settings.rate);
      formElement.reset();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const listening = phase === "listening";
  const working = phase === "parsing" || phase === "saving" || busy;
  const entries = summary?.entries || [];
  const statusText = listening
    ? "Sun raha hoon..."
    : phase === "parsing"
      ? "Samajh raha hoon..."
      : phase === "saving"
        ? "Likh raha hoon..."
        : "Bolo / Speak";

  return (
    <div className="px-4 pt-5">
      <header className="mb-4 flex items-start justify-between">
        <div>
          <div className="flex items-center gap-2">
            <img src="/icon.svg" alt="" className="h-8 w-8 rounded-lg" />
            <p className="text-xs font-black uppercase tracking-[0.18em] text-leaf/70">Udhaar</p>
          </div>
          <h1 className="mt-1 text-2xl font-black leading-tight">{shop?.name_hi || shop?.name || "Chai Corner"}</h1>
          <p className="text-xs text-ink/60">{shop?.name || "Local shop"} · aaj / today</p>
        </div>
        <a href="/test" className="rounded-full border border-ink/15 px-3 py-1 text-[11px] font-semibold text-ink/50">
          /test
        </a>
      </header>

      {!online && (
        <div className="mb-3 rounded-2xl bg-amber px-4 py-3 text-sm font-bold text-ink">
          Offline. Entries cannot be saved until the network returns.
        </div>
      )}

      <section className="mb-4 grid grid-cols-3 gap-2" aria-label="Today summary">
        <div className="rounded-2xl bg-white p-3 shadow-sm">
          <p className="text-[11px] font-semibold text-ink/55">Udhar</p>
          <p className="text-lg font-black">{rupees(summary?.credit_total)}</p>
        </div>
        <div className="rounded-2xl bg-white p-3 shadow-sm">
          <p className="text-[11px] font-semibold text-ink/55">Jama</p>
          <p className="text-lg font-black">{rupees(summary?.payment_total)}</p>
        </div>
        <div className="rounded-2xl bg-leaf p-3 text-white shadow-sm">
          <p className="text-[11px] font-semibold text-white/70">Net</p>
          <p className="text-lg font-black">{rupees(summary?.net_change)}</p>
        </div>
      </section>

      <section className="mb-4 flex flex-col items-center rounded-3xl bg-mint px-4 py-6">
        <button
          type="button"
          onClick={listening ? stopListening : startListening}
          disabled={working || Boolean(result?.should_save)}
          aria-label={listening ? "Stop listening" : "Start voice entry"}
          className={`flex h-44 w-44 items-center justify-center rounded-full text-cream shadow-lg transition active:scale-95 disabled:opacity-60 ${
            listening ? "bg-danger mic-live" : "bg-leaf"
          }`}
        >
          {micIcon}
        </button>
        <p className="mt-4 text-base font-black">{statusText}</p>
        {listening && (
          <div className="mt-2 flex h-6 items-end gap-1" aria-hidden="true">
            {[0, 1, 2, 3, 4].map((i) => (
              <span
                key={i}
                className="w-1.5 animate-pulse rounded-full bg-leaf"
                style={{ height: `${10 + ((i * 7) % 18)}px`, animationDelay: `${i * 120}ms` }}
              />
            ))}
          </div>
        )}
        <p className="min-h-[24px] px-2 text-center text-sm text-ink/70">
          {interim || transcript || "Tap once, speak naturally, then pause. It stops by itself."}
        </p>
        {!listening && !result && !working && (
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            {["Sharma ji 450 udhar", "Ramesh se 200 jama", "Aaj ka hisaab"].map((phrase) => (
              <button
                key={phrase}
                type="button"
                onClick={() => handleSpeech(phrase, [{ transcript: phrase, confidence: 1 }])}
                className="rounded-full border border-leaf/20 bg-white/80 px-3 py-1.5 text-xs font-bold text-leaf"
              >
                {phrase}
              </button>
            ))}
          </div>
        )}
        {error && <p className="mt-2 rounded-xl bg-danger/10 px-3 py-2 text-center text-sm font-semibold text-danger">{error}</p>}
      </section>

      {result && (
        <section className="mb-4 rounded-3xl border-2 border-leaf/30 bg-white p-4 shadow-sm" aria-live="polite">
          {result.should_save ? (
            <>
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold uppercase tracking-wide text-leaf">Confirm</p>
                <span className="rounded-full bg-mint px-2 py-0.5 text-[11px] font-bold text-leaf">
                  {Math.round(result.confidence * 100)}%
                </span>
              </div>
              <p className="mt-2 text-xl font-black">
                {result.customer?.name} · {rupees(result.amount)}
              </p>
              <p className="text-sm font-semibold text-ink/60">
                {result.intent === "add_credit" ? "Naya udhar / credit" : "Payment jama"}
              </p>
              <p className="mt-2 text-sm text-ink/75">{result.reply_text}</p>
              <div className="mt-3 h-2 overflow-hidden rounded-full bg-ink/10">
                <div className="h-full bg-amber transition-all duration-1000" style={{ width: `${(countdown / 3) * 100}%` }} />
              </div>
              <p className="mt-1 text-xs font-semibold text-leaf">Saving automatically in {countdown}s. No tap needed.</p>
              <div className="mt-3 grid grid-cols-2 gap-2">
                <button type="button" onClick={savePending} disabled={busy} className="min-h-[52px] rounded-2xl bg-leaf px-3 text-base font-black text-white disabled:opacity-60">
                  Save now
                </button>
                <button type="button" onClick={cancelPending} className="min-h-[52px] rounded-2xl border-2 border-danger/30 px-3 text-base font-black text-danger">
                  Cancel / Nahi
                </button>
              </div>
            </>
          ) : result.needs_clarification ? (
            <>
              <p className="text-xs font-bold uppercase tracking-wide text-amber">Clarify</p>
              <p className="mt-1 text-lg font-black">{result.clarification?.question}</p>
              <div className="mt-3 grid gap-2">
                {(result.clarification?.options || []).map((option, index) => (
                  <button
                    key={`${option.kind}-${index}`}
                    type="button"
                    onClick={() => chooseOption(option)}
                    disabled={busy}
                    className="min-h-[56px] rounded-2xl bg-leaf px-4 text-base font-black text-white disabled:opacity-60"
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <p className="text-xs font-bold uppercase tracking-wide text-leaf">Info</p>
              <p className="mt-1 text-lg font-black">{result.reply_text}</p>
              {result.data && result.intent === "balance_query" && (
                <p className="mt-2 text-3xl font-black text-leaf">{rupees(result.data.balance)}</p>
              )}
              {result.data && result.intent === "daily_summary" && (
                <div className="mt-2 grid grid-cols-2 gap-2 text-sm font-semibold">
                  <p>Udhar {rupees(result.data.credit_total)}</p>
                  <p>Jama {rupees(result.data.payment_total)}</p>
                </div>
              )}
              {reminder && (
                <div className="mt-3 rounded-2xl bg-mint p-3 text-sm">
                  <p className="font-bold">Reminder draft</p>
                  <p className="mt-1">{reminder.message}</p>
                  <a className="mt-2 inline-block font-bold text-leaf underline" href={reminder.wa_link} target="_blank" rel="noreferrer">
                    Open WhatsApp (you press Send)
                  </a>
                </div>
              )}
              <button type="button" onClick={reset} className="mt-3 min-h-[48px] w-full rounded-2xl border-2 border-ink/15 font-bold">
                Close
              </button>
            </>
          )}
        </section>
      )}

      {!result && (failures >= 2 || manual) && (
        <form onSubmit={saveManual} className="mb-4 rounded-3xl bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <p className="text-sm font-black">Keypad fallback</p>
            <button type="button" onClick={() => setManual(false)} className="text-xs font-bold text-ink/50">
              Hide
            </button>
          </div>
          <label className="mt-3 block text-xs font-bold text-ink/60">Customer</label>
          <select name="customer_id" required className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base">
            {customers.map((customer) => (
              <option key={customer.id} value={customer.id}>
                {customer.name} · {rupees(customer.balance)}
              </option>
            ))}
          </select>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-bold text-ink/60">Amount</label>
              <input name="amount" type="number" min="1" inputMode="numeric" required className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base" />
            </div>
            <div>
              <label className="block text-xs font-bold text-ink/60">Type</label>
              <select name="intent" className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base">
                <option value="add_credit">Udhar</option>
                <option value="record_payment">Jama</option>
              </select>
            </div>
          </div>
          <button type="submit" disabled={busy} className="mt-3 min-h-[52px] w-full rounded-2xl bg-leaf font-black text-white disabled:opacity-60">
            Save entry
          </button>
        </form>
      )}

      <section aria-label="Today entries">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-base font-black">Aaj ki entries</h2>
          <button type="button" onClick={() => refresh().catch((e) => setError(e.message))} className="text-xs font-bold text-leaf">
            Refresh
          </button>
        </div>
        {entries.length === 0 ? (
          <p className="rounded-2xl bg-white p-4 text-sm text-ink/55">No entries yet. Tap the mic and say: “Sharma ji char so pachas udhar”.</p>
        ) : (
          <ul className="space-y-2">
            {entries.map((entry) => (
              <li
                key={entry.id}
                className={`rounded-2xl border bg-white p-3 shadow-sm ${
                  highlight === entry.id ? "border-amber" : "border-transparent"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <p className="font-black">{entry.customer_name}</p>
                    <p className="text-xs text-ink/55">
                      {entry.type === "credit" ? "Udhar" : "Jama"} · {new Date(entry.created_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className={`text-lg font-black ${entry.type === "credit" ? "text-ink" : "text-leaf"}`}>
                      {entry.type === "credit" ? "+" : "−"}
                      {rupees(entry.amount)}
                    </p>
                    <button type="button" onClick={() => undoEntry(entry.id)} className="min-h-[36px] text-xs font-bold text-danger underline">
                      Undo
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
