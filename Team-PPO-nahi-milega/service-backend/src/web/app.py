"""
FastAPI web server — Financial Analysis AI

Routes
------
GET  /                             Serve the upload UI
POST /analyze                      Start a background analysis job  (10/min rate limit)
GET  /status/{job_id}              Poll job status and progress (falls back to SQLite)
GET  /download/{job_id}/report     Download the generated Word report
GET  /download/{job_id}/excel      Download the generated Excel workbook
POST /chat/{job_id}                Chatbot: answer questions about the report
POST /chat/{job_id}/compare-with-file  Upload a second PDF, extract on-the-fly, compare
POST /compare                      Two-company comparison chat (requires auth)
POST /auto-detect                  Detect company name + fiscal years from an uploaded file
POST /upload-chunk                 Upload a file chunk (resumable multipart upload)
POST /upload-finalize/{upload_id}  Assemble chunks and return the combined file path
GET  /history                      List analyses (filtered by authenticated user when token present)
GET  /history/{job_id}             Full detail for a past analysis
DELETE /history/{job_id}           Delete a job record
GET  /auth/google                  Redirect to Google OAuth consent page
GET  /auth/callback                Google OAuth callback → issue JWT → redirect to frontend
GET  /auth/me                      Return current user info from JWT
GET  /health                       Health check
"""
import asyncio
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import anthropic
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import (
    ANTHROPIC_API_KEY,
    ERROR_MSG_MAX_LENGTH,
    MAX_UPLOAD_FILES,
    MAX_UPLOAD_SIZE_BYTES,
    MODEL_NAME,
)
from errors import AnalysisError, ExtractionError, ReportError, ValidationError
from web.auth import (
    FRONTEND_URL,
    build_google_auth_url,
    create_jwt,
    exchange_code_for_user,
    get_current_user,
    get_optional_user,
    google_auth_enabled,
)
from web.db import (
    delete_job,
    get_job_detail,
    init_db,
    list_jobs,
    recover_stuck_jobs,
    seed_sample_report,
    upsert_job,
    upsert_report,
    upsert_user,
)
from web.jobs import Job, create_job, get_job

# ── Bootstrap DB ──────────────────────────────────────────────────────────────
init_db()
_recovered = recover_stuck_jobs()
seed_sample_report()

# ── Constants ─────────────────────────────────────────────────────────────────
UPLOADS_DIR = Path(__file__).parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
CHUNKS_DIR = Path(__file__).parent / "uploads" / "chunks"
CHUNKS_DIR.mkdir(exist_ok=True)

MAX_UPLOAD_SIZE_CHUNKED = 100 * 1024 * 1024  # 100 MB

COMMENTARY_SECTIONS: Dict[str, str] = {
    "executive_summary":      "Executive Summary",
    "revenue_analysis":       "Revenue Analysis",
    "profitability_analysis": "Profitability Analysis",
    "balance_sheet_analysis": "Balance Sheet Analysis",
    "cash_flow_analysis":     "Cash Flow Analysis",
    "key_risks":              "Key Risks",
    "key_strengths":          "Key Strengths",
}

# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(title="FinAnalyse API", version="2.0")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── CORS ──────────────────────────────────────────────────────────────────────
import os as _os

_ALLOWED_ORIGINS = [
    o.strip()
    for o in _os.getenv(
        "CORS_ORIGINS",
        "https://finanalyse-frontend-in.hack.nurixlabs.tech",
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "time": datetime.now().isoformat()}


# ── Serve UI ──────────────────────────────────────────────────────────────────

@app.get("/")
async def index() -> RedirectResponse:
    return RedirectResponse(FRONTEND_URL)


# ── Auth routes ───────────────────────────────────────────────────────────────

@app.get("/auth/google")
async def auth_google() -> RedirectResponse:
    """Redirect to Google OAuth consent page."""
    if not google_auth_enabled():
        raise HTTPException(503, "Google OAuth is not configured on this server")
    return RedirectResponse(build_google_auth_url())


@app.get("/auth/callback")
async def auth_callback(code: str = "", error: str = "") -> RedirectResponse:
    """
    Google redirects here after user grants consent.
    Exchanges the code, upserts the user, issues a JWT, and redirects to
    the frontend with  ?token=<jwt>  as a query parameter.
    """
    if error:
        return RedirectResponse(f"{FRONTEND_URL}?auth_error={error}")
    if not code:
        return RedirectResponse(f"{FRONTEND_URL}?auth_error=missing_code")

    try:
        user_info = await exchange_code_for_user(code)
    except Exception as exc:
        return RedirectResponse(f"{FRONTEND_URL}?auth_error=google_api_failed")

    user_id = upsert_user(
        google_id=user_info["google_id"],
        email=user_info["email"],
        name=user_info["name"],
        picture=user_info["picture"],
    )

    token = create_jwt(user_id, user_info["email"])
    return RedirectResponse(f"{FRONTEND_URL}?token={token}")


@app.get("/auth/me")
async def auth_me(current_user: dict = Depends(get_current_user)) -> JSONResponse:
    """Return basic profile for the authenticated user."""
    from web.db import get_user_by_id
    user = get_user_by_id(current_user["user_id"])
    # After a pod restart the users table is empty but the JWT is still valid.
    # Fall back to the claims in the JWT rather than returning 404.
    email   = (user or {}).get("email")   or current_user.get("email", "")
    name    = (user or {}).get("name")    or current_user.get("name", "")
    picture = (user or {}).get("picture") or current_user.get("picture", "")
    return JSONResponse({"email": email, "name": name, "picture": picture})


# ── Year-range parser ─────────────────────────────────────────────────────────

def parse_fiscal_years(raw: str) -> List[int]:
    """
    Parse flexible year input into a sorted list of unique ints.

    Supported formats (mixed):
      "2022,2023,2024"       → [2022, 2023, 2024]
      "2016-2025"            → [2016..2025]
      "2016-2020,2022-2025"  → [2016..2020, 2022..2025]  (2021 excluded)
      "2018-2020, 2023"      → [2018, 2019, 2020, 2023]
    """
    years: List[int] = []
    for token in raw.split(","):
        token = token.strip()
        if not token:
            continue
        range_match = re.match(r"^(\d{4})\s*-\s*(\d{4})$", token)
        if range_match:
            start, end = int(range_match.group(1)), int(range_match.group(2))
            if start > end:
                raise ValueError(f"Invalid range: {token} (start > end)")
            years.extend(range(start, end + 1))
        else:
            years.append(int(token))
    if not years:
        raise ValueError("No valid years found")
    return sorted(set(years))


def _detect_from_filename(filename: str) -> Dict[str, object]:
    """
    Best-effort extraction from the uploaded filename before reading file contents.
    Example inputs:
      "TCS_2022_2023_2024.pdf"
      "Reliance Industries Annual Report FY2024.pdf"
    """
    base = Path(filename).stem
    normalized = re.sub(r"[_\-]+", " ", base)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    years = sorted({
        int(match)
        for match in re.findall(r"(?<!\d)(20\d{2})(?!\d)", normalized)
        if 2000 <= int(match) <= 2099
    })

    company = re.sub(r"(?i)\b(20\d{2}|fy\s*20\d{2})\b", " ", normalized)
    company = re.sub(
        r"(?i)\b(annual|report|integrated|financial|statements|statement|results|q[1-4]|fy|ar)\b",
        " ",
        company,
    )
    company = re.sub(r"\s+", " ", company).strip(" .-_")

    return {
        "company_name": company,
        "fiscal_years": years,
    }


# ── Auto-detect endpoint ──────────────────────────────────────────────────────

def _detect_currency_unit_from_text(text: str) -> dict:
    """
    Scan raw PDF text for currency symbol / unit mentions.
    Returns {"currency": "INR"|"USD"|..., "unit": "Crores"|"Millions"|...}
    Falls back to INR / Crores when nothing is found.
    """
    import re as _re
    currency = None
    unit = None
    # Currency detection (check most specific patterns first)
    if _re.search(r'(?i)\bUSD\b|\$\s*\d', text):
        currency = "USD"
    elif _re.search(r'(?i)\bEUR\b|€\s*\d', text):
        currency = "EUR"
    elif _re.search(r'(?i)\bGBP\b|£\s*\d', text):
        currency = "GBP"
    elif _re.search(r'₹|(?i)\bINR\b|\bRs\.?\b', text):
        currency = "INR"
    # Unit detection (most specific first)
    if _re.search(r'(?i)\bin\s+billions?\b|\(billions?\)', text):
        unit = "Billions"
    elif _re.search(r'(?i)\bin\s+crore|\(.*?crore|\bcrore', text):
        unit = "Crores"
    elif _re.search(r'(?i)\bin\s+lakh|\(.*?lakh|\blakh', text):
        unit = "Lakhs"
    elif _re.search(r'(?i)\bin\s+million|\(.*?million|\bmillion', text):
        unit = "Millions"
    return {
        "currency": currency or "INR",
        "unit": unit or "Crores",
    }


@app.post("/auto-detect")
async def auto_detect(file: UploadFile = File(...)) -> JSONResponse:
    """
    Read the first uploaded file and return detected company_name + fiscal_years
    + currency + unit.
    For JSON files: parse directly.
    For PDF files: first infer from filename + text scan, then ask Claude if needed.
    """
    filename = file.filename or ""
    content  = await file.read()
    filename_detected = _detect_from_filename(filename)
    filename_company = str(filename_detected.get("company_name", "") or "")
    filename_years = list(filename_detected.get("fiscal_years", []) or [])

    if filename.endswith(".json"):
        try:
            data    = json.loads(content.decode("utf-8"))
            company = data.get("company_name", "") or filename_company
            years   = data.get("fiscal_years") or filename_years
            if not years:
                for key in ("income_statements", "balance_sheets", "cash_flow_statements"):
                    for stmt in data.get(key, []):
                        yr = stmt.get("fiscal_year")
                        if yr:
                            years.append(yr)
                years = sorted(set(years))
            cu = _detect_currency_unit_from_text(json.dumps(data))
            return JSONResponse({
                "company_name": company,
                "fiscal_years": years,
                "currency": data.get("currency") or cu["currency"],
                "unit": data.get("unit") or cu["unit"],
            })
        except Exception:
            return JSONResponse({"company_name": filename_company, "fiscal_years": filename_years, "currency": "INR", "unit": "Crores"})

    if filename.endswith(".pdf"):
        # Always do a local text scan first — no API call, near-instant
        local_cu: dict = {"currency": "INR", "unit": "Crores"}
        try:
            import io
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content), strict=False)
            sample_text = ""
            for i in range(min(10, len(reader.pages))):
                try:
                    sample_text += (reader.pages[i].extract_text() or "")
                except Exception:
                    pass
            local_cu = _detect_currency_unit_from_text(sample_text)
        except Exception:
            pass

        if filename_company and filename_years:
            return JSONResponse({
                "company_name": filename_company,
                "fiscal_years": filename_years,
                **local_cu,
            })
        if not ANTHROPIC_API_KEY:
            return JSONResponse({
                "company_name": filename_company,
                "fiscal_years": filename_years,
                **local_cu,
            })
        try:
            import base64
            import io
            from pypdf import PdfReader, PdfWriter
            # Truncate to first 5 pages to reduce tokens and latency
            try:
                reader = PdfReader(io.BytesIO(content))
                writer = PdfWriter()
                for i in range(min(5, len(reader.pages))):
                    writer.add_page(reader.pages[i])
                buf = io.BytesIO()
                writer.write(buf)
                content_trunc = buf.getvalue()
            except Exception:
                content_trunc = content
            b64    = base64.b64encode(content_trunc).decode()
            client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
            resp   = client.messages.create(
                model=MODEL_NAME,
                max_tokens=300,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": b64,
                            },
                        },
                        {
                            "type": "text",
                            "text": (
                                "Look at this annual report. Return ONLY a JSON object with:\n"
                                '{"company_name": "...", "fiscal_years": [2022, 2023], '
                                '"currency": "INR", "unit": "Crores"}\n'
                                "fiscal_years: all years present in the report.\n"
                                'currency: one of INR, USD, EUR, GBP.\n'
                                'unit: one of Crores, Millions, Billions, Lakhs.'
                            ),
                        },
                    ],
                }],
            )
            text  = resp.content[0].text
            match = re.search(r'\{.*?"company_name".*?\}', text, re.DOTALL)
            if match:
                detected = json.loads(match.group())
                return JSONResponse({
                    "company_name": detected.get("company_name", "") or filename_company,
                    "fiscal_years": detected.get("fiscal_years", []) or filename_years,
                    "currency": detected.get("currency") or local_cu["currency"],
                    "unit": detected.get("unit") or local_cu["unit"],
                })
        except Exception:
            pass
        return JSONResponse({
            "company_name": filename_company,
            "fiscal_years": filename_years,
            **local_cu,
        })

    return JSONResponse({"company_name": filename_company, "fiscal_years": filename_years, "currency": "INR", "unit": "Crores"})


# ── Chunked / Resumable File Upload ──────────────────────────────────────────

@app.post("/upload-chunk")
async def upload_chunk(
    upload_id:    str        = Form(...),
    chunk_index:  int        = Form(...),
    total_chunks: int        = Form(...),
    filename:     str        = Form(...),
    chunk:        UploadFile = File(...),
) -> JSONResponse:
    """
    Receive one chunk of a multipart upload.
    The client slices the file into fixed-size pieces (e.g. 5 MB) and POSTs each
    one independently. Chunks are stored as  chunks/<upload_id>/<index>.part
    """
    if chunk_index < 0 or total_chunks < 1 or chunk_index >= total_chunks:
        raise HTTPException(400, "Invalid chunk_index or total_chunks")

    upload_dir = CHUNKS_DIR / upload_id
    upload_dir.mkdir(parents=True, exist_ok=True)

    part_path = upload_dir / f"{chunk_index}.part"
    data = await chunk.read()
    part_path.write_bytes(data)

    received = len(list(upload_dir.glob("*.part")))
    return JSONResponse({
        "upload_id":    upload_id,
        "chunk_index":  chunk_index,
        "received":     received,
        "total_chunks": total_chunks,
        "complete":     received >= total_chunks,
    })


@app.post("/upload-finalize/{upload_id}")
async def upload_finalize(
    upload_id:    str,
    filename:     str = Form(...),
    total_chunks: int = Form(...),
) -> JSONResponse:
    """
    Assemble all chunks for upload_id into a single file in UPLOADS_DIR.
    Returns the stable file path so /analyze can reference it directly.
    """
    upload_dir = CHUNKS_DIR / upload_id
    if not upload_dir.exists():
        raise HTTPException(404, f"No chunks found for upload_id={upload_id}")

    parts   = [upload_dir / f"{i}.part" for i in range(total_chunks)]
    missing = [str(p) for p in parts if not p.exists()]
    if missing:
        raise HTTPException(400, f"Missing {len(missing)} chunk(s). Upload incomplete.")

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)
    out_path  = UPLOADS_DIR / f"{upload_id}_{safe_name}"

    with out_path.open("wb") as fout:
        for part in parts:
            fout.write(part.read_bytes())

    if out_path.stat().st_size > MAX_UPLOAD_SIZE_CHUNKED:
        out_path.unlink(missing_ok=True)
        raise HTTPException(413, "Assembled file exceeds the 100 MB upload limit.")

    for part in parts:
        part.unlink(missing_ok=True)
    try:
        upload_dir.rmdir()
    except OSError:
        pass

    return JSONResponse({
        "upload_id":  upload_id,
        "filename":   safe_name,
        "path":       str(out_path),
        "size_bytes": out_path.stat().st_size,
    })


# ── Start Analysis Job ────────────────────────────────────────────────────────

@app.post("/analyze")
@limiter.limit("10/minute")
async def analyze(
    request:          Request,
    background_tasks: BackgroundTasks,
    files:            List[UploadFile] = File(default=[]),
    pre_uploaded:     str              = Form(""),
    company:          str              = Form(""),
    years:            str              = Form(""),
    currency:         str              = Form("INR"),
    unit:             str              = Form("Crores"),
    current_user:     Optional[dict]   = Depends(get_optional_user),
) -> JSONResponse:
    job           = create_job()
    saved_paths:   List[str]  = []
    is_json_flags: List[bool] = []

    # ── Handle pre-assembled chunked uploads ──────────────────────────
    if pre_uploaded.strip():
        try:
            paths = json.loads(pre_uploaded)
        except Exception:
            raise HTTPException(400, "pre_uploaded must be a JSON array of file paths")
        for p in paths:
            fp  = Path(p)
            if not fp.exists():
                raise HTTPException(400, f"Pre-uploaded file not found: {p}")
            ext = fp.suffix.lower()
            if ext not in (".json", ".pdf"):
                raise HTTPException(400, f"Unsupported file type: {fp.name}")
            saved_paths.append(str(fp))
            is_json_flags.append(ext == ".json")

    # ── Handle direct uploads (small files, ≤50 MB) ───────────────────
    for i, file in enumerate(files):
        filename = file.filename or ""
        is_json  = filename.endswith(".json")
        is_pdf   = filename.endswith(".pdf")

        if not (is_json or is_pdf):
            raise HTTPException(
                400,
                f"Unsupported file type: '{filename}'. Only .pdf or .json are accepted.",
            )

        content = await file.read()
        if len(content) > MAX_UPLOAD_SIZE_BYTES:
            size_mb = MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
            raise HTTPException(
                400,
                f"'{filename}' exceeds the {size_mb} MB direct upload limit. "
                "Use chunked upload for larger files.",
            )

        suffix     = ".json" if is_json else ".pdf"
        idx        = len(saved_paths)
        saved_path = UPLOADS_DIR / f"{job.id}_{idx}{suffix}"
        saved_path.write_bytes(content)

        saved_paths.append(str(saved_path))
        is_json_flags.append(is_json)

    if not saved_paths:
        raise HTTPException(400, "At least one file is required.")
    if len(saved_paths) > MAX_UPLOAD_FILES:
        raise HTTPException(400, f"Maximum {MAX_UPLOAD_FILES} files per request.")

    # company name is optional - pipeline will detect it from the PDF if not provided

    fiscal_years: List[int] = []
    if years.strip():
        try:
            fiscal_years = parse_fiscal_years(years)
        except ValueError:
            raise HTTPException(
                400,
                "Years must be comma-separated integers or ranges, "
                "e.g. 2022,2023,2024 or 2016-2025 or 2016-2020,2022-2025",
            )

    user_id = current_user["user_id"] if current_user else None

    upsert_job(
        job_id=job.id,
        status="queued",
        company_name=company.strip(),
        currency=currency,
        unit=unit,
        fiscal_years=fiscal_years,
        created_at=job.created_at,
        user_id=user_id,
    )

    background_tasks.add_task(
        _run_pipeline,
        job=job,
        file_paths=saved_paths,
        is_json_flags=is_json_flags,
        company=company.strip(),
        fiscal_years=fiscal_years,
        currency=currency,
        unit=unit,
        user_id=user_id,
    )
    return JSONResponse({"job_id": job.id})


# ── Metrics Helper ───────────────────────────────────────────────────────────

def _detect_red_flags(fd) -> List[Dict]:
    """
    Detect YoY financial anomalies.
    Returns list of flag dicts: {year, metric, change_pct, description, severity}
    """
    flags = []
    years = fd.sorted_years()

    for i in range(1, len(years)):
        yr, prev_yr = years[i], years[i - 1]
        is_  = fd.get_income_statement(yr)
        isp  = fd.get_income_statement(prev_yr)
        bs   = fd.get_balance_sheet(yr)
        bsp  = fd.get_balance_sheet(prev_yr)
        cf   = fd.get_cash_flow(yr)
        cfp  = fd.get_cash_flow(prev_yr)

        if is_ and isp:
            # Revenue decline > 15%
            if is_.revenue and isp.revenue and isp.revenue > 0:
                chg = (is_.revenue - isp.revenue) / isp.revenue
                if chg < -0.15:
                    flags.append({
                        "year": yr, "metric": "Revenue",
                        "change_pct": round(chg * 100, 1),
                        "description": f"Revenue declined {abs(chg)*100:.1f}% YoY (FY{prev_yr} to FY{yr})",
                        "severity": "high" if chg < -0.25 else "medium",
                    })

            # Gross/EBITDA margin swing > 5pp
            def _margin(stmt):
                if stmt.gross_profit and stmt.revenue:
                    return stmt.gross_profit / stmt.revenue * 100
                if stmt.ebitda and stmt.revenue:
                    return stmt.ebitda / stmt.revenue * 100
                return None

            m_curr = _margin(is_)
            m_prev = _margin(isp)
            if m_curr is not None and m_prev is not None:
                delta = m_curr - m_prev
                if abs(delta) > 5:
                    flags.append({
                        "year": yr, "metric": "Margin",
                        "change_pct": round(delta, 1),
                        "description": f"Margin {'contracted' if delta < 0 else 'expanded'} {abs(delta):.1f}pp YoY (FY{yr})",
                        "severity": "high" if abs(delta) > 10 else "medium",
                    })

            # PAT decline > 20%
            if is_.pat and isp.pat and isp.pat > 0:
                chg = (is_.pat - isp.pat) / abs(isp.pat)
                if chg < -0.20:
                    flags.append({
                        "year": yr, "metric": "Net Profit",
                        "change_pct": round(chg * 100, 1),
                        "description": f"Net Profit declined {abs(chg)*100:.1f}% YoY (FY{yr})",
                        "severity": "high" if chg < -0.35 else "medium",
                    })

        # D/E ratio jumps > 50%
        if bs and bsp and bsp.total_equity and bsp.total_equity > 0:
            debt_c = (bs.short_term_borrowings or 0) + (bs.long_term_debt or 0)
            debt_p = (bsp.short_term_borrowings or 0) + (bsp.long_term_debt or 0)
            if bs.total_equity and debt_p > 0:
                de_c = debt_c / bs.total_equity
                de_p = debt_p / bsp.total_equity
                if de_c > de_p * 1.5 and de_c > 0.5:
                    flags.append({
                        "year": yr, "metric": "Debt/Equity",
                        "change_pct": round((de_c / de_p - 1) * 100, 1),
                        "description": f"D/E jumped from {de_p:.2f}x to {de_c:.2f}x (FY{yr})",
                        "severity": "high" if de_c > de_p * 2 else "medium",
                    })

        # FCF turns negative from positive
        if cf and cfp and cfp.cash_from_operations is not None and cf.cash_from_operations is not None:
            fcf_c = cf.cash_from_operations + (cf.capex or 0)
            fcf_p = cfp.cash_from_operations + (cfp.capex or 0)
            if fcf_p > 0 and fcf_c < 0:
                flags.append({
                    "year": yr, "metric": "Free Cash Flow",
                    "change_pct": None,
                    "description": f"FCF turned negative in FY{yr} ({fcf_c:,.0f})",
                    "severity": "high",
                })

    return flags


def _compute_metrics(fd) -> Dict:
    """
    Extract key financial metrics from FinancialData for the frontend stat cards.
    All values are in the same unit/currency as the report (Crores, Millions, etc.).
    Returns arrays per fiscal year so the frontend can draw sparklines.
    """
    years = fd.sorted_years()
    revenue: List[Optional[float]] = []
    gross_margin_pct: List[Optional[float]] = []
    fcf: List[Optional[float]] = []
    debt_equity: List[Optional[float]] = []
    margin_label = "Gross Margin"  # updated to EBITDA Margin if gross profit unavailable

    for yr in years:
        is_ = fd.get_income_statement(yr)
        bs  = fd.get_balance_sheet(yr)
        cf  = fd.get_cash_flow(yr)

        # Revenue
        rev = is_.revenue if is_ and is_.revenue is not None else None
        revenue.append(rev)

        # Gross margin % — fall back to EBITDA margin for IT/service companies
        # that don't report a traditional COGS / gross profit line.
        gp = is_.gross_profit if is_ else None
        if gp is not None and rev:
            gross_margin_pct.append(round(gp / rev * 100, 1))
        elif is_ and is_.ebitda is not None and rev:
            gross_margin_pct.append(round(is_.ebitda / rev * 100, 1))
            margin_label = "EBITDA Margin"
        else:
            gross_margin_pct.append(None)

        # Free cash flow = CFO + capex (capex stored as negative)
        if cf and cf.cash_from_operations is not None:
            cap = cf.capex if cf.capex is not None else 0.0
            fcf.append(round(cf.cash_from_operations + cap, 2))
        else:
            fcf.append(None)

        # Debt / Equity
        if bs and bs.total_equity and bs.total_equity != 0:
            debt = (bs.short_term_borrowings or 0.0) + (bs.long_term_debt or 0.0)
            debt_equity.append(round(debt / bs.total_equity, 1))
        else:
            debt_equity.append(None)

    # Overall extraction confidence: average IS confidence across all years
    conf_vals = [
        fd.get_income_statement(yr).extraction_confidence
        for yr in years
        if fd.get_income_statement(yr) is not None
    ]
    overall_confidence = round(sum(conf_vals) / len(conf_vals), 3) if conf_vals else None

    return {
        "years":               years,
        "revenue":             revenue,
        "gross_margin_pct":    gross_margin_pct,
        "margin_label":        margin_label,
        "fcf":                 fcf,
        "debt_equity":         debt_equity,
        "overall_confidence":  overall_confidence,
        "red_flags":           _detect_red_flags(fd),
    }


# ── Background Pipeline ───────────────────────────────────────────────────────

async def _run_pipeline(
    job:           Job,
    file_paths:    List[str],
    is_json_flags: List[bool],
    company:       str,
    fiscal_years:  List[int],
    currency:      str,
    unit:          str,
    user_id:       Optional[str] = None,
) -> None:
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(
        None,
        _run_pipeline_sync,
        job, file_paths, is_json_flags, company, fiscal_years, currency, unit, user_id,
    )


def _run_pipeline_sync(
    job:           Job,
    file_paths:    List[str],
    is_json_flags: List[bool],
    company:       str,
    fiscal_years:  List[int],
    currency:      str,
    unit:          str,
    user_id:       Optional[str] = None,
) -> None:
    job.status = "running"
    upsert_job(
        job_id=job.id, status="running", company_name=company,
        currency=currency, unit=unit, fiscal_years=fiscal_years,
        created_at=job.created_at, user_id=user_id,
    )

    try:
        field_hints    = _step_field_schema(job, file_paths, is_json_flags, company, fiscal_years)
        financial_data = _step_extract(
            job, file_paths, is_json_flags, company, fiscal_years, currency, unit,
            extraction_hints=field_hints,
        )
        financial_data = _step_verify_and_correct(job, financial_data, file_paths, is_json_flags)
        financial_data = _step_convert_currency(job, financial_data, currency)
        financial_data = _step_backfill_derived_fields(financial_data)
        commentary  = _step_commentary(job, financial_data)
        insights    = _step_sheet_insights(job, financial_data, commentary)
        metrics     = _compute_metrics(financial_data)   # compute early so red_flags available for Excel
        excel_path  = _step_excel(job, financial_data, insights=insights, red_flags=metrics.get("red_flags", []))
        report_path = _step_report(job, financial_data, commentary, excel_path)
        next_steps  = _step_next_steps(job, financial_data, commentary)

        job.files        = {"report": report_path, "excel": excel_path}
        job.commentary   = commentary
        job.company_name = financial_data.company_name
        job.currency     = financial_data.currency
        job.unit         = financial_data.unit
        job.fiscal_years = financial_data.sorted_years()
        job.next_steps   = next_steps
        job.metrics      = metrics
        job.status       = "done"
        job.finished_at  = datetime.now().isoformat()

        upsert_job(
            job_id=job.id, status="done",
            company_name=financial_data.company_name,
            currency=financial_data.currency,
            unit=financial_data.unit,
            fiscal_years=financial_data.sorted_years(),
            created_at=job.created_at,
            finished_at=job.finished_at,
            user_id=user_id,
        )
        upsert_report(
            job_id=job.id,
            report_path=report_path,
            excel_path=excel_path,
            commentary=commentary,
            next_steps=next_steps,
            metrics=job.metrics,
        )

    except (ExtractionError, ValidationError, AnalysisError, ReportError) as exc:
        _fail_job(job, str(exc))
    except Exception as exc:
        _fail_job(job, _sanitise_error(str(exc)))
    finally:
        _cleanup_uploads(file_paths)


def _step_field_schema(
    job:           Job,
    file_paths:    List[str],
    is_json_flags: List[bool],
    company:       str,
    fiscal_years:  List[int],
) -> Optional[dict]:
    """
    Step 0 -- Field Schema Discovery (non-fatal).

    Runs FinancialFieldSchemaAgent on the first PDF file to identify all
    non-standard line items (Power & Fuel, ROU Assets, Contract Liabilities, etc.)
    Returns extraction_hints dict passed downstream to extraction sub-agents,
    or None if discovery fails or no PDFs are provided.
    """
    pdf_paths = [fp for fp, is_json in zip(file_paths, is_json_flags) if not is_json]
    if not pdf_paths:
        return None
    try:
        from agents.field_schema_agent import FinancialFieldSchemaAgent
        job.log("extract", "Discovering field schema from financial statements...")
        agent  = FinancialFieldSchemaAgent()
        schema = agent.run(
            pdf_paths=pdf_paths,
            company_name=company,
            fiscal_years=fiscal_years or [],
        )
        hints = schema.to_extraction_hints()
        if hints:
            total = sum(len(v) for v in hints.values())
            job.log("extract",
                    f"Field schema: {total} non-standard field(s) discovered "
                    f"({', '.join(f'{k}:{len(v)}' for k, v in hints.items())})")
        else:
            job.log("extract", "Field schema: no extra fields found (standard layout)")
        return hints or None
    except Exception as exc:
        # Non-fatal: extraction continues without hints
        job.log("extract", f"Field schema discovery skipped ({exc})")
        return None


def _step_extract(
    job:              Job,
    file_paths:       List[str],
    is_json_flags:    List[bool],
    company:          str,
    fiscal_years:     List[int],
    currency:         str,
    unit:             str,
    extraction_hints: Optional[dict] = None,
):
    from agents.extractor import (
        extract_from_json,
        extract_from_pdf,
        merge_financial_data,
        validate_relevance,
    )

    n = len(file_paths)
    job.log("extract", f"Extracting from {n} file(s)...")

    all_data = []
    for i, (fp, is_json) in enumerate(zip(file_paths, is_json_flags)):
        job.log("extract", f"Processing file {i + 1}/{n}...")
        if is_json:
            fd = extract_from_json(fp)
        else:
            # Always extract with the PDF's native currency (INR for Indian reports).
            # Currency conversion to the user's selection happens in _step_convert_currency.
            fd = extract_from_pdf(
                path=fp,
                company_name=company,
                fiscal_years=fiscal_years or list(range(datetime.now().year - 4, datetime.now().year + 1)),
                currency="INR",
                unit=unit,
                extraction_hints=extraction_hints,
            )
        validate_relevance(fd, Path(fp).name)
        all_data.append(fd)
        import gc; gc.collect()  # free PDF buffers between files

    from models.company_data import FinancialData
    financial_data: FinancialData = merge_financial_data(all_data)

    # Filter to only the years the user requested (if specified).
    # Annual reports often include prior-year comparative columns; without this
    # filter those phantom years (e.g. 2015 appearing in a 2016-17 report) show
    # up as extra columns in the Excel output.
    if fiscal_years:
        allowed = set(fiscal_years)
        financial_data.income_statements    = [s for s in financial_data.income_statements    if s.fiscal_year in allowed]
        financial_data.balance_sheets       = [s for s in financial_data.balance_sheets       if s.fiscal_year in allowed]
        financial_data.cash_flow_statements = [s for s in financial_data.cash_flow_statements if s.fiscal_year in allowed]
        financial_data.fiscal_years         = sorted(allowed & set(financial_data.fiscal_years))
        if not financial_data.fiscal_years:
            # Fallback: keep whatever was extracted if filter leaves nothing
            financial_data.fiscal_years = sorted(
                {s.fiscal_year for s in financial_data.income_statements
                               + financial_data.balance_sheets
                               + financial_data.cash_flow_statements}
            )

    job.log(
        "extract",
        f"Extracted {len(financial_data.sorted_years())} year(s) for "
        f"{financial_data.company_name} "
        f"(confidence: {financial_data.metadata.overall_confidence:.0%})",
        done=True,
    )
    return financial_data


def _step_verify_and_correct(
    job:           Job,
    financial_data,
    file_paths:    List[str],
    is_json_flags: List[bool],
) -> "FinancialData":
    """
    Step 1b (non-fatal) - Arithmetic verification + CF auto-correction.

    Checks CFO+CFI+CFF=net_change for each year. If any year fails,
    sends a targeted Claude call to get corrected NET section subtotals.
    Only the first PDF is used for the correction call.
    """
    pdf_paths = [fp for fp, is_json in zip(file_paths, is_json_flags) if not is_json]
    if not pdf_paths:
        return financial_data
    try:
        from agents.extractor import verify_and_correct_extractions
        job.log("extract", "Verifying arithmetic identities...")
        financial_data = verify_and_correct_extractions(pdf_paths[0], financial_data)
        return financial_data
    except Exception as exc:
        job.log("extract", f"Verification skipped ({str(exc)[:80]})")
        return financial_data


def _step_convert_currency(job: Job, financial_data, target_currency: str):
    """Convert extracted financial data to the user-requested currency (if different)."""
    source = financial_data.currency.upper()
    target = target_currency.upper()
    if source == target:
        return financial_data
    job.log("extract", f"Converting {source} → {target} using live FX rates…")
    try:
        from utils.currency_converter import convert_financial_data
        financial_data = convert_financial_data(financial_data, target)
        if financial_data.currency.upper() == target:
            job.log("extract", f"Currency converted to {target} ✓")
        else:
            job.log("extract", f"FX rate unavailable; keeping {source} values")
    except Exception as exc:
        job.log("extract", f"Currency conversion skipped: {exc}")
    return financial_data


def _step_backfill_derived_fields(financial_data):
    """
    Compute derived fields that extraction may have left None:
      - IS D&A from Cash Flow add-back (CF always lists D&A explicitly)
      - gross_profit = revenue - abs(cogs)        when gross_profit is None
      - ebit         = pbt + interest_expense      when ebit is None
      - ebitda       = ebit + depreciation         when ebitda is None
    This ensures Gross Margin and EBITDA are populated in the Word report, ratios,
    and metrics for companies that do not explicitly state these as standalone lines.
    """
    import logging
    log = logging.getLogger(__name__)

    # Build CF D&A lookup
    cf_da_by_year = {
        cf.fiscal_year: cf.depreciation_amortization
        for cf in financial_data.cash_flow_statements
        if cf.depreciation_amortization is not None
    }

    for stmt in financial_data.income_statements:
        # D&A from Cash Flow when IS D&A is missing
        if stmt.depreciation_amortization is None and stmt.fiscal_year in cf_da_by_year:
            stmt.depreciation_amortization = cf_da_by_year[stmt.fiscal_year]
            log.info("[backfill] FY%s: IS D&A backfilled from CF: %.0f", stmt.fiscal_year, stmt.depreciation_amortization)

        # Gross profit from revenue - COGS (IT companies: cost of revenue)
        if stmt.gross_profit is None and stmt.revenue and stmt.cogs:
            stmt.gross_profit = stmt.revenue - abs(stmt.cogs)

        # EBIT from PBT + interest
        if stmt.ebit is None and stmt.pbt is not None and stmt.interest_expense is not None:
            stmt.ebit = stmt.pbt + abs(stmt.interest_expense)

        # EBITDA from EBIT + D&A
        if stmt.ebitda is None and stmt.ebit is not None and stmt.depreciation_amortization is not None:
            stmt.ebitda = stmt.ebit + abs(stmt.depreciation_amortization)

    return financial_data


def _step_commentary(job: Job, financial_data) -> Dict[str, str]:
    from agents.analyzer import generate_commentary
    job.log("commentary", "Generating AI commentary…")
    commentary = generate_commentary(financial_data)
    job.log("commentary", "AI commentary generated ✓", done=True)
    return commentary


def _step_sheet_insights(
    job: Job,
    financial_data,
    commentary: Dict[str, str],
) -> Optional[Dict[str, List[str]]]:
    """Generate AI insights for each Excel sheet. Non-fatal - returns None on failure."""
    try:
        from agents.analyzer import generate_sheet_insights
        job.log("excel", "Generating AI sheet insights...")
        insights = generate_sheet_insights(financial_data, commentary)
        job.log("excel", f"Sheet insights generated for {len(insights)} sheets.")
        return insights
    except Exception as exc:
        job.log("excel", f"Sheet insights skipped: {str(exc)[:120]}")
        return None


def _step_excel(
    job: Job,
    financial_data,
    insights: Optional[Dict[str, List[str]]] = None,
    red_flags: Optional[List[Dict]] = None,
) -> Optional[str]:
    """Build the Excel workbook. Returns path or None on failure (non-fatal)."""
    try:
        from agents.excel_builder import build_workbook
        job.log("excel", "Building Excel financial model…")
        excel_path: str = build_workbook(financial_data, insights=insights, red_flags=red_flags or [])
        job.log("excel", f"Excel model built — {Path(excel_path).name}", done=True)
        return excel_path
    except Exception as exc:
        job.log("excel", f"Excel skipped: {str(exc)[:120]}", done=True)
        return None


def _step_report(
    job: Job,
    financial_data,
    commentary: Dict[str, str],
    excel_path: Optional[str] = None,
) -> str:
    from agents.report_generator import generate_report
    job.log("report", "Building Word report…")
    report_path: str = generate_report(financial_data, commentary, excel_path=excel_path)
    job.log("report", f"Report built — {Path(report_path).name}", done=True)
    return report_path


def _step_next_steps(
    job: Job, financial_data, commentary: Dict[str, str]
) -> List[Dict[str, str]]:
    from agents.analyzer import generate_next_steps
    job.log("next_steps", "Generating AI next steps…")
    next_steps = generate_next_steps(financial_data, commentary)
    job.log("next_steps", f"{len(next_steps)} next steps generated ✓", done=True)
    return next_steps


# ── Pipeline helpers ──────────────────────────────────────────────────────────

def _fail_job(job: Job, message: str) -> None:
    job.log("error", message)
    job.status      = "error"
    job.error       = message
    job.finished_at = datetime.now().isoformat()
    upsert_job(
        job_id=job.id, status="error",
        company_name=job.company_name,
        error=message,
        created_at=job.created_at,
        finished_at=job.finished_at,
    )


def _sanitise_error(raw: str) -> str:
    clean = re.sub(r"<[^>]+>", "", raw).strip()
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean[:ERROR_MSG_MAX_LENGTH] or "An unexpected error occurred."


def _cleanup_uploads(file_paths: List[str]) -> None:
    for fp in file_paths:
        try:
            Path(fp).unlink(missing_ok=True)
        except OSError:
            pass


# ── Poll Status ───────────────────────────────────────────────────────────────

@app.get("/status/{job_id}")
def status(job_id: str) -> JSONResponse:
    """
    Return job status. Checks in-memory store first; falls back to SQLite
    so that completed jobs survive pod restarts.
    """
    job = get_job(job_id)
    if job:
        return JSONResponse(job.to_dict())

    # Pod-restart fallback: reconstruct a minimal status response from SQLite
    detail = get_job_detail(job_id)
    if not detail:
        raise HTTPException(404, "Job not found")

    return JSONResponse({
        "id":           detail["id"],
        "status":       detail["status"],
        "progress":     [],   # ephemeral; not persisted
        "files": {
            "report": bool(detail.get("report_path")),
            "excel":  bool(detail.get("excel_path")),
        },
        "error":        detail.get("error"),
        "next_steps":   detail.get("next_steps") or [],
        "company_name": detail.get("company_name", ""),
        "currency":     detail.get("currency", ""),
        "unit":         detail.get("unit", ""),
        "fiscal_years": detail.get("fiscal_years") or [],
        "created_at":   detail.get("created_at"),
        "finished_at":  detail.get("finished_at"),
        "metrics":      detail.get("metrics"),  # persisted in reports table
    })


# ── Download Files ────────────────────────────────────────────────────────────

@app.get("/download/{job_id}/report")
def download_report(job_id: str) -> FileResponse:
    job = get_job(job_id)
    if job and job.status == "done":
        path = job.files.get("report")
    else:
        detail = get_job_detail(job_id)
        if not detail or detail.get("status") != "done":
            raise HTTPException(404, "File not ready")
        path = detail.get("report_path")

    if not path or not Path(path).exists():
        raise HTTPException(404, "Report file not found")
    return FileResponse(
        path,
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
        filename=Path(path).name,
    )


@app.get("/download/{job_id}/excel")
def download_excel(job_id: str) -> FileResponse:
    job = get_job(job_id)
    if job and job.status == "done":
        path = job.files.get("excel")
    else:
        detail = get_job_detail(job_id)
        if not detail or detail.get("status") != "done":
            raise HTTPException(404, "File not ready")
        path = detail.get("excel_path")

    if not path or not Path(path).exists():
        raise HTTPException(404, "Excel file not found")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=Path(path).name,
    )


@app.get("/preview/{job_id}/report")
def preview_report(job_id: str):
    """Convert the DOCX report to HTML for in-browser preview."""
    job = get_job(job_id)
    if job and job.status == "done":
        path = job.files.get("report")
    else:
        detail = get_job_detail(job_id)
        if not detail or detail.get("status") != "done":
            raise HTTPException(404, "File not ready")
        path = detail.get("report_path")

    if not path or not Path(path).exists():
        raise HTTPException(404, "Report file not found")

    try:
        import mammoth
        with open(path, "rb") as f:
            result = mammoth.convert_to_html(f)
        return Response(content=result.value, media_type="text/html")
    except Exception as exc:
        raise HTTPException(500, f"Preview conversion failed: {exc}")


# ── History endpoints ─────────────────────────────────────────────────────────

@app.get("/history")
def history(
    request:      Request,
    limit:        int            = 50,
    offset:       int            = 0,
    status:       Optional[str]  = None,
    company:      Optional[str]  = None,
    year_from:    Optional[int]  = None,
    year_to:      Optional[int]  = None,
    current_user: Optional[dict] = Depends(get_optional_user),
) -> JSONResponse:
    """
    List analyses newest-first with optional filters.
    Requires authentication — unauthenticated requests return an empty list.
    """
    if not current_user:
        return JSONResponse([])
    user_id = current_user["user_id"]
    return JSONResponse(list_jobs(
        limit=limit, offset=offset,
        status=status, company=company,
        year_from=year_from, year_to=year_to,
        user_id=user_id,
    ))


@app.get("/history/latest-done")
def history_latest_done() -> JSONResponse:
    """Return the most recent completed job (public - used by landing page sample report CTA)."""
    jobs = list_jobs(limit=1, status="done")
    if not jobs:
        raise HTTPException(404, "No completed analyses found")
    j = jobs[0]
    return JSONResponse({"job_id": j["job_id"], "company_name": j.get("company_name", "")})


@app.get("/history/{job_id}")
def history_detail(job_id: str) -> JSONResponse:
    """Full detail for a single past analysis."""
    detail = get_job_detail(job_id)
    if not detail:
        raise HTTPException(404, "Job not found")
    return JSONResponse(detail)


@app.delete("/history/{job_id}")
def delete_report(job_id: str) -> JSONResponse:
    deleted = delete_job(job_id)
    if not deleted:
        raise HTTPException(404, "Job not found")
    return JSONResponse({"deleted": True})


# ── Single-company Chatbot ────────────────────────────────────────────────────

class _ChatMessage(BaseModel):
    role:    str
    content: str


class _ChatRequest(BaseModel):
    message: str
    history: List[_ChatMessage] = []


@app.post("/chat/{job_id}")
def chat(job_id: str, body: _ChatRequest) -> JSONResponse:
    """Answer questions grounded in the AI commentary for a single completed job."""
    job = get_job(job_id)
    if job and job.status == "done":
        commentary   = job.commentary
        company_name = job.company_name
    else:
        detail = get_job_detail(job_id)
        if not detail or detail.get("status") != "done":
            raise HTTPException(404, "Analysis not found or not yet complete")
        commentary   = detail.get("commentary") or {}
        company_name = detail.get("company_name", "")

    if not commentary:
        raise HTTPException(400, "No analysis context is available for this job")
    if not ANTHROPIC_API_KEY:
        raise HTTPException(503, "ANTHROPIC_API_KEY is not configured on this server")

    context = "\n\n".join(
        f"### {label}\n{commentary[key]}"
        for key, label in COMMENTARY_SECTIONS.items()
        if key in commentary and commentary[key]
    )

    system_prompt = (
        f"You are a financial analyst assistant. You have just completed an "
        f"AI-generated analysis of {company_name or 'this company'}. "
        f"Answer the user's questions using only the analysis below. "
        f"Be concise and precise. Reference specific figures or sections where relevant.\n\n"
        f"--- ANALYSIS REPORT ---\n{context}\n--- END OF REPORT ---"
    )

    messages = [{"role": m.role, "content": m.content} for m in body.history]
    messages.append({"role": "user", "content": body.message})

    client   = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        system=system_prompt,
        messages=messages,
    )
    return JSONResponse({"reply": response.content[0].text})


# ── Two-company Comparison Chat ───────────────────────────────────────────────

class _CompareRequest(BaseModel):
    """
    /compare body:
      job_ids — exactly 2 completed job IDs to compare
      message — user's question about the two companies
      history — conversation history (role/content pairs)
    """
    job_ids: List[str]
    message: str
    history: List[_ChatMessage] = []


@app.post("/compare")
def compare(body: _CompareRequest) -> JSONResponse:
    """
    Answer questions that compare two completed analyses side-by-side.

    Builds a combined context from both jobs' commentary (~6 K tokens total)
    and sends it to Claude as the system prompt. No RAG — direct injection is
    sufficient for 2 companies at this scale.
    """
    if len(body.job_ids) != 2:
        raise HTTPException(400, "Exactly 2 job_ids are required for comparison")
    if not ANTHROPIC_API_KEY:
        raise HTTPException(503, "ANTHROPIC_API_KEY is not configured on this server")

    analyses = []
    for job_id in body.job_ids:
        job = get_job(job_id)
        if job and job.status == "done":
            commentary   = job.commentary
            company_name = job.company_name
        else:
            detail = get_job_detail(job_id)
            if not detail or detail.get("status") != "done":
                raise HTTPException(404, f"Analysis {job_id!r} not found or not yet complete")
            commentary   = detail.get("commentary") or {}
            company_name = detail.get("company_name", "Unknown")

        if not commentary:
            raise HTTPException(400, f"No analysis context available for job {job_id!r}")

        context = "\n\n".join(
            f"#### {label}\n{commentary[key]}"
            for key, label in COMMENTARY_SECTIONS.items()
            if key in commentary and commentary[key]
        )
        analyses.append({"name": company_name, "context": context})

    system_prompt = (
        "You are a senior equity analyst. You have two AI-generated financial analyses "
        "below. Answer the user's comparative questions using only the analyses provided. "
        "Be concise, precise, and cite specific figures where relevant.\n\n"
        f"=== COMPANY 1: {analyses[0]['name']} ===\n"
        f"{analyses[0]['context']}\n\n"
        f"=== COMPANY 2: {analyses[1]['name']} ===\n"
        f"{analyses[1]['context']}\n\n"
        "=== END OF ANALYSES ==="
    )

    messages = [{"role": m.role, "content": m.content} for m in body.history]
    messages.append({"role": "user", "content": body.message})

    client   = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        system=system_prompt,
        messages=messages,
    )
    return JSONResponse({
        "reply":    response.content[0].text,
        "companies": [a["name"] for a in analyses],
    })


# ── Chat with Uploaded PDF (on-the-fly extraction + comparison) ───────────────

def _fd_to_compare_context(fd) -> dict:
    """Serialize FinancialData to a compact dict suitable for comparison chat context."""
    years = fd.sorted_years()
    rows = []
    for yr in years:
        is_ = fd.get_income_statement(yr)
        bs  = fd.get_balance_sheet(yr)
        cf  = fd.get_cash_flow(yr)
        row: dict = {"year": yr}
        if is_:
            row["revenue"]      = is_.revenue
            row["pat"]          = is_.pat
            row["ebitda"]       = is_.ebitda
            row["ebit"]         = is_.ebit
            row["gross_profit"] = is_.gross_profit
            row["interest"]     = is_.interest_expense
            row["eps"]          = is_.eps_basic
        if bs:
            row["total_assets"]   = bs.total_assets
            row["total_equity"]   = bs.total_equity
            row["long_term_debt"] = bs.long_term_debt
            row["cash"]           = bs.cash_and_equivalents
        if cf:
            row["cfo"]   = cf.cash_from_operations
            row["capex"] = cf.capex
            row["fcf"]   = (cf.cash_from_operations or 0) + (cf.capex or 0) if cf.cash_from_operations is not None else None
        rows.append(row)
    return {
        "company_name": fd.company_name,
        "currency":     fd.currency,
        "unit":         fd.unit,
        "fiscal_years": years,
        "financials":   rows,
    }


def _ctx_to_text(ctx: dict) -> str:
    """Format a compare_context dict as readable text for the system prompt."""
    name  = ctx.get("company_name", "Uploaded Company")
    unit  = ctx.get("unit", "")
    curr  = ctx.get("currency", "")
    lines = [f"Company: {name}  |  Currency: {curr}  |  Unit: {unit}", ""]
    headers = ["Year", "Revenue", "Gross Profit", "EBITDA", "EBIT", "PAT", "EPS",
               "Total Assets", "Equity", "LT Debt", "Cash", "CFO", "CapEx", "FCF"]
    lines.append(" | ".join(headers))
    lines.append("-" * 120)
    for row in ctx.get("financials", []):
        def _v(k): return f"{row[k]:,.0f}" if row.get(k) is not None else "--"
        lines.append(
            f"{row['year']} | {_v('revenue')} | {_v('gross_profit')} | {_v('ebitda')} | "
            f"{_v('ebit')} | {_v('pat')} | {_v('eps')} | {_v('total_assets')} | "
            f"{_v('total_equity')} | {_v('long_term_debt')} | {_v('cash')} | "
            f"{_v('cfo')} | {_v('capex')} | {_v('fcf')}"
        )
    return "\n".join(lines)


@app.post("/chat/{job_id}/compare-with-file")
async def compare_with_file(
    job_id: str,
    file: Optional[UploadFile] = File(default=None),
    message: str = Form(...),
    history: str = Form(default="[]"),
    company_name: str = Form(default=""),
    compare_context: str = Form(default=""),
) -> JSONResponse:
    """
    Upload a second annual report PDF and get an instant comparison with the
    already-analysed company identified by job_id.

    First turn: send `file` (PDF). The endpoint runs the full extraction pipeline
    on the uploaded PDF and returns `compare_context` (a compact JSON string).

    Subsequent turns: omit `file`, pass back the `compare_context` string received
    in the previous response. No re-extraction needed.
    """
    if not ANTHROPIC_API_KEY:
        raise HTTPException(503, "ANTHROPIC_API_KEY is not configured on this server")

    # ── Fetch existing job's context ─────────────────────────────────────────
    job = get_job(job_id)
    if job and job.status == "done":
        commentary   = job.commentary or {}
        company_a    = job.company_name or "Company A"
        metrics_a    = job.metrics or {}
    else:
        detail = get_job_detail(job_id)
        if not detail or detail.get("status") != "done":
            raise HTTPException(404, "Base analysis not found or not yet complete")
        commentary = detail.get("commentary") or {}
        company_a  = detail.get("company_name", "Company A")
        metrics_a  = detail.get("metrics") or {}

    # ── Build Company A context string ────────────────────────────────────────
    context_a = "\n\n".join(
        f"#### {label}\n{commentary[key]}"
        for key, label in COMMENTARY_SECTIONS.items()
        if key in commentary and commentary[key]
    )

    # ── Company B: extract from uploaded file OR reuse cached context ─────────
    ctx_b: dict = {}

    if file and file.filename:
        # Save upload to a temp file
        import tempfile, os
        suffix = Path(file.filename).suffix.lower() or ".pdf"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            tmp_path = tmp.name

        try:
            from agents.extractor import extract_from_pdf
            loop = asyncio.get_event_loop()
            default_years = list(range(datetime.now().year - 4, datetime.now().year + 1))
            fd_b = await loop.run_in_executor(
                None,
                lambda: extract_from_pdf(
                    path=tmp_path,
                    company_name=company_name or Path(file.filename).stem,
                    fiscal_years=default_years,
                    currency="INR",
                    unit="Crores",
                )
            )
            ctx_b = _fd_to_compare_context(fd_b)
        finally:
            os.unlink(tmp_path)

    elif compare_context:
        try:
            ctx_b = json.loads(compare_context)
        except Exception:
            raise HTTPException(400, "Invalid compare_context — must be the JSON string from a previous response")
    else:
        raise HTTPException(400, "Either a PDF file or compare_context from a previous turn is required")

    company_b = ctx_b.get("company_name") or company_name or "Uploaded Company"
    context_b = _ctx_to_text(ctx_b)

    # ── Build comparison system prompt ────────────────────────────────────────
    system_prompt = (
        "You are a senior equity analyst comparing two companies using financial data below.\n"
        "Answer the user's questions precisely, cite specific figures, and highlight key differences.\n"
        "If a figure is unavailable for one company, note it explicitly rather than guessing.\n\n"
        f"=== COMPANY A: {company_a} (full AI analysis) ===\n"
        f"{context_a}\n\n"
        f"=== COMPANY B: {company_b} (extracted financials) ===\n"
        f"{context_b}\n\n"
        "=== END OF DATA ==="
    )

    # ── Call Claude ───────────────────────────────────────────────────────────
    try:
        hist = json.loads(history) if history else []
    except Exception:
        hist = []

    messages = [{"role": m["role"], "content": m["content"]} for m in hist[-20:]]
    messages.append({"role": "user", "content": message})

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        system=system_prompt,
        messages=messages,
    )

    return JSONResponse({
        "reply":               response.content[0].text,
        "compare_context":     json.dumps(ctx_b),
        "upload_company_name": company_b,
    })
