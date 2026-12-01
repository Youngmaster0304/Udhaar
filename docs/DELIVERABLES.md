# Udhaar — deliverables

Everything below is a template or method. No interview statistics, legal conclusions, or evaluation results are invented.

---

## 1. Interview guide (10 questions, Hindi + English)

Ask one at a time. Do not lead. Write exact words, not summaries. Get permission before recording.

1. **आप आज किसका उधार कैसे लिखते हैं?** / How do you record credit today?
2. **पिछले हफ्ते कितनी बार उधार लिखना भूल गए?** / How often last week did you forget to write an entry? (Ask for a number and an example.)
3. **कौन-सी एंट्री सबसे ज़्यादा छूटती है — नाम, रकम, या तारीख?** / Which part gets missed most — name, amount, or date?
4. **जब किसी का पैसा बाकी हो, तो आप कैसे याद दिलाते हैं?** / How do you remind someone who owes money?
5. **पैसा मांगते समय आप क्या कहते हैं? क्या कभी शर्म आती है?** / What do you say when asking? Does it ever feel awkward?
6. **आपने खाते के लिए क्या-क्या आज़माया — कॉपी, ऐप, WhatsApp, कुछ और? क्यों छोड़ा?** / What have you tried — notebook, app, WhatsApp — and why did you stop?
7. **आपका फोन कौन-सा है, और दिन में कितनी बार उस पर WhatsApp voice note भेजते हैं?** / Which phone, and how many WhatsApp voice notes do you send in a day?
8. **दुकान पर ग्राहक के सामने फोन से बोलेंगे? क्या रोकता है?** / Would you speak to a phone in front of customers? What would stop you?
9. **शोर में, या नाम ठीक से याद न आने पर, ऐप को क्या करना चाहिए?** / In noise, or when the name is unclear, what should the app do?
10. **अगर ऐप गलत एंट्री लिख दे, तो आप उसे कैसे ठीक करेंगे?** / If it saves a wrong entry, how would you fix it?

Follow-ups that are allowed: “पिछली बार कब?”, “कितना?”, “फिर क्या हुआ?” / “When exactly?”, “How much?”, “What happened next?”

### One-page note template (copy per interview)

```text
Interview #: ___     Date: ___     Place: ___     Language: ___
Shop type: ___      Years running: ___      Phone: ___
Consent to notes: yes/no    Consent to audio: yes/no

Q1 current method:
  exact quote:
  concrete numbers/dates:
Q2 forgotten entries:
  exact quote:
  number given:
Q3 most-missed field:
  exact quote:
Q4 reminder habit:
  exact quote:
Q5 discomfort:
  exact quote (mark if paraphrased):
Q6 things tried / abandoned:
  exact quote:
Q7 phone + WhatsApp voice-note habit:
  exact quote:
  device:
Q8 speaking in front of customers:
  exact quote:
Q9 noise / unclear name expectation:
  exact quote:
Q10 correction expectation:
  exact quote:

Observations (separate from quotes): ___
Researcher interpretation (separate): ___
Open questions: ___
```

### Summarise 5 interviews into a problem statement

1. Transcribe only the exact quotes into a table: `participant | question | exact quote | number/date mentioned`.
2. Tag each quote with one theme: current method, forgotten entry, reminder discomfort, phone habit, trust/correction.
3. Count themes across **the five interviews only**. Say “3 of 5 interviewees said…” only if three distinct notes contain a quote. Never round up or generalise to “most shopkeepers”.
4. Write the problem statement in this shape:
   > For [5 interviewed tea-stall shopkeepers in X], credit is tracked by [method from quotes], and [specific failure] happens [frequency from quotes]. They currently chase dues by [method], but [friction from quotes]. They would/would not speak an entry in front of customers because [quote].
5. Attach a **claim -> quote ID** table. Delete any claim without a quote.
6. Mark everything else as a hypothesis to test, not a finding.

Rule: **one claim, one quote ID, one participant.** If a sentence has no quote ID, remove it.

---

## 2. Architecture

### Component diagram

```mermaid
flowchart LR
  U[Shopkeeper] -->|voice| PWA[React PWA<br/>Web Speech STT + speechSynthesis]
  PWA -->|transcript + alternatives| API[FastAPI /parse]
  API --> P[Parser<br/>numbers, intent, fuzzy names, confidence]
  P --> DB[(SQLite / Postgres<br/>SQLAlchemy)]
  PWA -->|confirm| E[POST /entries]
  E --> DB
  PWA -->|undo| UNDO[POST /entries/id/undo]
  UNDO --> DB
  PWA -->|summary/balance| R[GET /summary/today, /customers]
  R --> DB
  PWA -->|manual reminder draft| REM[POST /reminders/draft]
  REM --> WA[wa.me link<br/>shopkeeper presses Send]
  API -->|daily at 10 IST| AUTO[reminder scheduler<br/>mock | Cloud API]
  AUTO --> DB
  API -. optional audio .-> STT[STT adapter<br/>mock | browser | cloud]
```

### Voice flow

`tap mic -> record -> STT (top 3 alternatives) -> /parse -> validate -> speak confirmation -> 3s auto-save -> /entries -> undo available`

Safety gates: low confidence (<0.70), missing/ambiguous amount, missing/ambiguous customer, alternative disagreement, unknown intent. Every gate returns buttons; nothing is saved.

### SQL tables

- `shops(id, name, name_hi, language, created_at)`
- `customers(id, shop_id, name, name_hi, phone, language, whatsapp_opt_in, created_at)`
- `entries(id, shop_id, customer_id, kind credit|payment, amount, status active|undone, source voice|keypad, transcript, confidence, created_at, undone_at)`
- `reminder_logs(id, shop_id, customer_id, period YYYY-MM, phone, balance, status sent|failed, provider mock|cloud, provider_message_id, error, created_at, sent_at)`; unique `(customer_id, period)`
- `utterance_logs(id, shop_id, transcript, alternatives JSON, confidence, was_corrected, intent, customer_id, amount, saved, created_at)`

### REST request/response (abridged)

```json
POST /parse
{"transcript":"Sarma ji char so pachas udhar","confidence":0.88,
 "alternatives":[{"transcript":"...","confidence":0.8}]}
-> {"intent":"add_credit","customer":{"id":1,"name":"Sharma","score":0.95},
    "amount":450,"confidence":0.88,"should_save":true,"needs_clarification":false,
    "reply_text":"Theek hai: Sharma ka ₹450 udhar likh diya.","reply_lang":"hi"}

POST /entries
{"intent":"add_credit","customer_id":1,"amount":450,"confidence":0.88,
 "transcript":"...","alternatives":[],"source":"voice"}
-> 201 {"id":1,"customer_name":"Sharma","type":"credit","amount":450,
        "status":"active","balance_after":450,...}
```

Other endpoints: `POST /entries/{id}/undo`, `GET /customers`, `GET /customers/{id}/balance`, `GET /customers/{id}/entries`, `GET /summary/today`, `POST /reminders/draft`, `POST /customers`, `DELETE /shop/data?confirm=true`. Full schema at `/docs`.

### STT adapter

```python
class STTAdapter(ABC):
    async def transcribe(self, audio: bytes, language="auto", hint=None) -> STTResult: ...
```

Implementations: `MockSTT`, `BrowserSTT` (client-side note), `CloudSTT` (stub). Select with `STT_PROVIDER=mock|browser|cloud`.

### Three riskiest parts first

1. **Noisy, accented, mixed-language STT accuracy.** A wrong number is worse than no entry. Mitigation: top-3 alternatives, confidence gate, read-back.
2. **Fuzzy names.** "Sharma/Sarma/शर्मा" must match, but "Sunita/Sunil" must not be silently merged. Mitigation: conservative threshold + explicit candidate buttons.
3. **Three-day scope vs. trust.** Voice, parser, undo, reminders, privacy, tests. Mitigation: mock STT, SQLite, no auth, one shop, transcript-only logs.

---

## 3. Evaluation harness

```powershell
cd backend
python scripts/evaluate.py --csv ../evals/utterances.example.csv --out ../evals/results.md
```

CSV: `utterance, intent, customer, amount, confidence, alt1, alt2`. It prints intent/amount/name accuracy, clarification rate and every failure. It only uses the rows you provide. The example CSV is a fixture, **not** a result.

Real session log:

```powershell
python scripts/log_session.py --noise high --speaker shopkeeper --device "Android Chrome" `
  --utterance "Sarma ji char so pachas udhar" --intent add_credit --amount 450 `
  --intent-correct yes --amount-correct yes --name-correct yes --clarification no
```

Then report only the count in `evals/sessions.csv`, e.g. “amount correct X of Y in high noise”, with device and speaker noted.

No results table is included because no user data was supplied.

---

## 4. Privacy and safety note

**Stored:** shop name, customer name/optional phone, entries, transcript text, alternatives, confidence, correction flag. **Not stored:** audio. Browser speech is converted on-device; the server receives text. The optional `/stt/transcribe` endpoint receives audio in memory and stores none.

**Retention:** audio 0 seconds; transcripts + entries until the shopkeeper deletes them. Logs are for correction/quality only.

**Protection:** local SQLite in this prototype; no cloud sync; no API keys in code; CORS restricted to configured origins. **Prototype gap:** no login/authorisation, so anyone with the URL can read the demo ledger. Add auth before real customer data.

**Deletion:** Settings -> “Delete all shop data” calls `DELETE /shop/data?confirm=true`, removing customers, entries and transcript logs. The shop row remains.

**Consent screen (simple Hindi):**
> यह ऐप आपकी आवाज़ सुनकर उधार लिखता है। आवाज़ रिकॉर्ड सेव नहीं होती; केवल लिखा हुआ टेक्स्ट और एंट्री सेव होती है। आप बाद में सेटिंग्स से सारा डेटा मिटा सकते हैं। जारी रखने के लिए “हाँ, समझ गया” दबाएँ।

**Consent screen (English):**
> This app listens to record credit. Audio is not saved; only the transcript and entry are stored. You can delete all your data in Settings. Tap “Yes, I understand” to continue.

**India:** the Digital Personal Data Protection Act, 2023 may apply to customer names and balances. This note is not legal advice or a conclusion. Verify scope, consent, notice, retention and breach duties against the official Act text and ask a qualified adviser before production.

**Manual reminders:** draft only, 3 tones, amount + shop name + customer name; no shaming, no extra facts, WhatsApp opened by the shopkeeper who presses Send.

**Automatic reminders:** opt-in only; a customer is due when balance > 0 and the oldest active credit is at least 30 days old; one reminder per customer per month, enforced by `reminder_logs` unique `(customer_id, period)`. Default mode is `mock`, which records a fake `sent` row and sends nothing. `cloud` mode uses Meta's WhatsApp Business Cloud API with an approved utility template (parameters in order: name, `₹amount`, shop). The scheduler runs daily at 10:00 IST only when `WHATSAPP_AUTO_SEND=true`; the `Yaad` tab also has a manual Send now. No delivery claim is made without Meta credentials and template approval.

---

## 5. Deployment (free tier) and demo

Live on Fly.io: **https://udhaar-abhinav-jha.fly.dev** (organization `abhinav-jha-335`, region `sin`). The repo builds as one Docker service (`Dockerfile`, `fly.toml`, `DEPLOY.md`): FastAPI serves the built PWA and API on one origin. Data is SQLite on the encrypted Fly volume `udhaar_data` at `/data`.

1. Push this repo to GitHub.
2. `fly deploy --app udhaar-abhinav-jha`.
3. Secrets live in Fly: `SARVAM_API_KEY` is deployed; add Meta WhatsApp variables only after template approval.
4. Open the service URL on an Android phone in Chrome; test the mic and `/test`.
5. No demo login exists. Say “open the link; demo shop and five seeded customers are already there.”
6. Exercise: one voice entry, one clarification, undo, summary, manual reminder, and the `Yaad` automatic-reminder screen (mock mode).

The Machine runs always-on (`min_machines_running=1`, auto-stop off), and the in-process scheduler runs with `WHATSAPP_AUTO_SEND=true` at 10:00 IST. In mock mode sends are recorded but not delivered; switch to `WHATSAPP_MODE=cloud` with Meta credentials for real delivery. Always-on 1 GB shared Machine costs roughly $5/month against Fly credit. A Render Blueprint and split Vercel deployment notes are also in `DEPLOY.md`.

### 90-second video script

- **0–8s (problem, one quote):** Show a tea stall. On-screen quote from your interview, verbatim, with “— Interview #, date”. If you have no quote, say “I have not interviewed yet” and do not invent one.
- **8–20s:** Open the PWA. Tap the big mic. Say “Sarma ji char so pachas udhar.” Show live transcript.
- **20–32s:** Confirmation card: Sharma, ₹450, spoken read-back, 3-second bar. Let it save. Show “Theek hai, likh diya” and the card.
- **32–44s (noise):** Play shop noise. Say an ambiguous amount/name so the app shows two big buttons. Tap the right one.
- **44–54s (undo):** Tap Undo on the new card; balance returns.
- **54–70s (summary):** Say “aaj ka hisab batao” or open Customers; show today totals and a balance.
- **70–82s (manual reminder):** Open Sharma, draft gentle reminder, show message + WhatsApp button. Say “I press Send for this manual draft.”
- **82–90s (automatic reminder):** Open `Yaad`, show “Balances older than 30 days”, consent toggle, and the mock log. Say “Mock mode records it; live mode needs Meta credentials and an approved template.” Then “Audio is not stored; transcripts can be deleted in Settings. Tests: 86 passing.” End card with repo link.

**YouTube upload (manual, not done here):** record vertically on the Android phone / screen recorder, upload via YouTube Studio, set “Not made for kids”, paste the script as description, add chapters at the timestamps above, copy the unlisted/public link into the submission.

### Submission write-up template

```text
Problem: [one sentence, with interview quote ID]
User: [trade, place, language, from 5 interviews]
Solution: voice entry -> read-back -> 3s confirm -> undo; manual reminder drafts plus opt-in monthly automatic reminders (mock by default).
Noise/accents/mixed language: confidence gate, top-3 alternatives, explicit buttons,
  fuzzy matching tested on Sharma/Sarma/शर्मा; no claim yet about real noisy accuracy.
Evidence: [paste interview quote IDs]; [paste evaluate.py rows/accuracy]; [paste session logs].
Risks: STT accuracy, wrong-name merges, prototype has no auth, SQLite on free hosting.
Next: 5 more interviews, cloud Indic STT benchmark, auth, retention policy review.
```

Every bracket must be filled from your notes/tests. If it is empty, remove the claim.

---

## 6. What could not be verified

- Real interviews, quotes, frequencies, or shopkeeper willingness.
- Hindi/English accuracy of Web Speech on a real Android phone in noise.
- Cloud STT quality or cost (not configured).
- Production authentication and access control (the live Fly URL is public and has no login).
- Real WhatsApp Cloud API delivery (no Meta credentials or approved template; mock mode only).
- Legal applicability of India's DPDP Act (not reviewed by a lawyer).
- Evaluation results (no user CSV supplied).
- The demo video (script only; not recorded or uploaded).
