"""GST Fetcher - web app backed by gstinapi.in.

GET https://gstinapi.in/v1/gstin/{gstin}  (header: x-api-key: gak_...)
Docs: https://www.gstinapi.in/docs  |  Sandbox GSTIN: 00AAAAA0000A1ZT (free)

The API key lives only on the server (.env -> GSTINAPI_API_KEY).
If no usable key is configured (or GST_FETCHER_DEMO=1) the app runs in
clearly-labelled DEMO mode with sample data, so the UI can be tested
without spending credits. Demo data is never presented as a real lookup.
"""
import asyncio
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

try:
    # Running as `app.main` from the repo root (e.g. Render's default start
    # command: uvicorn app.main:app), where app/ is not on sys.path.
    from app.pdf_report import build_pdf
    from app.validation import SANDBOX_GSTIN, normalize, validate
except ImportError:
    # Running as top-level `main` with --app-dir app (render.yaml / run.bat),
    # where app/ itself is on sys.path.
    from pdf_report import build_pdf
    from validation import SANDBOX_GSTIN, normalize, validate

BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")

API_BASE = os.getenv("GSTINAPI_BASE_URL", "https://gstinapi.in").rstrip("/")
API_KEY = (os.getenv("GSTINAPI_API_KEY") or "").strip()
KEY_CONFIGURED = bool(API_KEY) and API_KEY not in ("gak_your_api_key_here", "YOUR_API_KEY")
DEMO_MODE = os.getenv("GST_FETCHER_DEMO", "").strip() in ("1", "true", "True") or not KEY_CONFIGURED

app = FastAPI(title="GST Fetcher", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")

# Documented sample response for the sandbox GSTIN (homepage of gstinapi.in).
DEMO_DATA = {
    "gstin": SANDBOX_GSTIN,
    "legal_name": "GSTINAPI TEST PRIVATE LIMITED",
    "trade_name": "GSTINAPI SANDBOX",
    "status": "Active",
    "taxpayer_type": "Regular",
    "registration_date": "2020-01-01",
    "cancellation_date": None,
    "state_code": "00",
    "address": "1, Test Building, Test Street, Test Locality",
    "pincode": "395010",
    "block_status": "Unblocked",
    "address_details": {
        "building_number": "1", "building_name": "Test Building", "floor": None,
        "street": "Test Street", "locality": "Test Locality", "district": None,
        "city": "Surat", "state": "Gujarat", "landmark": None, "pincode": "395010",
    },
}

STATUS_HINTS = {
    400: "Invalid GSTIN format - no credit charged.",
    401: "Missing/invalid API key. Check GSTINAPI_API_KEY in .env (starts with gak_).",
    402: "Out of credits. Top up at https://gstinapi.in/buy-credits - failed calls are free.",
    403: "Account deactivated, or this endpoint needs a paid account.",
    404: "No registration found for this GSTIN on the GST network. No credit charged.",
    429: "Rate limited (60 req/min per key). Wait a moment and retry.",
}


async def provider_get(path, params=None):
    """Call gstinapi.in with one retry on transient 429/502/503."""
    headers = {"x-api-key": API_KEY, "Accept": "application/json"}
    last = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(f"{API_BASE}{path}", headers=headers, params=params or {})
        except httpx.HTTPError as exc:
            last = exc
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)
                continue
            raise HTTPException(502, f"Could not reach GST provider: {exc}") from exc
        if resp.status_code in (429, 502, 503) and attempt < 2:
            await asyncio.sleep(2 ** attempt)
            continue
        return resp
    raise HTTPException(502, f"GST provider unavailable after retries: {last}")


def provider_result(resp, gstin, kind="lookup"):
    try:
        body = resp.json()
    except Exception:
        body = {"raw": resp.text}
    if resp.status_code == 200:
        return {"ok": True, "source": "live", "demo_mode": False, "kind": kind,
                "gstin": gstin, "validation": validate(gstin), "provider": body}
    hint = body.get("fix") or STATUS_HINTS.get(resp.status_code, "")
    return JSONResponse(
        status_code=resp.status_code if resp.status_code in STATUS_HINTS else 502,
        content={"ok": False, "source": "live", "demo_mode": False, "kind": kind,
                 "gstin": gstin, "validation": validate(gstin),
                 "error": body.get("error") or body.get("message") or "Provider error",
                 "fix": hint, "provider_status": resp.status_code, "provider": body})


def demo_result(gstin, kind="lookup"):
    v = validate(gstin)
    if kind == "lookup":
        data = dict(DEMO_DATA, gstin=gstin)
        provider = {"success": True, "gstin": gstin, "test": True, "data": data}
    elif kind == "returns":
        provider = {"success": True, "gstin": gstin, "test": True,
                    "data": {"returns": [
                        {"return_type": "GSTR-3B", "period": "042026", "filing_date": "2026-05-20", "status": "Filed", "arn": "DEMOARN0000000"},
                        {"return_type": "GSTR-1", "period": "042026", "filing_date": "2026-05-11", "status": "Filed", "arn": "DEMOARN0000001"},
                    ]}}
    else:  # compliance
        provider = {"success": True, "gstin": gstin, "test": True,
                    "data": {"compliance": [
                        {"return_type": "GSTR-3B", "filed_count": 12, "last_period": "042026", "months_since_last": 1},
                        {"return_type": "GSTR-1", "filed_count": 12, "last_period": "042026", "months_since_last": 1},
                    ]}}
    return {"ok": True, "source": "demo", "demo_mode": True, "kind": kind,
            "gstin": gstin, "validation": v, "provider": provider,
            "warning": "DEMO MODE: no usable GSTINAPI_API_KEY in .env - sample data only, not a real lookup."}


def checked(gstin):
    v = validate(gstin)
    if not (v["valid_format"] and v["valid_checksum"]):
        raise HTTPException(422, {"message": "Invalid GSTIN - no API call made, no credit spent.",
                                  "validation": v})
    return v


@app.get("/api/health")
def health():
    return {"status": "ok", "provider": "gstinapi.in", "api_base": API_BASE,
            "demo_mode": DEMO_MODE,
            "key_configured": KEY_CONFIGURED,
            "key_preview": (API_KEY[:7] + "..." + API_KEY[-4:]) if KEY_CONFIGURED else None}


@app.get("/api/gst/{gstin}")
async def lookup(gstin: str, profile: bool = Query(True)):
    v = checked(gstin)
    g = v["gstin"]
    if DEMO_MODE:
        return demo_result(g, "lookup")
    params = {"include": "profile"} if profile else {}
    resp = await provider_get(f"/v1/gstin/{g}", params=params)
    return provider_result(resp, g, "lookup")


@app.get("/api/gst/{gstin}/returns")
async def returns(gstin: str, fy: str = Query("2025-26", pattern=r"^\d{4}-\d{2}$")):
    v = checked(gstin)
    g = v["gstin"]
    if DEMO_MODE:
        return demo_result(g, "returns")
    resp = await provider_get(f"/v1/gstin/{g}/returns", params={"fy": fy})
    return provider_result(resp, g, "returns")


@app.get("/api/gst/{gstin}/compliance")
async def compliance(gstin: str, fy: str = Query("2025-26", pattern=r"^\d{4}-\d{2}$")):
    v = checked(gstin)
    g = v["gstin"]
    if DEMO_MODE:
        return demo_result(g, "compliance")
    resp = await provider_get(f"/v1/gstin/{g}/compliance", params={"fy": fy})
    return provider_result(resp, g, "compliance")


@app.post("/api/gst/pdf")
async def download_pdf(request: Request):
    """Build a PDF from a lookup result already fetched by the browser.

    No provider call is made here, so downloading never spends a credit.
    """
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(422, "Expected JSON body with the fetched GSTIN result.")
    gstin = normalize(str(payload.get("gstin") or ""))
    data = ((payload.get("provider") or {}).get("data") or {})
    if not gstin or not data:
        raise HTTPException(422, "No GSTIN result to include in the PDF. Fetch details first.")
    pdf_bytes = build_pdf(payload)
    filename = f"gst-{gstin}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/stats")
async def stats():
    if DEMO_MODE:
        return {"ok": True, "demo_mode": True, "provider": {"credits_remaining": None}}
    resp = await provider_get("/v1/gstin/stats/me")
    return provider_result(resp, "", "stats")


@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")


@app.exception_handler(HTTPException)
async def http_exc(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content={"ok": False, **exc.detail})
    return JSONResponse(status_code=exc.status_code,
                        content={"ok": False, "error": str(exc.detail)})

