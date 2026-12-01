# Udhaar

Voice-first credit ledger for a busy tea stall. The shopkeeper speaks one sentence; the app records it, reads it back in the same language, saves after a 3-second confirmation, and can undo it.

**Scope:** React + Vite + Tailwind PWA, FastAPI + SQLite/Postgres + SQLAlchemy, pure-Python parser, automatic WhatsApp reminders, 86 passing backend tests. Single-service Docker deploy. No login. Demo data only.

## Run in one command (Windows)

```powershell
cd C:\Users\Abhinav\udhaar
.\run.ps1
```

Open http://localhost:5173. The API runs at http://127.0.0.1:8000 (docs at `/docs`).
Without a microphone, open http://localhost:5173/test.

### Manual run

```powershell
# Terminal 1
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py

# Terminal 2
cd frontend
npm install
npm run dev
```

If Windows blocks the script: `powershell -ExecutionPolicy Bypass -File .\run.ps1`.

## Test

```powershell
cd backend
python -m pytest -q
```

Last verified: **86 passed** (parser: 40 utterances + number/name/language/safety tests; every REST endpoint; reminder wording; monthly WhatsApp deduplication and consent).

Frontend production check: `cd frontend; npm run build` — verified.

## Deploy on the web

**Live on Fly.io:** https://udhaar-abhinav-jha.fly.dev

The repo builds as one Docker service: FastAPI serves the API and the built PWA from the same origin. Fly runs it in the `abhinav-jha-335` organization on a 1 GB volume-backed Machine in Singapore. A Render Blueprint is included as an alternative.

```powershell
fly deploy --app udhaar-abhinav-jha
fly status --app udhaar-abhinav-jha
fly logs --app udhaar-abhinav-jha
```

Full steps, environment variables, split-deployment notes, and limits: [`DEPLOY.md`](DEPLOY.md).

Local production check:

```powershell
docker build -t udhaar .
docker run --rm -p 8000:8000 -e SEED_DEMO=true udhaar
# open http://localhost:8000
```

## Demo data

Seed creates one shop (`Chai Corner`) and five clearly fake customers: Sharma, Ramesh, Sunita, Imran, Lakshmi. Phones `9000000001`–`9000000005` are placeholders. There are **no credentials and no demo login** — the prototype has no auth. Add entries by voice or `/test`.

## Automatic WhatsApp reminders

The `Yaad` tab sends one payment reminder per customer per month when **all** of these are true:

- balance is above zero, and the oldest active credit is at least `WHATSAPP_REMINDER_DAYS` old (default 30);
- the customer has a valid phone and `whatsapp_opt_in` is true (toggle in Customers);
- no `sent` reminder exists for that customer in the current month.

The in-process scheduler runs daily at `WHATSAPP_SEND_HOUR_IST` (default 10:00 IST) when `WHATSAPP_AUTO_SEND=true`. The same screen has a manual **Send now** button and shows the audit log.

### Modes

| Mode | Behaviour |
|---|---|
| `mock` (default) | Writes a `sent` row with a fake `mock-...` id. No message leaves the machine. |
| `cloud` | Calls Meta WhatsApp Business Cloud API with an approved template. Needs credentials. |
| `off` | Disables sending. |

### Live Cloud API setup

1. Create a Meta app with the WhatsApp product, add a business phone number, and get the **phone number id** and a permanent access token.
2. Create and get approval for a **utility** template. The backend sends three body parameters in this order: customer name, `₹amount`, shop name. Example body:
   `Namaste {{1}}, {{3}} par ₹{{2}} udhaar baaki hai. Kripya jaldi jama karein. Dhanyavaad.`
3. Match `WHATSAPP_TEMPLATE_NAME`, `WHATSAPP_TEMPLATE_LANG_HI`, and `WHATSAPP_TEMPLATE_LANG_EN` to the approved template. The English template is used for customers whose language is `en`.
4. Set `WHATSAPP_MODE=cloud`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, and keep `WHATSAPP_REQUIRE_CONSENT=true`.
5. Restart the API, open `Yaad`, and use **Send now** for a controlled test before enabling `WHATSAPP_AUTO_SEND=true`.

Real delivery depends on Meta template approval, the customer's WhatsApp availability, and WhatsApp policy. The repo cannot verify delivery without real credentials; `mock` mode only proves the scheduling, consent, and deduplication logic.

## What works

- Spoken amounts: `sau` 100, `dedh sau` 150, `dhai sau` 250, `saade teen sau` 350, `char so pachas` 450, `four fifty` 450, Devanagari/Roman digits, `2 hazaar`, `12 sau`.
- Fuzzy names: Sharma / Sarma / शर्मा / Sharmaji. Ambiguous names return buttons. Unknown names propose a new customer.
- STT alternatives: different amounts force a clarification; nothing is saved.
- Confidence below 0.70 or missing customer/amount: never saved; asks to repeat.
- Intent buttons when the sentence is unclear. 3-second auto-save with Undo/Nahi.
- Fallback keypad + customer picker after two failures.
- Today cards, customer history, balances, daily summary, manual reminder drafts with 3 tones + `wa.me` link.
- Automatic monthly WhatsApp reminders for balances older than 30 days; one row per customer per month, opt-in required, `mock` by default.
- Privacy: no audio stored; transcript-only logs; delete-all endpoint and Settings button.
- STT adapter interface (`backend/app/stt/`) with mock, browser, cloud stubs.

## Main API

| Method | Path | Purpose |
|---|---|---|
| POST | `/parse` | transcript + alternatives -> intent/customer/amount/safety decision |
| POST | `/entries` | save credit/payment (rejects confidence < 0.70) |
| POST | `/entries/{id}/undo` | reverse an entry |
| GET | `/customers` | list + balances |
| GET | `/customers/{id}/balance` | balance breakdown |
| GET | `/customers/{id}/entries` | history |
| POST | `/customers` | add customer |
| GET | `/summary/today` | today's totals + cards |
| POST | `/reminders/draft` | polite message + wa.me link |
| GET | `/reminders/auto` | eligibility, mode, due list, monthly status |
| POST | `/reminders/auto/run?confirm=true` | send eligible reminders now |
| GET | `/reminders/logs` | reminder audit log |
| POST | `/customers/{id}/consent` | enable/disable WhatsApp opt-in |
| POST | `/stt/transcribe` | optional audio adapter endpoint |
| DELETE | `/shop/data?confirm=true` | delete customers, entries, logs |

## Structure

```text
backend/app/        config, db, models, schemas, parser, ledger, reminders, whatsapp, main, stt/
backend/tests/      86 tests
backend/scripts/    evaluate.py, log_session.py
frontend/src/       Home, Customers, Reminders, Settings, hidden /test, STT/TTS adapters
docs/               deliverables, architecture, privacy, demo script
Dockerfile          single-service build (PWA + API)
fly.toml            live Fly.io config (sin, volume, health check)
render.yaml         Render Blueprint alternative (web service + Postgres)
DEPLOY.md           deployment and environment guide
evals/              CSV templates (no results claimed)
```

## Honest limits (not verified)

- No real shopkeeper interviews were conducted for this build. `docs/DELIVERABLES.md` provides the guide and a traceability rule; every claim still needs a quote.
- No cloud Indic STT is configured. Web Speech availability and Hindi accuracy vary by Android device/browser and were not measured here.
- The public Fly URL is live, but there is no login or production auth; do not put real customer data on it yet. Real-device noise accuracy remains unmeasured.
- WhatsApp numbers are fake demo placeholders. `mock` mode was tested end-to-end; real Cloud API delivery was not tested because no Meta credentials or approved template exist here. `wa.me` drafts are still manual.
- India's DPDP Act applicability was not legally reviewed. Verify the official text; this repo gives no legal conclusion.
- Evaluation numbers are not included. Run `evaluate.py` on your own CSV; do not present the example CSV as evidence.
- **The demo video has not been recorded or uploaded.** A 90-second script and upload checklist are in `docs/DELIVERABLES.md`.
