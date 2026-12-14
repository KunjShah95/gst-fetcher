# GST Fetcher

Enter a GST number (GSTIN) and get the company's full registration details —
legal name, trade name, status, taxpayer type, registration date, address,
PAN/state decode, plus profile (constitution, nature of business,
jurisdictions, e-invoice status, additional places of business) — fetched
live from the GST network via [gstinapi.in](https://www.gstinapi.in/).

## Quick start (Windows)

1. Paste your API key into `.env` (see below) — never commit this file.
2. Double-click `run.bat` (or run the commands under "Manual start").
3. Open http://127.0.0.1:8000

## API key setup

1. Sign up / log in at https://www.gstinapi.in/register
2. Go to **API Keys** in the dashboard, create a key (starts with `gak_...`).
   New accounts get up to 75 free credits; credits never expire.
3. Open `.env` in this folder and replace the placeholder:

   ```
   GSTINAPI_API_KEY=gak_your_real_key_here
   ```

4. Restart the server. The page banner should say **Live mode**.
   - Keep the key only in `.env` (git-ignored). Never paste it in chat,
     frontend code, or a commit. If leaked, revoke it in the dashboard
     and create a new one.

Until a usable key is present the app runs in clearly-labelled **demo mode**
with sample data, so the UI can be tested without spending credits.
Force demo mode any time with `GST_FETCHER_DEMO=1` in `.env`.

## Manual start

```powershell
pip install -r requirements.txt
python -m uvicorn main:app --app-dir app --host 127.0.0.1 --port 8000
```

## How it works

```
Browser (static/index.html) --> FastAPI (app/main.py) --> https://gstinapi.in/v1/gstin/{gstin}
                                      |                        header: x-api-key: gak_...
                                      +-- offline format + mod-36 check-digit validation first
                                          (app/validation.py) -- typos never reach the API,
                                          so they never spend a credit
```

Provider call (1 credit per successful lookup; failed/not-found calls free):

```
GET https://gstinapi.in/v1/gstin/33AAACC1206D1ZN?include=profile
x-api-key: gak_...
```

`?include=profile` adds constitution, jurisdictions, nature of business,
e-invoice status and additional addresses at **no extra credit**.

## App endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Web UI |
| `GET /api/health` | Live/demo mode + masked key preview |
| `GET /api/gst/{gstin}?profile=true` | Company details (main lookup) |
| `GET /api/gst/{gstin}/returns?fy=2025-26` | GSTR filing history (1 credit live) |
| `GET /api/gst/{gstin}/compliance?fy=2025-26` | Filing compliance summary (1 credit live) |
| `GET /api/stats` | Your key's usage today (free) |

Try it without spending credits: the sandbox GSTIN **`00AAAAA0000A1ZT`**
returns a fixed test record free with any valid key (use the
"Try sandbox GSTIN" button).

Example:

```powershell
curl http://127.0.0.1:8000/api/gst/00AAAAA0000A1ZT
curl "http://127.0.0.1:8000/api/gst/33AAACC1206D1ZN/returns?fy=2025-26"
```

## Sample provider response

```json
{
  "success": true,
  "gstin": "33AAACC1206D1ZN",
  "credits_remaining": 96,
  "data": {
    "legal_name": "CENTRAL WAREHOUSING CORPORATION",
    "trade_name": "CENTRAL WAREHOUSING CORPORATION",
    "status": "Active",
    "taxpayer_type": "Regular",
    "registration_date": "2017-07-01",
    "address": "No.4, Thiruvalar Illam, North Avenue, Srinagar Colony, Saidapet, Chennai",
    "pincode": "600015",
    "address_details": { "building_name": "...", "street": "...", "city": "...", "state": "...", "pincode": "600015" }
  }
}
```

## Errors handled

400 invalid format (not charged) · 401 bad key · 402 out of credits ·
403 deactivated/paid-only · 404 not registered (not charged) · 429 rate
limit (60/min, retried with backoff). The provider's plain-language `fix`
hint is surfaced in the UI.

## Tests

```powershell
python -m pytest tests -q
```

Offline tests for GSTIN format, mod-36 check-digit and state/PAN decoding
(no network, no credits).

## Project layout

```
app/main.py         FastAPI backend + gstinapi.in client
app/validation.py   Offline GSTIN validation/decoding (std-lib only)
static/index.html   Single-page UI (no build step)
tests/              pytest suite
.env.example        Copy to .env, paste your gak_... key
run.bat             Windows one-click start
```

## Notes

- gstinapi.in is a private service, not a government website. Data is read
  live from the GST network on every call (no caching on our side).
- `address` in the response is the *principal* place of business;
  `?include=profile` also returns additional places of business.
- A valid check digit only proves the GSTIN is well-formed — only the live
  lookup proves it is registered/active.

## Hosting

- **GitHub (code):** this repo itself. `.env` is git-ignored, so your API key
  is never pushed. GitHub Pages alone cannot run this app - it is static-only
  and this project needs a Python backend (to keep the API key secret).
- **Live URL (free):** Render via the included `render.yaml` blueprint:
  1. Push this repo to GitHub.
  2. Render Dashboard -> New -> Blueprint -> select the repo.
  3. Set env var `GSTINAPI_API_KEY` to your `gak_...` key (secret).
  4. Deploy - Render gives you a public `https://gst-fetcher-xxxx.onrender.com` URL.
  Note: Render free web services sleep after inactivity (first request after sleep is slow).
