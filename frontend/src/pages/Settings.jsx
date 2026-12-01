import { useEffect, useState } from "react";
import { api } from "../api.js";
import { loadSettings, saveSettings } from "../settings.js";

export default function Settings() {
  const [form, setForm] = useState(loadSettings);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [installPrompt, setInstallPrompt] = useState(null);

  useEffect(() => {
    const handler = (event) => {
      event.preventDefault();
      setInstallPrompt(event);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  const update = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const install = async () => {
    if (!installPrompt) return;
    installPrompt.prompt();
    await installPrompt.userChoice;
    setInstallPrompt(null);
  };

  const save = () => {
    saveSettings(form);
    setNotice("Settings saved / set ho gayi.");
    setTimeout(() => setNotice(""), 2500);
  };

  const deleteAll = async () => {
    const typed = window.prompt('This deletes all customers, entries and transcripts. Type DELETE to confirm.');
    if (typed !== "DELETE") return;
    setDeleting(true);
    setError("");
    try {
      const body = await api.deleteAll();
      setNotice(`Deleted ${body.deleted.customers} customers and ${body.deleted.entries} entries.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="px-4 pt-5">
      <header className="mb-4">
        <p className="text-xs font-semibold uppercase tracking-widest text-leaf/70">Settings</p>
        <h1 className="text-2xl font-black">Aapki settings</h1>
        <p className="text-sm text-ink/60">Language and voice speed are stored only on this phone.</p>
      </header>

      {notice && <p className="mb-3 rounded-xl bg-mint px-3 py-2 text-sm font-semibold text-leaf">{notice}</p>}
      {error && <p className="mb-3 rounded-xl bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{error}</p>}

      <section className="rounded-3xl bg-white p-4 shadow-sm">
        <label className="block text-sm font-black">Language / भाषा</label>
        <select
          value={form.language}
          onChange={(e) => update("language", e.target.value)}
          className="mt-2 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base"
        >
          <option value="hi">Hindi / हिंदी</option>
          <option value="en">English</option>
        </select>

        <label className="mt-4 block text-sm font-black">Voice speed: {Number(form.rate).toFixed(2)}</label>
        <input
          type="range"
          min="0.7"
          max="1.2"
          step="0.05"
          value={form.rate}
          onChange={(e) => update("rate", Number(e.target.value))}
          className="mt-2 w-full accent-leaf"
        />
        <p className="text-xs text-ink/55">Slower is easier to follow in a noisy shop.</p>

        <div className="mt-4 rounded-xl bg-cream p-3 text-xs text-ink/65">
          <p className="font-bold">Speech-to-text</p>
          <p className="mt-1">Browser mode uses the phone's Web Speech API. Use the hidden /test page when no microphone is available.</p>
          <p className="mt-1">API: {api.base}</p>
        </div>

        <button type="button" onClick={save} className="mt-4 min-h-[52px] w-full rounded-2xl bg-leaf font-black text-white">
          Save settings
        </button>

        {installPrompt && (
          <button
            type="button"
            onClick={install}
            className="mt-2 min-h-[48px] w-full rounded-2xl border border-leaf/30 font-bold text-leaf"
          >
            Install Udhaar on this phone
          </button>
        )}
      </section>

      <section className="mt-4 rounded-3xl border border-danger/20 bg-white p-4">
        <h2 className="text-sm font-black text-danger">Delete my data</h2>
        <p className="mt-1 text-sm text-ink/65">
          Deletes customers, entries and transcript logs from this shop. The demo shop itself stays. Audio is never stored.
        </p>
        <button
          type="button"
          onClick={deleteAll}
          disabled={deleting}
          className="mt-3 min-h-[52px] w-full rounded-2xl border-2 border-danger px-3 font-black text-danger disabled:opacity-60"
        >
          {deleting ? "Deleting..." : "Delete all shop data"}
        </button>
      </section>

      <p className="mt-4 text-center text-xs text-ink/45">
        Udhaar v1.0 · no login · demo data only
      </p>
    </div>
  );
}
