import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

function rupees(value) {
  return `₹${Number(value || 0).toLocaleString("en-IN")}`;
}

function shortDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

export default function Reminders() {
  const [status, setStatus] = useState(null);
  const [logs, setLogs] = useState([]);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const [nextStatus, nextLogs] = await Promise.all([api.autoReminders(), api.reminderLogs()]);
    setStatus(nextStatus);
    setLogs(nextLogs);
  }, []);

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);

  const run = async () => {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await api.runAutoReminders(true));
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const ageDemoBalance = async () => {
    setBusy(true);
    setError("");
    try {
      await api.ageDemoBalance();
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const toggleConsent = async (customer) => {
    setError("");
    try {
      await api.setConsent(customer.customer_id, !customer.opted_in);
      await load();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="px-4 pt-5">
      <header className="mb-4">
        <p className="text-xs font-semibold uppercase tracking-widest text-leaf/70">WhatsApp</p>
        <h1 className="text-2xl font-black">Auto reminders</h1>
        <p className="text-sm text-ink/60">
          Customers with unpaid udhaar older than {status?.days ?? 30} days get one reminder per month.
        </p>
      </header>

      {error && <p className="mb-3 rounded-xl bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{error}</p>}

      <section className="mb-4 grid grid-cols-3 gap-2">
        <div className="rounded-2xl bg-white p-3 shadow-sm">
          <p className="text-[11px] font-semibold text-ink/55">Mode</p>
          <p className="text-lg font-black capitalize">{status?.mode || "…"}</p>
        </div>
        <div className="rounded-2xl bg-white p-3 shadow-sm">
          <p className="text-[11px] font-semibold text-ink/55">Due</p>
          <p className="text-lg font-black">{status?.due_count ?? 0}</p>
        </div>
        <div className="rounded-2xl bg-leaf p-3 text-white shadow-sm">
          <p className="text-[11px] font-semibold text-white/70">Ready</p>
          <p className="text-lg font-black">{status?.sendable_count ?? 0}</p>
        </div>
      </section>

      {status?.mode === "mock" && (
        <div className="mb-4 rounded-2xl bg-amber/20 p-3 text-sm">
          <p className="font-black">Demo mode</p>
          <p className="mt-1 text-ink/70">
            Reminders are logged here but not sent to real phones. Set <code>WHATSAPP_MODE=cloud</code>{" "}
            with a Meta access token and approved template for live delivery.
          </p>
          <button
            type="button"
            onClick={ageDemoBalance}
            disabled={busy}
            className="mt-2 min-h-[40px] rounded-xl border border-amber/40 bg-white px-3 text-xs font-bold text-ink disabled:opacity-60"
          >
            Demo: age one balance by 35 days
          </button>
        </div>
      )}

      <section className="mb-4 rounded-3xl bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <div>
            <p className="text-sm font-black">This month · {status?.period || "—"}</p>
            <p className="text-xs text-ink/55">Template: {status?.template || "—"}</p>
          </div>
          <span className={`rounded-full px-2 py-1 text-[11px] font-bold ${status?.auto_send ? "bg-mint text-leaf" : "bg-ink/10 text-ink/60"}`}>
            {status?.auto_send ? "Auto ON" : "Manual"}
          </span>
        </div>
        <button
          type="button"
          onClick={run}
          disabled={busy}
          className="mt-3 min-h-[52px] w-full rounded-2xl bg-leaf font-black text-white disabled:opacity-60"
        >
          {busy ? "Sending…" : "Run reminders now"}
        </button>
        {result && (
          <p className="mt-2 rounded-xl bg-mint px-3 py-2 text-sm font-semibold text-leaf">
            {result.sent} sent · {result.failed} failed · {result.skipped} skipped
          </p>
        )}
      </section>

      <section className="mb-4">
        <h2 className="mb-2 text-sm font-black">Customers due</h2>
        {(status?.customers || []).length === 0 ? (
          <p className="rounded-2xl bg-white p-4 text-sm text-ink/55">No unpaid balance older than 30 days.</p>
        ) : (
          <ul className="space-y-2">
            {status.customers.map((customer) => (
              <li key={customer.customer_id} className="rounded-2xl bg-white p-3 shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-black">{customer.name}</p>
                    <p className="text-xs text-ink/55">
                      {rupees(customer.balance)} · {customer.days_pending} days · {shortDate(customer.oldest_credit_at)}
                    </p>
                    <p className="mt-1 text-[11px] text-ink/45">
                      {customer.phone || "No phone"}
                      {customer.already_sent ? " · sent this month" : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleConsent(customer)}
                    className={`min-h-[36px] rounded-full px-3 text-[11px] font-bold ${
                      customer.opted_in ? "bg-mint text-leaf" : "bg-ink/10 text-ink/60"
                    }`}
                  >
                    {customer.opted_in ? "WhatsApp ON" : "Opt in"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-black">Recent sends</h2>
        {logs.length === 0 ? (
          <p className="rounded-2xl bg-white p-4 text-sm text-ink/55">No reminders sent yet.</p>
        ) : (
          <ul className="space-y-1">
            {logs.slice(0, 8).map((log) => (
              <li key={log.id} className="flex items-center justify-between rounded-xl bg-white px-3 py-2 text-sm shadow-sm">
                <span>
                  <span className="font-bold">#{log.customer_id}</span>
                  <span className="ml-2 text-xs text-ink/50">{log.period} · {log.provider}</span>
                </span>
                <span className={`text-xs font-bold ${log.status === "sent" ? "text-leaf" : "text-danger"}`}>
                  {log.status}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
