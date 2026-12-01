import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { loadSettings } from "../settings.js";

function rupees(value) {
  return `₹${Number(value || 0).toLocaleString("en-IN")}`;
}

export default function Customers() {
  const [settings] = useState(loadSettings);
  const [customers, setCustomers] = useState([]);
  const [selected, setSelected] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [tone, setTone] = useState("gentle");
  const [language, setLanguage] = useState(settings.language);
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState(false);

  const reload = useCallback(async () => {
    const rows = await api.customers();
    setCustomers(rows);
    return rows;
  }, []);

  useEffect(() => {
    reload().catch((e) => setError(e.message));
  }, [reload]);

  const open = async (customer) => {
    setSelected(customer);
    setDraft(null);
    setNotice("");
    try {
      setHistory(await api.history(customer.id));
    } catch (e) {
      setError(e.message);
    }
  };

  const makeReminder = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    setDraft(null);
    try {
      const body = await api.reminder({
        customer_id: selected.id,
        tone,
        language,
      });
      setDraft(body);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const toggleConsent = async () => {
    if (!selected) return;
    setError("");
    try {
      const updated = await api.setConsent(selected.id, !selected.whatsapp_opt_in);
      setSelected(updated);
      await reload();
    } catch (e) {
      setError(e.message);
    }
  };

  const addCustomer = async (event) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.addCustomer({
        name: String(form.get("name") || "").trim(),
        phone: String(form.get("phone") || "").trim() || null,
        language: form.get("language"),
        whatsapp_opt_in: form.get("whatsapp_opt_in") === "on",
      });
      formElement.reset();
      setNotice("Customer added / customer jud gaya.");
      await reload();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="px-4 pt-5">
      <header className="mb-4">
        <p className="text-xs font-semibold uppercase tracking-widest text-leaf/70">Khata / Ledger</p>
        <h1 className="text-2xl font-black">Customers</h1>
        <p className="text-sm text-ink/60">Tap a name for history. Balances update after every entry.</p>
      </header>

      {error && <p className="mb-3 rounded-xl bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{error}</p>}
      {notice && <p className="mb-3 rounded-xl bg-mint px-3 py-2 text-sm font-semibold text-leaf">{notice}</p>}

      <ul className="mb-4 space-y-2">
        {customers.map((customer) => (
          <li key={customer.id}>
            <button
              type="button"
              onClick={() => open(customer)}
              className={`flex w-full items-center justify-between gap-3 rounded-2xl border p-3 text-left shadow-sm ${
                selected?.id === customer.id ? "border-leaf bg-mint" : "border-transparent bg-white"
              }`}
            >
              <span>
                <span className="block font-black">{customer.name}</span>
                <span className="block text-xs text-ink/55">{customer.name_hi || customer.language.toUpperCase()}</span>
              </span>
              <span className={`text-lg font-black ${customer.balance > 0 ? "text-ink" : "text-leaf"}`}>
                {rupees(customer.balance)}
              </span>
            </button>
          </li>
        ))}
        {customers.length === 0 && (
          <li className="rounded-2xl bg-white p-4 text-sm text-ink/55">No customers. Add one below.</li>
        )}
      </ul>

      {selected && (
        <section className="mb-4 rounded-3xl bg-white p-4 shadow-sm">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-leaf">Customer</p>
              <h2 className="text-xl font-black">{selected.name}</h2>
              <p className="text-sm text-ink/60">{selected.name_hi}</p>
            </div>
            <p className="text-2xl font-black text-leaf">{rupees(selected.balance)}</p>
          </div>
          <button
            type="button"
            onClick={toggleConsent}
            className={`mt-3 min-h-[40px] rounded-full px-3 text-xs font-bold ${
              selected.whatsapp_opt_in ? "bg-mint text-leaf" : "bg-ink/10 text-ink/60"
            }`}
          >
            {selected.whatsapp_opt_in ? "Automatic WhatsApp reminders ON" : "Enable WhatsApp reminders"}
          </button>

          <h3 className="mt-4 text-sm font-black">History</h3>
          {history.length === 0 ? (
            <p className="mt-1 text-sm text-ink/55">No entries yet.</p>
          ) : (
            <ul className="mt-2 space-y-1">
              {history.map((entry) => (
                <li key={entry.id} className="flex items-center justify-between rounded-xl bg-cream px-3 py-2 text-sm">
                  <span>
                    {entry.type === "credit" ? "Udhar" : "Jama"}
                    <span className="ml-2 text-xs text-ink/50">
                      {new Date(entry.created_at).toLocaleDateString("en-IN")}
                    </span>
                  </span>
                  <span className="font-black">
                    {entry.type === "credit" ? "+" : "−"}
                    {rupees(entry.amount)}
                  </span>
                </li>
              ))}
            </ul>
          )}

          <h3 className="mt-4 text-sm font-black">Reminder</h3>
          <div className="mt-2 grid gap-2">
            <div className="grid grid-cols-3 gap-2">
              {["gentle", "firm", "festival"].map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => setTone(option)}
                  className={`min-h-[44px] rounded-xl px-2 text-xs font-bold capitalize ${
                    tone === option ? "bg-leaf text-white" : "border border-ink/15"
                  }`}
                >
                  {option === "gentle" ? "Gentle" : option === "firm" ? "Firm" : "Festival"}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2">
              {["hi", "en"].map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => setLanguage(option)}
                  className={`min-h-[44px] rounded-xl px-2 text-xs font-bold ${
                    language === option ? "bg-leaf text-white" : "border border-ink/15"
                  }`}
                >
                  {option === "hi" ? "Hindi" : "English"}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={makeReminder}
              disabled={busy || selected.balance <= 0}
              className="min-h-[52px] rounded-2xl bg-amber font-black text-ink disabled:opacity-50"
            >
              Draft reminder
            </button>
          </div>
          {selected.balance <= 0 && <p className="mt-2 text-xs text-ink/55">No pending balance, so no reminder.</p>}
          {draft && (
            <div className="mt-3 rounded-2xl bg-mint p-3">
              <p className="text-sm">{draft.message}</p>
              <a
                href={draft.wa_link}
                target="_blank"
                rel="noreferrer"
                className="mt-2 inline-flex min-h-[44px] items-center font-bold text-leaf underline"
              >
                Open WhatsApp (you press Send)
              </a>
              <p className="mt-1 text-[11px] text-ink/55">Never sent automatically.</p>
            </div>
          )}
        </section>
      )}

      <form onSubmit={addCustomer} className="rounded-3xl bg-white p-4 shadow-sm">
        <h2 className="text-sm font-black">Add customer</h2>
        <label className="mt-3 block text-xs font-bold text-ink/60">Name</label>
        <input name="name" required maxLength={120} className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base" />
        <label className="mt-3 block text-xs font-bold text-ink/60">Phone (optional, for WhatsApp)</label>
        <input name="phone" inputMode="tel" maxLength={20} className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base" />
        <label className="mt-3 block text-xs font-bold text-ink/60">Language</label>
        <select name="language" defaultValue={settings.language} className="mt-1 w-full rounded-xl border border-ink/20 bg-cream px-3 py-3 text-base">
          <option value="hi">Hindi</option>
          <option value="en">English</option>
        </select>
        <label className="mt-3 flex items-start gap-2 text-sm font-semibold text-ink/70">
          <input type="checkbox" name="whatsapp_opt_in" className="mt-1 h-4 w-4 accent-leaf" />
          <span>Customer agreed to automatic WhatsApp payment reminders.</span>
        </label>
        <button type="submit" disabled={busy} className="mt-3 min-h-[52px] w-full rounded-2xl bg-leaf font-black text-white disabled:opacity-60">
          Add customer
        </button>
      </form>
    </div>
  );
}
