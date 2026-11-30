# Bolti Bahi / Udhaar

Voice-first udhaar (credit) ledger for a busy tea stall. The shopkeeper speaks one sentence; the app records it, reads it back in the same language, saves after a 3-second confirmation, and can undo it.

**Prototype scope:** React + Vite + Tailwind PWA, FastAPI + SQLite + SQLAlchemy, pure-Python parser, 83 passing backend tests. No login. Demo data only.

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

Last verified: **83 passed** (parser: 40 utterances + number/name/language/safety tests; every REST endpoint; reminder wording).

Frontend production check: `cd frontend; npm run build` — verified.

## Demo data

Seed creates one shop (`Chai Corner`) and five clearly fake customers: Sharma, Ramesh, Sunita, Imran, Lakshmi. Phones `9000000001`–`9000000005` are placeholders. There are **no credentials and no demo login** — the prototype has no auth. Add entries by voice or `/test`.

## What works

- Spoken amounts: `sau` 100, `dedh sau` 150, `dhai sau` 250, `saade teen sau` 350, `char so pachas` 450, `four fifty` 450, Devanagari/Roman digits, `2 hazaar`, `12 sau`.
- Fuzzy names: Sharma / Sarma / शर्मा / Sharmaji. Ambiguous names return buttons. Unknown names propose a new customer.
- STT alternatives: different amounts force a clarification; nothing is saved.
- Confidence below 0.70 or missing customer/amount: never saved; asks to repeat.
- Intent buttons when the sentence is unclear. 3-second auto-save with Undo/Nahi.
- Fallback keypad + customer picker after two failures.
- Today cards, customer history, balances, daily summary, reminders with 3 tones + `wa.me` prefilled link (never auto-sent).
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
| POST | `/stt/transcribe` | optional audio adapter endpoint |
| DELETE | `/shop/data?confirm=true` | delete customers, entries, logs |

## Structure

```text
backend/app/        config, db, models, schemas, parser, ledger, reminders, main, stt/
backend/tests/      83 tests
backend/scripts/    evaluate.py, log_session.py
frontend/src/       Home, Customers, Settings, hidden /test, STT/TTS adapters
docs/               deliverables, architecture, privacy, demo script
evals/              CSV templates (no results claimed)
```

## Honest limits (not verified)

- No real shopkeeper interviews were conducted for this build. `docs/DELIVERABLES.md` provides the guide and a traceability rule; every claim still needs a quote.
- No cloud Indic STT is configured. Web Speech availability and Hindi accuracy vary by Android device/browser and were not measured here.
- No deployed URL exists yet. Deployment steps are in the docs; the app has not been run from a public link.
- WhatsApp numbers are fake demo placeholders; `wa.me` opens a draft but sending was not tested against real customers.
- India's DPDP Act applicability was not legally reviewed. Verify the official text; this repo gives no legal conclusion.
- Evaluation numbers are not included. Run `evaluate.py` on your own CSV; do not present the example CSV as evidence.
- **The demo video has not been recorded or uploaded.** A 90-second script and upload checklist are in `docs/DELIVERABLES.md`.
