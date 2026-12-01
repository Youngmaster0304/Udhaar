# Deploy Udhaar

The repo builds as **one Docker service**: FastAPI serves the API and the built React PWA from the same origin. That removes CORS and gives you one URL to share.

## Live: Fly.io

- App: `udhaar-abhinav-jha`
- Organization: `abhinav-jha-335`
- Region: Singapore (`sin`)
- URL: https://udhaar-abhinav-jha.fly.dev
- Data: SQLite on the encrypted Fly volume `udhaar_data`, mounted at `/data`.

The app uses `WHATSAPP_MODE=mock` and runs always-on (`min_machines_running=1`, `auto_stop_machines='off'`) so the in-process scheduler can send automatic reminders at 10:00 IST. `WHATSAPP_AUTO_SEND=true`. In mock mode these sends are recorded but not delivered to WhatsApp; set `WHATSAPP_MODE=cloud` plus Meta credentials to deliver for real. Always-on 1 GB shared Machine costs roughly $5/month against Fly credit.

```powershell
fly deploy --app udhaar-abhinav-jha
fly status --app udhaar-abhinav-jha
fly logs --app udhaar-abhinav-jha
fly secrets list --app udhaar-abhinav-jha
```

Secrets live in Fly, not `fly.toml`. `SARVAM_API_KEY` is already staged and deployed. For live WhatsApp, add `WHATSAPP_ACCESS_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID`, then set `WHATSAPP_MODE=cloud`.

## Alternative: Render Blueprint

1. Push this repo to GitHub.
2. In Render, choose **New → Blueprint** and select the repo. Render reads `render.yaml`.
3. The blueprint creates:
   - a free Postgres database (`udhaar-db`);
   - a free Docker web service (`udhaar`);
   - `SEED_DEMO=true`, `WHATSAPP_MODE=mock`, and the demo shop.
4. Wait for the health check at `/health` to pass, then open the service URL.
5. Add your own secrets in **Environment** (never commit them):
   - `SARVAM_API_KEY` for natural Hindi TTS/STT;
   - `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, and `WHATSAPP_MODE=cloud` only after the Meta template is approved.
6. Set a custom domain in Render if you have one.

### Demo flow after deploy

- Home: speak an entry or open `/test`.
- Customers: add a customer, toggle WhatsApp consent.
- Yaad: in mock mode, use **Demo: age one balance by 35 days**, then **Send now** to see the deduplication and audit log.

## Alternative: split frontend and backend

Use this only if you need a CDN-hosted frontend.

- Backend on Render/Railway/Fly with `backend` as the root. Start command:
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Frontend on Vercel/Netlify with `frontend` as the root. Build `npm run build`, output `dist`.
- Set `VITE_API_URL=https://YOUR-API-HOST` **before** the frontend build.
- Set backend `FRONTEND_ORIGINS=https://YOUR-FRONTEND-HOST`.
- If you use Postgres, set `DATABASE_URL`; SQLite on ephemeral hosts loses data on restart.

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | production | Postgres URL. Render's `postgres://` form is normalized automatically. |
| `SEED_DEMO` | no | `true` creates the demo shop and five fake customers. |
| `FRONTEND_ORIGINS` | split deploys | Comma-separated allowed origins for CORS. |
| `SARVAM_API_KEY` | no | Enables natural Sarvam TTS (and cloud STT when configured). |
| `STT_PROVIDER` | no | `mock`, `browser`, or `sarvam`. Browser STT is used by default in the PWA. |
| `WHATSAPP_MODE` | no | `mock` (default), `cloud`, or `off`. |
| `WHATSAPP_ACCESS_TOKEN` | cloud only | Meta permanent token. Never commit. |
| `WHATSAPP_PHONE_NUMBER_ID` | cloud only | Meta WhatsApp phone number id. |
| `WHATSAPP_TEMPLATE_NAME` | cloud only | Approved utility template name. |
| `WHATSAPP_AUTO_SEND` | no | `true` runs the in-process daily scheduler at 10:00 IST. |
| `WHATSAPP_REQUIRE_CONSENT` | no | Keep `true`; reminders only go to opted-in customers. |

## Important limits

- Render free web services sleep. The in-process WhatsApp scheduler only runs while the service is awake. For reliable automatic reminders use an always-on plan or an external cron that calls `POST /reminders/auto/run?confirm=true`.
- Free Postgres may expire. Attach a paid database or back up data before the expiry date.
- Real WhatsApp delivery requires an approved Meta template and valid credentials. `mock` mode sends nothing.
- This prototype has no login. Anyone with the URL can read and change the demo ledger. Add authentication before using real customer data.
- The Sarvam key previously pasted into chat should be rotated before production.
