# CLAUDE.md - FinAnalyse Project Context

> This file is the canonical context document for Claude Code sessions on this project.
> Read this before doing anything. Treat it as the source of truth for architectural decisions,
> constraints, and conventions. Update it whenever a significant decision is made.

---

## Project Identity

| Field | Value |
|-------|-------|
| Product name | FinAnalyse |
| Hackathon | Nurix hack-apr-26 |
| Stage branch | `stage` (default - all work goes here) |
| Repo naming | Must follow `nurixlabs/team-<team-name>` pattern |
| Judge review paths | `docs/PRD.md`, `docs/LLD.md` |
| Reference output | `reference_docs/` - Reliance Industries Financial Modeling Report (PDF) + Colgate Excel model |
| UI design reference | `web-design/` - source of truth for design language (colors, fonts, animations) |

---

## Deadlines (HARD)

| Artifact | File | Deadline | Status |
|----------|------|----------|--------|
| PRD | `docs/PRD.md` | 9 Apr 2026, 5:00 PM IST | Done |
| LLD | `docs/LLD.md` | 10 Apr 2026, 12:00 AM IST | Done |
| Code | `service-*/` | 13 Apr 2026, 12:00 AM IST | In progress |

**All pushes must go to the `stage` branch.**

---

## Product Vision (Summary)

FinAnalyse takes a company's annual report PDF and automatically produces:
1. A **19-sheet Excel workbook** - the primary output artifact - with live formulas, charts, DCF, WACC, beta regression, VaR simulation, DuPont, and more; matching institutional equity research standards
2. A **Word report** - AI-written investment commentary across 7 sections
3. **6 prioritized analyst recommendations** - specific, figure-cited next steps
4. A **contextual chatbot** - grounded in the completed analysis; supports single-company Q&A and two-company comparison
5. **Google login** - per-user report collections; JWT auth

Source of truth for product vision: `idea.md` in project root.
Reference output format: `reference_docs/1757434374099.pdf` (Reliance Financial Modeling Report).

---

## Repo Structure

```
Team-PPO-nahi-milega/
├── docs/
│   ├── PRD.md                      <- judge-reviewed
│   └── LLD.md                      <- judge-reviewed
├── service-backend/                <- Python FastAPI + pipeline
│   ├── helm/
│   │   ├── nurix-service/          <- Helm chart (do not delete)
│   │   └── Dockerfile              <- Python 3.11-slim custom Dockerfile
│   ├── config/
│   │   ├── deploy.yaml             <- helmReleaseName: finanalyse-backend
│   │   └── secrets.json            <- ANTHROPIC_API_KEY, GOOGLE_*, JWT_SECRET
│   └── src/                        <- application source
├── service-frontend/               <- Next.js 14 UI
│   ├── helm/
│   │   ├── nurix-service/          <- Helm chart (do not delete)
│   │   └── nextjs-service.Dockerfile
│   ├── config/
│   │   ├── deploy.yaml             <- helmReleaseName: finanalyse-frontend
│   │   └── secrets.json            <- NEXT_PUBLIC_API_URL, NEXT_PUBLIC_FRONTEND_URL
│   ├── public/                     <- logo assets (logo_cropped.png, logo.png)
│   ├── src/                        <- Next.js App Router source
│   ├── package.json                <- at service-frontend/ root (Dockerfile expects it here)
│   ├── next.config.js              <- output: 'standalone' (required by Dockerfile)
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── postcss.config.js
├── web-design/                     <- UI reference (React prototype - do not deploy)
├── reference_docs/                 <- Reliance PDF + Colgate Excel
├── .github/
│   └── workflows/
│       └── deploy.yml              <- pipeline stub, DO NOT EDIT
└── README.md
```

**Critical rules:**
- Service folders MUST be named `service-<something>` - pipeline only triggers on `service-*/**`
- Do not delete `helm/` directories inside service folders
- `docs/PRD.md` and `docs/LLD.md` must not be renamed or moved
- Do not create a top-level `backend/` or `frontend/` folder
- Do not push to any branch other than `stage`
- Do not edit `.github/workflows/deploy.yml`

---

## Infrastructure (hack-apr-26 AWS Account)

| Resource | Value |
|----------|-------|
| AWS Account | hack-apr-26 (632421564644) |
| Region | ap-south-1 (Mumbai) |
| EKS Cluster | in-hack-eks-01 |
| ECR Registry | 632421564644.dkr.ecr.ap-south-1.amazonaws.com |
| ECR path pattern | `<team-repo>/<service-folder>/` |
| RDS | in-hack-mysql (MySQL 8.0, private subnet, single-AZ) |
| ElastiCache | in-hack-cache-01 (Valkey 8.1, multi-AZ capable) |
| Namespace | `team-ppo-nahi-milega` |
| helmReleaseName (backend) | `finanalyse-backend` |
| helmReleaseName (frontend) | `finanalyse-frontend` |
| Backend URL | `https://finanalyse-backend-in.hack.nurixlabs.tech` |
| Frontend URL | `https://finanalyse.hack.nurixlabs.tech` |

**Networking:** Private subnets for EKS nodes and data stores. VPC: 172.19.0.0/16.

CI/CD flow:
```
push to stage (service-*/** changed)
  -> .github/workflows/deploy.yml (stub, do not touch)
    -> hack-central-apr-26/deploy.yml
      -> detect changed service-* folders
        -> parallel per service:
          -> docker build -> push to ECR
          -> helm upgrade --install -> EKS namespace
```

---

## Technology Stack

### Backend (`service-backend/src/`)

| Layer | Choice | Notes |
|-------|--------|-------|
| Runtime | Python 3.11 | Superior PDF/Excel ecosystem |
| Framework | FastAPI | Async, Pydantic v2, BackgroundTasks |
| Persistence | SQLite WAL (`outputs/finanalyse.db`) | Zero infra; ephemeral on pod restart (no PV); `PRAGMA foreign_keys` intentionally OFF |
| PDF parsing | `pdfplumber` + Claude API | Two-pass; local first, AI gap-fill if confidence < 0.75 |
| Excel generation | `xlsxwriter` | 19-sheet workbook with live formulas |
| Word generation | `python-docx` | 7-section AI commentary report |
| AI SDK | `anthropic` + `tenacity` | `claude-sonnet-4-6`; retry 3x with backoff |
| Stock data | `yfinance` | 2-year weekly/daily prices for Beta and VaR sheets |
| Auth | `python-jose[cryptography]` + `httpx` | Google OAuth2 + JWT (HS256, 30-day expiry) |
| Rate limiting | `slowapi` | 10 `/analyze` requests/minute per IP |
| CORS | FastAPI `CORSMiddleware` | Origins from `CORS_ORIGINS` env var |
| Container | Python 3.11-slim | `uvicorn web.app:app` on port 8000 |

### Frontend (`service-frontend/`)

| Layer | Choice | Notes |
|-------|--------|-------|
| Framework | Next.js 14 (App Router) | `output: 'standalone'` for Docker |
| Language | TypeScript | Strict mode |
| Styling | Tailwind CSS + custom CSS | Design system in `app/globals.css` |
| Icons | lucide-react | Same icons as web-design reference |
| Auth | JWT in localStorage | Key: `finanalyse_token`; sent as `Authorization: Bearer` |
| API | `lib/api.ts` helpers | `NEXT_PUBLIC_API_URL` env var |
| Container | Node 22 Alpine (standalone) | Yarn build; port 3000 |

### Frontend Design System (from `web-design/` reference - match exactly)

- **Background:** `#070a0f` base; floating radial gradient orbs; 64px grid overlay; animated particles
- **Fonts:** Space Grotesk (headlines/labels), DM Sans (body), JetBrains Mono (code)
- **Primary accent:** Electric Blue `#3B82F6`; secondary: cyan `#06b6d4`, purple `#8b5cf6`, orange `#f97316`, green `#10b981`
- **Components:** Glassmorphism cards (`backdrop-filter: blur(12-24px)`); sticky header with blur
- **Animations:** orb-float, particle-float, fade-in, shimmer, pulse-ring, scroll-triggered `.animate-on-scroll`
- **RULE: Never use the n-dash character (--) in any frontend file.** Use a regular hyphen (-) instead.

### AI / LLM

- **Primary model:** `claude-sonnet-4-6`
- **Key name:** `ANTHROPIC_API_KEY` (injected via secrets.json -> GitHub Secrets -> pod env)
- **Extraction:** tool-use / structured JSON via `EXTRACTION_TOOL` schema
- **Commentary:** freeform; 7 sections; figures cited inline
- **Chatbot:** commentary JSON injected as system prompt; 20-pair history cap

---

## Pipeline Architecture (6 Steps + Field Schema Pre-step)

Runs as a FastAPI `BackgroundTask`; `job_id` returned immediately; frontend polls `/status/{job_id}`.

```
0. Field Schema - FinancialFieldSchemaAgent (agents/field_schema_agent.py): non-fatal pre-step before extraction
               -> renders PDF financial pages as JPEG images, sends to Claude with tool schema
               -> identifies all non-standard field names (extra_cost_items, extra_nca_items, etc.) present in this specific PDF
               -> returns FinancialFieldSchema.to_extraction_hints() dict passed to extractor
               -> extraction sub-agents (_IS_TOOL, _BS_TOOL, _CF_TOOL) receive FIELD SCHEMA HINTS in system prompt
                  so they know exactly which custom line items to populate in extra_* dicts
               -> non-fatal: returns None on any failure; extraction continues without hints

1. Extract    - pdfplumber (Pass 1) -> confidence scored per field; strict=False + PyMuPDF fallback for older PDFs
               -> large PDF handling (> PDF_SMALL_THRESHOLD pages):
                    1. PyMuPDF TOC detection (_navigate_toc_pymupdf) - reads embedded TOC, zero API calls, millisecond speed
                    2. Falls back to API-based page detection (_detect_financial_pages) if no TOC found
                    3. Page range capped at PDF_MAX_SECTION_PAGES=60 to limit Claude payload size
               -> if aggregate confidence < 0.75 OR no revenue found: Claude API tool-use (Pass 2)
               -> merge: iterate over UNION of local+API fiscal years; local values win; API fills nulls
               -> _merge_stmt uses Pydantic model_fields (NOT dataclasses.fields - these are Pydantic models)
               -> validate relevance (reject if confidence < 0.25 or no revenue)
               -> currency conversion: if user-selected currency != extracted currency, fetch live FX rate
                  via yfinance ({FROM}{TO}=X ticker) and multiply all monetary fields in IS/BS/CF
                  (skips: effective_tax_rate, extraction_confidence, shares_outstanding, metadata)
                  Source: utils/currency_converter.py; called via _step_convert_currency in app.py
               -> _step_backfill_derived_fields runs after currency conversion:
                    - IS D&A backfilled from Cash Flow add-back when IS D&A is None
                    - gross_profit = revenue - abs(cogs) when gross_profit is None (IT companies)
                    - ebit = pbt + interest_expense when ebit is None
                    - ebitda = ebit + depreciation when ebitda is None
                  This ensures Gross Margin, EBITDA Margin, and EBIT are populated in Word report,
                  metrics, ratios, and Excel for companies that don't state these as standalone lines.

2. Commentary - Claude API: 7-section narrative dict
               (executive_summary, revenue_analysis, profitability_analysis,
                balance_sheet_analysis, cash_flow_analysis, key_risks, key_strengths)

3. Sheet Insights - Claude API: single call returning Dict[sheet_name, List[str]] with 2-3 analyst-grade
               insights per sheet; non-fatal (None passed to Excel step if this fails);
               written into each sheet via openpyxl post-processing after xlsxwriter closes the file;
               panel placed 2 cols right of last data column, vertically centered in used rows

4. Excel      - xlsxwriter: 19-sheet workbook (non-fatal - Word report still generates if Excel fails)
               -> yfinance fetch for Beta/VaR sheets (if ticker provided)

5. Report     - python-docx: Word report (cover, 7 commentary sections, ratios table, disclaimer)

6. Next Steps - Claude API: 6 prioritized analyst recommendations
               (>=1 high, >=2 medium, >=1 low; each cites specific figures)
```

Commentary JSON + next steps JSON persisted to SQLite at completion - powers chatbot and comparison chat permanently.

---

## Excel Workbook - 19 Sheets (ALL COMPLETE)

| # | Sheet | Source file |
|---|-------|-------------|
| 1 | Cover - company profile, KPI summary | `excel_builder.py` |
| 2 | Income Statement - all years, YoY growth, CAGR | `excel_builder.py` |
| 3 | Balance Sheet - all years, PASS/FAIL check | `excel_builder.py` |
| 4 | Cash Flow - CFO/CFI/CFF/FCF, reconciliation | `excel_builder.py` |
| 5 | Common Size - IS as % of Revenue; BS as % of Total Assets | `new_sheets_builder.py` |
| 6 | Ratio Analysis - 30+ ratios, Mean/Median, red-flag highlights | `excel_builder.py` |
| 7 | Forecasting - WMA 5-year projection (Revenue, EBITDA, EBT, EPS) | `new_sheets_builder.py` |
| 8 | Beta Regression - 2-year weekly vs NIFTY 50; Blume-adjusted beta | `new_sheets_builder.py` |
| 9 | WACC - CAPM cost of equity, cost of debt, capital structure, sanity checks | `valuation_builder.py` |
| 10 | DCF Valuation - FCFF model, terminal value, sensitivity grid | `valuation_builder.py` |
| 11 | DDM Valuation - dividend discount model | `valuation_builder.py` |
| 12 | Comparable Comps - EV/Revenue, EV/EBITDA, P/E vs peers | `valuation_builder.py` |
| 13 | VaR & Simulation - historical VaR (4 levels); Monte Carlo 10k paths | `new_sheets_builder.py` |
| 14 | DuPont Analysis - 3-factor ROE decomposition; Mean/Median columns | `new_sheets_builder.py` |
| 15 | Working Capital - WC trend, DSO, DIO, DPO, cash conversion cycle | `excel_builder.py` |
| 16 | Settings - user-editable Rf, ERP, beta, tax rate, terminal growth | `excel_builder.py` |
| 17 | Verification - BS equation, CF reconciliation, PAT consistency | `excel_builder.py` |
| 18 | Chart Data - hidden helper ranges for 6 embedded charts | `charts_builder.py` |
| 19 | Charts - 6 embedded charts (revenue trend, margins, CF, FCF, returns) | `charts_builder.py` |

**Convention:** All formulas via `formula_registry.py`. All formatting via `excel_styles.py` StyleBook. Never hardcode cell references or format strings in sheet builders.

**Fully dynamic IS/BS/CF templates:** `_build_is`, `_build_bs`, `_build_cf` in `excel_builder.py` assign row numbers at runtime. Only fields with actual data get rows - no spare rows, no hardcoded limits. The module-level `IS: dict`, `BS: dict`, `CF: dict` start empty and are populated via `.clear(); .update()` at the end of each builder so all downstream code sees the correct dynamic row numbers. Section totals use `=SUM({cx}{section_start}:{cx}{total_row - 1})` spanning the entire section regardless of how many extra items are present.

**Extra items (no limits):** `extra_cost_items`, `extra_below_ebit_items` (IS), `extra_ca_items`, `extra_nca_items`, `extra_cl_items`, `extra_ncl_items` (BS), `extra_cfo_items` (CF) — all `Optional[Dict[str, float]]` on Pydantic models and in all three Claude sub-agent tool schemas (`_IS_TOOL`, `_BS_TOOL`, `_CF_TOOL` in `extractor.py`). Every discovered extra field gets its own row. No upper bound.

**Downstream key safety:** All builders that cross-reference IS/BS/CF rows (Ratios, Verification, Common Size) use `.get(key, 0)` for optional keys. Row 0 produces an invalid Excel reference (`!B0`) that `IFERROR` catches — safe at both Python and Excel level.

---

## API Routes (Backend)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/analyze` | Optional | Start pipeline; rate-limited 10/min/IP |
| POST | `/upload-chunk` | - | Chunked upload (large PDFs up to 1 GB) |
| POST | `/upload-finalize/{upload_id}` | - | Assemble chunks |
| POST | `/auto-detect` | - | Detect company name + fiscal years from PDF |
| GET | `/status/{job_id}` | - | Poll progress; falls back to SQLite on pod restart |
| GET | `/download/{job_id}/excel` | - | Download `.xlsx` |
| GET | `/download/{job_id}/report` | - | Download `.docx` |
| GET | `/history` | Optional | List analyses; filters by user when JWT present |
| GET | `/history/{job_id}` | - | Full detail for one analysis |
| DELETE | `/history/{job_id}` | - | Delete a job record |
| POST | `/chat/{job_id}` | - | Single-company chatbot |
| POST | `/compare` | - | Two-company comparison chat (`{job_ids:[id1,id2], message, history}`) |
| GET | `/auth/google` | - | Redirect to Google OAuth consent page |
| GET | `/auth/callback` | - | Exchange code -> upsert user -> issue JWT -> redirect to frontend |
| GET | `/auth/me` | Required | Return current user profile |
| GET | `/health` | - | Liveness/readiness probe |

---

## Auth Architecture

**Backend (`web/auth.py`):**
- Google OAuth2 via `httpx` (no heavy OAuth library)
- JWT issued with `python-jose` (HS256, 30-day expiry)
- `JWT_SECRET`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` from env
- FastAPI dependencies: `get_current_user` (raises 401), `get_optional_user` (returns None)

**Frontend (`lib/auth.ts`):**
- Token stored as `finanalyse_token` in localStorage
- `handleAuthCallback()` reads `?token=` from URL after Google redirect, stores it, strips from URL; **returns `true` if a fresh token was found, `false` otherwise** — use return value to decide whether to redirect
- All API calls in `lib/api.ts` add `Authorization: Bearer <token>` when token present

**Flow:**
1. User clicks "Log In" or "Sign Up" -> frontend redirects to `${API_URL}/auth/google`
2. Backend redirects to Google consent
3. Google redirects to `${API_URL}/auth/callback?code=...`
4. Backend exchanges code, upserts user in `users` table, issues JWT
5. Backend redirects to `${FRONTEND_URL}?token=<jwt>`
6. Frontend reads token, stores in localStorage, strips from URL

---

## Database Schema (SQLite)

```sql
users  (id TEXT PK, google_id TEXT UNIQUE, email, name, picture, created_at, last_login)
jobs   (id TEXT PK, status, company_name, currency, unit, fiscal_years JSON,
        error, created_at, finished_at, user_id FK->users)
reports (job_id TEXT PK FK->jobs CASCADE, report_path, excel_path,
         commentary JSON, next_steps JSON, metrics JSON)
```

- WAL mode enabled; parameterized queries only
- `recover_stuck_jobs()` called on startup - marks queued/running jobs as error after pod restart
- `/history` filters by `user_id` when authenticated; returns all jobs when unauthenticated (demo mode)

---

## Backend Source Layout (`service-backend/src/`)

```
agents/
  extractor.py          - two-pass extraction orchestrator
  pdf_parser.py         - pdfplumber local extraction (Pass 1)
  analyzer.py           - Claude API commentary, next steps, and sheet insights
  excel_builder.py      - 19-sheet workbook orchestrator + sheets 1-4, 6, 15-19
  new_sheets_builder.py - sheets 5, 7, 8, 13, 14 (Common Size, Forecasting, Beta, VaR, DuPont)
  valuation_builder.py  - sheets 9-12 (WACC, DCF, DDM, Comps)
  charts_builder.py     - sheets 18-19 (Chart Data + Charts)
  report_generator.py   - python-docx Word report
  verifier.py           - post-build cross-checks

utils/
  formula_registry.py     - all Excel formulas (never hardcode in builders)
  excel_styles.py         - StyleBook: navy/gold theme, all format objects
  pdf_handler.py          - PDF load, base64 encode, page extraction
  logger.py               - rotating file log to outputs/logs/
  currency_converter.py   - live FX conversion via yfinance; convert_financial_data(fd, target_currency)

web/
  app.py                - FastAPI routes + BackgroundTasks pipeline + CORS + rate limiting
  auth.py               - Google OAuth2 + JWT issue/verify + FastAPI dependencies
  jobs.py               - in-memory thread-safe job store
  db.py                 - SQLite persistence (users + jobs + reports tables)

config/settings.py      - all constants, thresholds, paths, valuation defaults
                          key constants: PDF_SMALL_THRESHOLD, PDF_TOC_PAGES, PDF_MAX_SECTION_PAGES=60
schemas/extraction_tool_schema.py - Claude tool-use JSON schema
prompts/                - extraction_system.txt, extraction_user.txt, verification_system.txt
models/                 - FinancialData, IncomeStatement, BalanceSheet, CashFlowStatement
errors.py               - typed exception hierarchy (FinAnalysisError subclasses)
```

---

## Frontend Source Layout (`service-frontend/src/`)

```
app/
  globals.css           - full design system (CSS variables, animations, utilities)
  layout.tsx            - root layout with fonts + animated background particles/shapes
  page.tsx              - landing page (hero, how it works, features, stats, CTA)
  analyse/page.tsx      - analysis page (upload sidebar, progress, downloads, chat widget)
  reports/page.tsx      - reports history (table, filters, download/delete actions)
  api/health/route.ts   - GET /api/health -> {status:'ok'}

lib/
  api.ts                - API helpers; NEXT_PUBLIC_API_URL; auth headers
  auth.ts               - token storage, handleAuthCallback(), decodeTokenPayload()
```

---

## GitHub Secrets Required

Register with: `gh secret set <NAME> --repo nurixlabs/team-ppo-nahi-milega --body '<value>'`

| Secret name | Used by | Purpose |
|-------------|---------|---------|
| `anthropic_api_key` | backend | Claude API |
| `google_client_id` | backend | Google OAuth app client ID |
| `google_client_secret` | backend | Google OAuth app client secret |
| `google_redirect_uri` | backend | `https://finanalyse-backend-in.hack.nurixlabs.tech/auth/callback` |
| `jwt_secret` | backend | Random 256-bit string for JWT signing |
| `next_public_api_url` | frontend | `https://finanalyse-backend-in.hack.nurixlabs.tech` |
| `next_public_frontend_url` | frontend | `https://finanalyse.hack.nurixlabs.tech` |

---

## Security

- All secrets via `config/secrets.json` -> GitHub Secrets -> pod env; never in source code
- File upload: PDF/JSON only; 50 MB direct limit; 1 GB chunked limit; UUID-named temp files
- SQLite: parameterized queries only; no raw SQL string formatting
- Rate limiting: 10 `/analyze` requests/minute per IP (slowapi)
- CORS: origins from `CORS_ORIGINS` env var; production default is production frontend URL only (no localhost); local dev uses `src/.env` to override
- JWT: HS256, 30-day expiry; stored in localStorage (acceptable for hackathon scope)

---

## Observability

- Per-step progress log: `job.log(step, message, done=bool)` - surfaced via `/status/{job_id}`
- Rotating log file: `outputs/logs/{YYYYMMDD}.log` (10 MB max, 5 backups)
- Health endpoint: `GET /health` -> `{status:"ok"}` (backend) and `GET /api/health` (frontend)
- Startup recovery: stuck jobs automatically marked as error on pod restart

---

## Deployment

- Each service deploys independently on push to `stage` when `service-*/**` files change
- Backend: Python 3.11-slim; `uvicorn web.app:app` port 8000; `outputs/` auto-created on startup
- Frontend: Node 22 Alpine standalone build; `node server.js` port 3000
- Rollback backend: `helm rollback finanalyse-backend -n team-ppo-nahi-milega`
- Rollback frontend: `helm rollback finanalyse-frontend -n team-ppo-nahi-milega`

### Manual Deploy (bypass CI - use when GitHub Actions is blocked)

CI is currently blocked: `startup_failure` on all runs because org-level `HACK_AWS_*` secrets are not scoped to our repo. Until fixed by org admin, use manual deploy below.

**Prerequisites:** AWS SSO profile `hack-apr-26` configured and active (`aws sso login --profile hack-apr-26`)

#### Step 0 — ECR login (required for both services)

```bash
aws ecr get-login-password --region ap-south-1 --profile hack-apr-26 \
  | docker login --username AWS --password-stdin \
    632421564644.dkr.ecr.ap-south-1.amazonaws.com
```

#### Deploy backend

```bash
cd service-backend

# 1. Generate stripped Helm values
python3 - <<'PYEOF'
import yaml
pipeline_keys = {"helmReleaseName", "namespace", "helmChart", "dockerfilePath", "image", "docker"}
with open("config/deploy.yaml") as f:
    cfg = yaml.safe_load(f) or {}
helm_values = {k: v for k, v in cfg.items() if k not in pipeline_keys}
with open("/tmp/helm-values-be.yaml", "w") as f:
    yaml.dump(helm_values, f, default_flow_style=False)
PYEOF

# 2. Build (MUST use --platform linux/amd64 — EKS nodes are x86_64, local Mac is ARM64)
DOCKER_BUILDKIT=1 docker build --platform linux/amd64 \
  --file helm/Dockerfile \
  --tag 632421564644.dkr.ecr.ap-south-1.amazonaws.com/team-ppo-nahi-milega/service-backend:latest \
  .

# 3. Push
docker push 632421564644.dkr.ecr.ap-south-1.amazonaws.com/team-ppo-nahi-milega/service-backend:latest

# 4. Helm upgrade
helm upgrade --install finanalyse-backend ./helm/nurix-service \
  --namespace team-ppo-nahi-milega \
  -f /tmp/helm-values-be.yaml \
  --set fullnameOverride="finanalyse-backend" \
  --set application.name="finanalyse-backend" \
  --set "namespace.name=team-ppo-nahi-milega" \
  --set "service.name=finanalyse-backend" \
  --set "application.image.registry=632421564644.dkr.ecr.ap-south-1.amazonaws.com" \
  --set "application.image.repository=team-ppo-nahi-milega/service-backend" \
  --set "application.image.tag=latest" \
  --set "global.environment=hack" \
  --set "global.regionCode=in" \
  --wait --timeout 5m0s
```

#### Deploy frontend

```bash
cd service-frontend

# 1. Generate stripped Helm values
python3 - <<'PYEOF'
import yaml
pipeline_keys = {"helmReleaseName", "namespace", "helmChart", "dockerfilePath", "image", "docker"}
with open("config/deploy.yaml") as f:
    cfg = yaml.safe_load(f) or {}
helm_values = {k: v for k, v in cfg.items() if k not in pipeline_keys}
with open("/tmp/helm-values-fe.yaml", "w") as f:
    yaml.dump(helm_values, f, default_flow_style=False)
PYEOF

# 2. Build — .env.staging is copied to .env.local at build time (NEXT_PUBLIC_* vars baked in)
DOCKER_BUILDKIT=1 docker build --platform linux/amd64 \
  --file helm/nextjs-service.Dockerfile \
  --build-arg BUILD_ENV=staging \
  --build-arg CI=true \
  --tag 632421564644.dkr.ecr.ap-south-1.amazonaws.com/team-ppo-nahi-milega/service-frontend:latest \
  .

# 3. Push
docker push 632421564644.dkr.ecr.ap-south-1.amazonaws.com/team-ppo-nahi-milega/service-frontend:latest

# 4. Helm upgrade
helm upgrade --install finanalyse-frontend ./helm/nurix-service \
  --namespace team-ppo-nahi-milega \
  -f /tmp/helm-values-fe.yaml \
  --set fullnameOverride="finanalyse-frontend" \
  --set application.name="finanalyse-frontend" \
  --set "namespace.name=team-ppo-nahi-milega" \
  --set "service.name=finanalyse-frontend" \
  --set "application.image.registry=632421564644.dkr.ecr.ap-south-1.amazonaws.com" \
  --set "application.image.repository=team-ppo-nahi-milega/service-frontend" \
  --set "application.image.tag=latest" \
  --set "global.environment=hack" \
  --set "global.regionCode=in" \
  --wait --timeout 5m0s
```

#### Quick env-var patch (no rebuild needed)

To update a single env var on a running pod without rebuilding the image:
```bash
kubectl set env deployment/finanalyse-backend \
  SOME_VAR="new-value" \
  -n team-ppo-nahi-milega
# triggers rolling restart automatically; wait with:
kubectl rollout status deployment/finanalyse-backend -n team-ppo-nahi-milega
```

**Critical Helm flags (do not omit):**
- `--set "namespace.name=..."` - chart templates expect a map, `config/deploy.yaml` has a string; CI strips the key and injects via `--set`
- `--set "service.name=finanalyse-backend"` (or `finanalyse-frontend`) - without this, both releases name their Service after the namespace and conflict
- `--set "global.environment=hack"` - NOT `stage`; the ALB group is `{regionCode}-{environment}-eks-alb-ext` = `in-hack-eks-alb-ext`; using `stage` conflicts with another team using `internal` scheme
- `--set "global.regionCode=in"` - required or group name starts with `-` (invalid, ALB controller rejects it)
- Frontend `NEXT_PUBLIC_*` vars MUST be baked into the Docker image at build time via `.env.staging`; runtime pod env vars do NOT affect them
- Backend `FRONTEND_URL` is now in `deploy.yaml` env block; no need to pass via `--set-string` unless overriding

**ALB group used:** `in-hack-eks-alb-ext` (shared internet-facing ALB, already exists in account)

---

## Pascal.ai Feature Gap (reference_docs/pascal-fin-model*.md)

Features Pascal has; status in FinAnalyse:

| Feature | Pascal | FinAnalyse | Notes |
|---------|--------|------------|-------|
| **Source linking** (every number → page citation) | Yes (P0) | **Implemented** | citations dict in IS/BS/CF models; sub-agent prompt records page numbers; Word report shows grey italic "p.XX" next to each value |
| Actuals vs. estimates comparison | Yes | No | Would need a prior-estimate store |
| Red-flag / outlier detection (>10% deviation) | Yes | No | Could add post-extraction anomaly pass |
| Confidence score surfaced to user | Yes | Partial | Stored internally, not shown in UI/report |
| Segment-level data extraction | Yes | No | We extract consolidated only |
| Management guidance extraction | Yes | No | We extract historicals only |
| Custom KPI tracking per company | Yes | No | |
| Earnings transcript parsing | Yes | No | Annual reports only |
| Comp table auto-refresh from live data | Yes | Partial | Static peer data in Comps sheet |
| Portfolio monitoring dashboard | Yes | No | |
| Batch model refresh (multi-company) | Yes | Partial | Multi-PDF upload exists |
| PE data room ingestion | Yes | No | |
| Excel add-in for direct workbook update | Yes | No | We generate new workbooks |

**Source linking implementation details:**
- `citations: Optional[Dict[str, str]]` added to `IncomeStatement`, `BalanceSheet`, `CashFlowStatement` in `models/financial_statements.py`
- `_CITATIONS_SCHEMA` constant added to `agents/extractor.py` and `schemas/extraction_tool_schema.py`; wired into `_IS_TOOL`, `_BS_TOOL`, `_CF_TOOL` properties and the single-pass `EXTRACTION_TOOL` schema
- Sub-agent system prompt in `_call_statement_agent()` includes SOURCE CITATION REQUIREMENT instruction
- `report_generator.py`: added `_add_cited_table()` function; `_income_table`, `_balance_sheet_table`, `_cash_flow_table` now pass `(value, citation)` tuples; citations render as small grey italic text (8pt, `_CITE_GRAY`) inline after each number

---

## Phase Completion Status

- [x] Phase 1 - Product analysis complete (`idea.md`)
- [x] Phase 2 - PRD v1.2 complete (`docs/PRD.md`)
- [x] Phase 3 - LLD complete (`docs/LLD.md`)
- [x] Phase 4 - Repo scaffolding (`service-backend/`, `service-frontend/`)
- [x] Phase 5 - Backend implementation:
  - [x] All 19 Excel sheets built and wired
  - [x] 6-step pipeline (extract, commentary, sheet insights, Excel, report, next steps)
  - [x] `/compare` two-company comparison chat
  - [x] Google OAuth2 + JWT auth (`web/auth.py`)
  - [x] SQLite users table; per-user job filtering
  - [x] CORS middleware + slowapi rate limiting
  - [x] `/status` SQLite fallback for pod-restart resilience
  - [x] Startup recovery for stuck jobs
- [x] Phase 6 - Frontend implementation:
  - [x] Landing page with scroll animations and Google login
  - [x] Analysis page with upload, progress polling, downloads, chat widget
  - [x] Reports history page with filters and actions
  - [x] JWT auth flow (handleAuthCallback, localStorage, Bearer header)
  - [x] Auto-detect on upload: PDF uploaded -> /auto-detect (first 5 pages) -> fills company name + fiscal years
  - [x] Independent scroll panes on analyse page (sidebar + main content scroll separately)
  - [x] Bug fixes: spinner animation, Image hydration, error field name alignment (error vs error_message)
  - [x] Vision fallback (Pass 3): pymupdf renders IS-keyword pages as JPEG -> Claude vision API when document-API gap-fill returns no revenue
  - [x] PipelineProgress redesigned: 5 numbered steps shown from start; dotted vertical connector acts as progress bar; active step glows white; done steps turn green
  - [x] Chat widget: react-markdown renders AI responses (bold, lists, headings); panel height increased to 700px; width 400px
  - [x] Google OAuth local dev: real credentials in service-backend/src/.env; backend restarts load them; hero badge dot blink removed
  - [x] Dynamic stat cards: `_compute_metrics` in `app.py` extracts revenue, gross margin %, FCF, D/E from FinancialData after extraction; stored on `job.metrics`; returned in `/status` response; `AnalysisHeader` uses real values with currency/unit-aware formatting; falls back to "--" when data is absent
  - [x] Dynamic extra rows in IS/BS/CF: spare-rows pattern; AI-discovered extra line items (extra_cost_items, extra_nca_items, extra_ca_items, etc.) written into pre-allocated blank rows; totals sum entire range so extras auto-contribute
  - [x] Fully dynamic IS/BS/CF sheet templates: `_build_is`, `_build_bs`, `_build_cf` in `excel_builder.py` now assign rows dynamically at runtime - only allocate rows for fields that have data, no spare-row limits; `IS`, `BS`, `CF` module-level dicts are populated via `.clear(); .update()` pattern so all downstream builders (_build_ratios, _build_verification, new_sheets_builder, etc.) see correct row numbers; `_has_data()` helper gates optional rows; `_extra_keys()` collects ALL extra_* items with no upper bound; downstream builders use `.get(key, 0)` for optional keys so `IFERROR` in Excel handles absent rows gracefully
  - [x] FinancialFieldSchemaAgent sub-agent (Step 0): `agents/field_schema_agent.py` identifies all financial statement fields from the PDF before value extraction; `_step_field_schema()` in `app.py` runs it and passes hints to `extract_from_pdf()` so extraction sub-agents know exactly which extra_* fields to populate; non-fatal - returns None on any failure; `_IS_TOOL`, `_BS_TOOL`, `_CF_TOOL` in `extractor.py` now include all `extra_*_items` fields so Claude can actually populate them
  - [x] Insights JSON parser hardened: `_parse_json_response` in `analyzer.py` uses 3-strategy extraction (bare JSON, regex fence with trailing-text support, brute-force outermost bracket); fixes silent failure where Claude appended explanation text after the ``` fence causing all 3 retry attempts to fail and no insights being written to any sheet
  - [x] Landing page auth UX: after Google OAuth sign-in, `handleAuthCallback()` returns `true` (fresh login) -> `router.replace('/analyse')` redirects immediately; revisiting landing page when already logged in hides "Get Started Free" and "View Sample Report" CTAs; footer shows "Go to App" instead; auth state lifted from Header to LandingPage
  - [x] In-browser preview: DOCX rendered as HTML via mammoth (`GET /preview/{job_id}/report`); XLSX rendered via SheetJS with sheet tabs; PreviewModal uses `createPortal` to escape stacking context; Download button in preview header
  - [x] Header auth UX: replaced email pill + sign-out button with circular Google profile avatar; click opens dropdown with New Analysis / My Reports / Sign Out; `fetchCurrentUser()` fetches name+picture from `/auth/me`
  - [x] Excel sheet insights: `generate_sheet_insights()` in `analyzer.py` makes a single Claude API call returning 2-3 analyst-grade insights per sheet; `_add_insights_to_workbook()` in `excel_builder.py` writes insights panel using openpyxl post-processing (after xlsxwriter closes file); placed 2 cols right of last data column, vertically centered; `_step_sheet_insights()` in pipeline is non-fatal
  - [x] Chat GFM tables: installed `remark-gfm`; wired into `<ReactMarkdown remarkPlugins={[remarkGfm]}>` so markdown tables render as styled HTML tables with blue header row and row striping
  - [x] Chat streaming: response streams character-by-character (5 chars per 12ms tick) with blinking cursor; no auto-scroll; user scrolls at will; typing dots still shown while API call is in flight
  - [x] Chat avatars: AI bubble shows FinAnalyse logo on black rounded-square; user bubble shows Google profile picture (or name initial fallback); `ChatWidget` fetches user via `fetchCurrentUser()` on mount
  - [x] Reports page: removed redundant download icon buttons (Word + Excel); downloads still accessible from within preview modals
  - [x] New Analysis navigation: clicking New Analysis from profile dropdown now resets analyse page state to idle (clears jobId, jobStatus, poll interval) so previous analysis doesn't persist behind the upload panel
  - [x] Removed quick metrics section (DotMatrix + QUICK METRICS label) from analyse sidebar; removed Sparkline and AnimatedCounter components entirely as they are no longer used
  - [x] Post-generation results screen: after analysis completes, sidebar is hidden (layout switches to report-view full-width); page order is: ResultsBanner → MetricsGrid → YOUR REPORTS → Recommended Next Steps
  - [x] ResultsBanner: always shown on done state (both fresh analysis and history view); shows company name, FY-tagged fiscal years, currency tag, units tag; "New Analysis" blue button only shown for fresh analyses (hidden in history/isHistoryView); onNewAnalysis prop is nullable (() => void) | null
  - [x] MetricsGrid: sparkline SVG cards (Revenue, Gross/EBITDA Margin, FCF, Debt/Equity); cards with no meaningful data (fewer than 2 non-null points, or all values effectively zero) are filtered out; grid columns auto-adjust to number of visible cards; year labels rendered as SVG text elements at exact same x-coordinate as each dot; full 4-digit years; theme-aware colors via CSS vars; monetary values formatted as raw number with Indian comma separators + short unit (Cr/Mn/Bn); no K/M abbreviation on top of named units
  - [x] YOUR REPORTS cards are fully clickable (entire card opens preview); Eye button retained with stopPropagation; Download link also stopPropagation so clicks don't double-trigger preview
  - [x] "DOWNLOADS" section renamed to "YOUR REPORTS"; "Analysis Complete" status header removed (redundant with ResultsBanner); "New Analysis" button is solid electric blue with glow shadow
  - [x] Logo filter applied via inline style on every `<Image src="/logo_cropped.png">` (page.tsx, analyse, reports, compare, chat avatars); CSS class `logo-image` filter was being silently dropped by the Next.js standalone production build; inline `style={{ filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }}` guarantees correct dark-navy rendering in all environments
  - [x] All localhost fallbacks removed from production code paths: `auth.py` defaults now point to production URLs; `app.py` CORS default is production-only; `api.ts` fallback is production backend; `deploy.yaml` CORS_ORIGINS no longer includes localhost. Local dev still works via `.env.local` / `src/.env` overrides (gitignored)
  - [x] `FRONTEND_URL` added to `service-backend/config/deploy.yaml` env block so OAuth post-login redirect goes to production frontend, not localhost:3000; also documented in `secrets.json`
  - [x] EPS unit conversion: `eps()` and `per_share()` in `formula_registry.py` accept `unit_mult: int`; `build_workbook()` computes multiplier from `financial_data.unit` (Crores=10, Billions=1000, Millions=1) and passes to IS, Ratios, DCF, and Comps sheet builders so all per-share formulas are unit-correct
  - [x] Excel preview color contrast: preview area uses white background; xlsxwriter navy headers render correctly; even-row zebra striping added; key insights extracted from table via DOMParser and rendered as a styled blue panel above the table (no more truncated monospace text)
  - [x] Charts preview: SheetJS cannot render embedded Excel charts (OLE objects); fixed by (a) backend `charts_builder.py` writing actual computed values as xlsxwriter formula cache results (`write_formula(..., cached_value)`) so SheetJS can read them; (b) frontend parses Chart Data sheet and renders 6 SVG charts (bar + line) in a 2x3 grid when Charts tab is active; Chart Data sheet hidden from tab bar
  - [x] Hero tag animation: "AI-POWERED EQUITY RESEARCH" badge converted to plain text with ping-pong glow effect using `background-clip: text` + animated `background-position`; green dot removed; text centered; `animation-direction: alternate` for left-right-left loop
  - [x] Landing page header avatar: replaced email pill + standalone buttons with circular Google profile picture avatar (same pattern as analyse/reports pages); "Go to App" button shown to left of avatar; avatar click opens dropdown with Go to App / Sign Out; `fetchCurrentUser()` called on mount to get name + picture
- [x] Phase 7 - Deploy and verify:
  - [x] Manual deploy to EKS; both services live and health checks passing
  - [x] Frontend rebuilt with `NEXT_PUBLIC_API_URL` baked in via `.env.staging` (fixes localhost:8000 fallback)
  - [x] Backend redeployed with `GOOGLE_REDIRECT_URI=https://finanalyse-backend-in.hack.nurixlabs.tech/auth/callback`
  - [x] Production redirect URI added to Google Cloud Console OAuth 2.0 Client ID
  - [x] Google login end-to-end verified on production frontend
  - [x] `FRONTEND_URL` patched on running backend pod via `kubectl set env` (was missing, causing post-OAuth redirect to localhost:3000); now also baked into `deploy.yaml` for future deploys
  - [x] All localhost references purged from production code defaults; frontend redeployed with logo filter fix and all session CSS/UI changes (revision 15)
  - [x] Frontend hostname changed from `finanalyse-frontend-in.hack.nurixlabs.tech` to `finanalyse.hack.nurixlabs.tech`; ingress hostname lowercased to satisfy Kubernetes RFC 1123 requirement
  - [x] Backend `FRONTEND_URL` and `CORS_ORIGINS` updated to `https://finanalyse.hack.nurixlabs.tech`; patched live via `kubectl set env` + baked into `deploy.yaml`
  - [x] Backend memory limit increased from 3Gi to 6Gi (request 2Gi) after OOMKill processing 3 large PDFs simultaneously; `gc.collect()` added between files
  - [x] `PRAGMA foreign_keys=ON` removed from `db.py`; pods restart with empty SQLite so FK enforcement caused 500 on every `/analyze` POST when user had a valid JWT but no DB row
  - [x] `/auth/me` falls back to JWT claims when user row absent (pod restart resilience)
  - [x] Per-statement page detection (`_find_per_statement_page_ranges`): each Claude sub-agent now sees only 3-15 pages of its own statement instead of the full 60-page financial section, eliminating schedule-notes contamination
  - [x] `_clean_income_statement_model` Step 4: EPS-based shares sanity check auto-corrects 10x unit errors (e.g. 362 Cr reported as 362 Mn auto-multiplied to 3,620 Mn); logs `[SharesFix] FY202X shares ×10`
  - [x] Thread-safe `build_workbook` via `_WB_LOCK` mutex in `excel_builder.py`; prevents IS/BS/CF global dict corruption when 3+ reports uploaded simultaneously
  - [x] DA row moved into COST STRUCTURE section (before `total_opex`) so it contributes to Total Operating Expenses SUM; gross_profit uses `Revenue-(TotalOpex-DA)` for IT companies without COGS
  - [x] Finance costs in `extra_cost_items` copied (not moved) to `interest_expense` so they contribute to both Total OpEx and EBITDA back-calculation
  - [x] `_clean_income_statement_model` Step 3 removes duplicate "Other expenses" when `other_operating_expenses` already set
  - [x] Post-extraction CF verification agent with auto-correction (see `agents/extractor.py`)
  - [x] CF section totals extraction fixed; FY2025 added to default year coverage
- [ ] Phase 8 - Tests (deferred; demo manually with TCS FY2024/2025 + Infosys)

---

## Known Bugs Fixed (do not reintroduce)

- **`_merge_stmt` must use `type(stmt).model_fields`** - these are Pydantic v2 `BaseModel` instances; `dataclasses.fields()` will throw `TypeError` on them. This was the root cause of "yielded no revenue data".
- **`_merge_extractions` must iterate over union of local+API years** - not just local years. Claude may find IS data for years pdfplumber didn't detect.
- **Gap-fill trigger**: `needs_gap_fill = conf < CONFIDENCE_API_FALLBACK or not has_revenue` - must include `not has_revenue` condition so gap-fill runs even when pdfplumber confidence is high but revenue is missing.
- **CSS spinner**: Never use `transform: translateY(-50%)` on a spinning element - `@keyframes spin` uses `transform: rotate()` and overwrites it. Use `top: calc(50% - Npx)` instead.
- **Next.js Image**: Do not set CSS `width`/`height` on `<Image>` when `width`/`height` props are already set - causes hydration mismatch. Use only `style={{ objectFit: 'contain' }}`.
- **Vision fallback pdfplumber scan**: `_call_extraction_api_images` uses `pdfplumber.open()` to find IS-keyword pages. These keywords (`revenue`, `total income`, `net profit`, etc.) are defined in `_IS_KEYWORDS` frozenset in `extractor.py`. Do not remove this set.
- **Google OAuth `redirect_uri_mismatch`**: The redirect URI in `.env` (`GOOGLE_REDIRECT_URI`) must match exactly what is registered in Google Cloud Console under the OAuth 2.0 Client ID's "Authorised redirect URIs". For local dev: `http://localhost:8000/auth/callback`. Backend must be restarted after any `.env` change (env vars are loaded at module import time).
- **PAT must NOT use "Total Comprehensive Income"**: Under Ind AS/IFRS, TCI = PAT + OCI. Using TCI as PAT overstates earnings by 6-11% (exactly the OCI amount). `pdf_parser.py` pattern list and `extraction_system.txt` now explicitly exclude TCI from PAT matching.
- **Total Income formula was `=B4+B4` (wrong)**: `total_income()` in `formula_registry.py` had signature `(rev_col, other_col, row)` but was called as `(cx, cx, IS["other_income"])` — both cols the same, row pointing to Other Income row. Generated `=OtherIncome+OtherIncome`. Fixed to `total_income(col, rev_row, other_row)` returning `={col}{rev_row}+{col}{other_row}`. Call updated to `total_income(cx, IS["revenue"], IS["other_income"])`.
- **EBITDA fallback wrote None**: The `elif` branch in `excel_builder.py` called `val(IS["ebitda"], c, stmt.ebitda)` where `stmt.ebitda` is already `None`. Now writes live formula `=IFERROR(PBT+Interest+DA,"")` as fallback.
- **Lease liabilities excluded from debt**: Companies with no traditional borrowings (TCS, Infosys) show zero debt because Ind AS 116 lease liabilities were extracted but ignored. `pdf_parser.py` now merges `lease_nc` into `long_term_debt` and `lease_curr` into `short_term_borrowings` before returning.
- **COGS patterns missed IT company cost structure**: Pattern `r"cost of materials consumed"` matched tiny software licence costs (~₹1,462 Cr) instead of actual cost of revenue (~₹93,276 Cr). Added `r"cost of revenue"`, `r"cost of services"`, `r"subcontracting"` at the top of the COGS pattern list.
- **Shares outstanding unit ambiguity**: Reports express shares in lakhs (e.g., 37,401 lakh = 3,740 Mn). Extraction system prompt now requires normalization to millions with explicit division rule.
- **Reports list only shows user-linked jobs**: `list_jobs` filtered strictly by `user_id = ?`, hiding analyses run before login (user_id IS NULL). Fixed to `(user_id = ? OR user_id IS NULL)` so unclaimed jobs are always visible.
- **Unknown Company in reports**: `upsert_job` SQL overwrote `company_name` with `""` on every update. Fixed with `CASE WHEN excluded.company_name != '' THEN ... ELSE jobs.company_name END` for company_name/currency/unit/fiscal_years. `_fail_job` now passes `company_name=job.company_name` to preserve the name on failure.
- **Eye button shows blank page**: Used `pollStatus` which could fail silently (`.catch(() => setPageState('idle'))`). Now uses `getJobDetail` (calls `/history/{job_id}`) which always reads from SQLite and returns complete data. On error shows an explicit message instead of blank. Also: `deleteJob` was calling wrong URL `/jobs/` instead of `/history/` - fixed. Status SQLite fallback now includes `currency`, `unit`, `fiscal_years`.
- **`/history` returns `id` not `job_id`**: The `list_jobs` SQL returned `j.id` but the frontend `HistoryEntry` interface expected `job_id`. Every `report.job_id` was `undefined` at runtime, making the eye link go to `/analyse?job_id=undefined` (404), download links broken, and deletes broken. Fixed by adding `j.id AS job_id` to the SQL in both `list_jobs` and `get_job_detail`.
- **Stat cards blank when loaded from history**: Metrics (revenue, gross margin, FCF, D/E) were computed in memory only and returned as `null` from `/history/{job_id}`. Fixed by adding a `metrics TEXT` column to the `reports` table, persisting `job.metrics` via `upsert_report(metrics=job.metrics)`, parsing it in `get_job_detail`, and mapping it through `getJobDetail` in api.ts.
- **Form field names mismatched**: Frontend sent `company_name`, `fiscal_years`, `units` in FormData but backend reads `company`, `years`, `unit`. The company name hint was silently discarded — the extractor never received it, and if it couldn't auto-detect from the PDF the name stayed empty forever. Fixed: `fd.append('company', ...)`, `fd.append('years', ...)`, `fd.append('unit', ...)`.
- **Helm `namespace` key conflict**: `config/deploy.yaml` sets `namespace: team-ppo-nahi-milega` (flat string). The chart expects `namespace` to be a map (`namespace.name`). Merging overwrites the default map with a string, causing `can't evaluate field name in type interface {}`. Fix: strip `namespace` (and other pipeline-only keys: `helmReleaseName`, `helmChart`, `dockerfilePath`, `image`, `docker`) from the values file before passing to Helm; inject via `--set namespace.name=...`.
- **ARM64 image on AMD64 EKS nodes**: Building on Apple Silicon without `--platform linux/amd64` produces an ARM64 manifest. EKS nodes are x86_64. Pod stays in `ImagePullBackOff` with `no match for platform in manifest`. Always build with `--platform linux/amd64`.
- **Service name collision between releases**: The chart sets Service name to `namespace.name` when `service.name` is empty. Both `finanalyse-backend` and `finanalyse-frontend` releases created a Service named `team-ppo-nahi-milega`, conflicting. Fix: always pass `--set service.name=<release-name>`.
- **Wrong ALB group name**: `global.environment=stage` renders group name `in-stage-eks-alb-ext`, which is used by another team with `scheme: internal`. Mixing internet-facing and internal in the same group causes `conflicting scheme` error on the ALB controller. The correct group for this cluster is `in-hack-eks-alb-ext` (environment=`hack`, regionCode=`in`). Always use `global.environment=hack global.regionCode=in` in manual deploys.
- **Missing `global.regionCode`**: Without `--set global.regionCode=in`, the ALB group name renders as `-hack-eks-alb-ext` (starts with hyphen), which the ALB controller rejects as an invalid DNS label.
- **`NEXT_PUBLIC_API_URL` not baked into frontend build**: Next.js bakes `NEXT_PUBLIC_*` vars at `yarn build` time, not runtime. If no `.env.staging` file exists during Docker build, the var is undefined and `lib/api.ts` falls back to `http://localhost:8000` — hardcoded into the production bundle. Fix: create `service-frontend/.env.staging` with `NEXT_PUBLIC_API_URL=https://finanalyse-backend-in.hack.nurixlabs.tech` and build with `--build-arg BUILD_ENV=staging`. Runtime pod env vars do NOT fix this.
- **Production `GOOGLE_REDIRECT_URI` pointed to localhost**: Backend was deployed with `GOOGLE_REDIRECT_URI=http://localhost:8000/auth/callback` (from `.env`), causing Google to reject OAuth with `redirect_uri_mismatch`. Fix: redeploy backend with `--set-string "application.env.GOOGLE_REDIRECT_URI=https://finanalyse-backend-in.hack.nurixlabs.tech/auth/callback"` and add the production URI to Google Cloud Console Authorized redirect URIs.
- **Backend ingress scheme was `internal`**: `service-backend/config/deploy.yaml` had `ingress.scheme: internal`, making the backend unreachable from the public internet (and from Google's OAuth redirect). Fixed to `internet-facing` with `listenPorts` for HTTP+HTTPS.
- **OAuth redirects to localhost:3000 in production**: `FRONTEND_URL` env var was never set in `deploy.yaml` or `secrets.json`, so `auth.py` always fell back to `http://localhost:3000` when issuing the post-login redirect. Fixed by adding `FRONTEND_URL: "https://finanalyse.hack.nurixlabs.tech"` to `service-backend/config/deploy.yaml` under `application.env`. Also added `"FRONTEND_URL": "next_public_frontend_url"` to `secrets.json` so manual deploys know to pass `--set-string "application.env.FRONTEND_URL=<production-url>"` if overriding.
- **Currency selector was label-only (no FX conversion)**: Selecting USD/EUR in the UI changed the currency label in the output but all monetary values stayed in the extracted currency (INR). Root cause: pipeline passed `currency` string to extractor but never converted values. Fix: `_step_convert_currency` in `app.py` calls `utils/currency_converter.py` after extraction. `convert_financial_data()` fetches live FX rate via yfinance `{FROM}{TO}=X` ticker and multiplies all monetary float fields in IS/BS/CF. Non-monetary fields (effective_tax_rate, extraction_confidence, shares_outstanding) are intentionally skipped. If FX fetch fails, pipeline logs a warning and continues with original currency values.
- **Gross margin showed "--" for IT companies**: IT companies (TCS, Infosys) don't report COGS or gross profit under Ind AS. `_compute_metrics` in `app.py` now falls back to EBITDA margin when `gross_profit` is None, and sends `margin_label: "EBITDA Margin"` in the metrics dict. Frontend `AnalysisHeader` reads `margin_label` and uses it as the stat card title.
- **Sparkline year labels showed "FY2022" instead of "2022"**: Frontend `metricYears` was applying `FY` prefix. Fixed by removing the prefix in the `yearNums.map()` call. Dots added to sparkline SVG via `<circle>` elements at each data point.
- **Extra NCA/CA/CL/NCL items dropped silently**: Ind AS balance sheets contain many non-standard line items (ROU assets, income tax assets, contract assets, lease liabilities, etc.) that weren't captured, causing total NCA/CA/CL/NCL to be understated. Fixed by: (a) adding `extra_*_items: Optional[Dict[str, float]]` fields to all three Pydantic models; (b) adding matching schema fields to `extraction_tool_schema.py` so Claude populates them; (c) adding spare rows in IS/BS/CF dict layouts with sum formulas that cover the spare range; (d) writing extra items into those spare rows in `excel_builder.py`.
- **Large PDF performance (13+ min for 9-file batch)**: Root cause was sending the entire PDF (or a huge page range) to the Claude API for each file. Fixed by: (a) `_navigate_toc_pymupdf()` reads the embedded PDF TOC using PyMuPDF (`fitz`) — zero API calls, finds financial section start/end in milliseconds; (b) falls back to `_detect_financial_pages()` only when no TOC is embedded; (c) page range capped at `PDF_MAX_SECTION_PAGES=60` in `settings.py` regardless of source. Result: typical 300-page annual report now sends ~60 pages to Claude instead of 300.
- **Landing page CTAs visible when logged in**: "Get Started Free" and "View Sample Report" were shown to already-authenticated users. Fixed by lifting auth state to `LandingPage` component; `handleAuthCallback()` returns `True` on fresh sign-in (triggers `router.replace('/analyse')`), `False` on page revisit (updates UI only); CTAs wrapped in `{!loggedIn && (...)}`.
- **`handleAuthCallback()` return value semantics**: Returns `True` only when a `?token=` param was present in the URL (fresh OAuth redirect), `False` otherwise. Use this to distinguish "just signed in — redirect now" from "already logged in — just update UI". Do not call `router.replace` on `False` or the user can never navigate back to the landing page.
- **Old PDFs fail with "Cannot find Root object"**: `PdfReader` strict mode rejects non-standard cross-reference tables in older PDFs (e.g. Tata Power pre-2020). Fixed: `_open_reader()` in `pdf_handler.py` uses `PdfReader(path, strict=False)`; PyMuPDF (`fitz`) is a secondary fallback when pypdf returns 0 pages or raises.
- **Preview modal clipped on analyse page**: `.analyse-page` creates a stacking context (`overflow: hidden` + `position: relative` + `z-index`). Fixed by rendering `PreviewModal` via `createPortal(modal, document.body)` to escape the stacking context entirely.
- **Chat avatar `.chat-message.assistant .chat-avatar` overrides custom style**: The assistant avatar rule has higher CSS specificity than `.chat-avatar-ai`. Fixed by not applying the `chat-avatar` base class to AI avatar divs at all — the `chat-avatar-ai` class is fully self-contained with its own width/height/border-radius/background.
- **`remark-gfm` required for markdown table rendering**: `react-markdown` v10 does not render GFM tables by default. Must pass `remarkPlugins={[remarkGfm]}` to `<ReactMarkdown>` or table syntax is rendered as raw pipe-separated text.
- **New Analysis navigation leaves stale analysis visible**: Navigating from `/analyse?job_id=xxx` to `/analyse` sets `requestedJobId` to null, triggering the `useEffect` but the early-return guard (`if (!fromJobId) return`) prevented state reset. Fixed: when `requestedJobId` is null, explicitly reset `pageState` to `'idle'`, clear `jobId`, `jobStatus`, and cancel any active poll interval.
- **openpyxl insights panel must run after `wb.close()`**: xlsxwriter holds an exclusive write lock on the file while the workbook is open. Calling `openpyxl.load_workbook()` before `wb.close()` raises a file-lock or corruption error. `_add_insights_to_workbook()` is always called after `wb.close()` in `build_workbook()`.
- **Excel preview black-on-black**: SheetJS emits cells with inline `color:#000000` from xlsxwriter. On the dark modal background these cells were invisible. Fixed by setting the excel sheet content area to `background: #ffffff` (white); xlsxwriter's navy headers with white/gold text still render correctly against white.
- **Insights panel text broken mid-word in preview**: Key insight text was rendered inside a narrow monospace (`JetBrains Mono`) table cell with `max-width: 220px`, causing mid-word character breaks. Fixed by extracting insight cells from the SheetJS HTML using `DOMParser` (finds the "KEY INSIGHTS" column, collects text, removes those columns from the table DOM) and rendering them as a separate styled panel above the table using `DM Sans` font with proper line-height.
- **Excel charts blank in preview**: SheetJS `sheet_to_html()` silently drops embedded chart objects (stored as OLE XML drawings). The Chart Data helper sheet used cross-sheet formula references (`='Income Statement'!B3`) which SheetJS cannot evaluate, so `cell.v` was 0 for all chart series. Fixed: `charts_builder.py` now calls `_extract_chart_values()` to compute actual values from FinancialData, then passes them as the 5th argument to `write_formula()` (xlsxwriter formula cache). SheetJS reads the cached `cell.v` and the frontend renders 6 SVG charts.
- **DCF/Comps per-share hardcoded `*10` multiplier**: `valuation_builder.py` had `=IFERROR(B31/B32*10,0)` hardcoded for Crores. Wrong for Millions (should be *1) or Billions (should be *1000). Fixed: `build_dcf_sheet` and `build_comps_sheet` accept `eps_mult: int` parameter; `build_workbook()` passes `_eps_mult` (computed from `financial_data.unit`) to both.
- **Insights never written to Excel (silent triple-retry failure)**: `_parse_json_response` in `analyzer.py` failed when Claude appended explanation text after the closing ` ``` ` fence (e.g. `...}\n```\n\nHere's the breakdown...`). The old parser checked `s.endswith("```")` which was False; `json.loads` then failed on the extra text; `@retry(reraise=True)` retried 3 times (each ~50 seconds); `_step_sheet_insights` caught the exception and returned None; `build_workbook` skipped `_add_insights_to_workbook` entirely. Fixed: `_parse_json_response` now uses 3 strategies: (1) bare JSON parse, (2) regex `re.search(r"```(?:json)?\s*\n([\s\S]*?)```")` to extract just the JSON block ignoring trailing text, (3) brute-force find outermost `{...}` or `[...]` in the string.
- **Dynamic IS/BS/CF builders broke downstream `IS["cogs"]`-style accesses**: After `_build_is/_build_bs/_build_cf` became fully dynamic (only allocating rows for present fields), optional keys like `cogs`, `inventory`, `interest`, `da`, `cash`, `sti`, etc. were no longer guaranteed to be in IS/BS/CF dicts. Direct `IS["cogs"]` access in `_build_ratios`, `_build_verification`, and `new_sheets_builder.py` would raise `KeyError`. Fixed: all optional key accesses changed to `.get(key, 0)` in ratios/verification; `is_items` and `bs_items` in Common Size builder now filter to only keys present in IS/BS so the sheet adapts to each company's actual data.
- **Logo renders greyscale in production (CSS class filter dropped)**: `className="logo-image"` CSS filter (`invert sepia saturate hue-rotate brightness`) was not reaching the `<img>` element in the Next.js standalone production build. Result: raw `logo_cropped.png` (white background, dark navy FA) shown without inversion, appearing grey. Fix: add `filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)'` as an inline `style` prop on every `<Image src="/logo_cropped.png">` usage. Inline styles cannot be dropped by the build pipeline.
- **MetricsGrid shows flat/empty cards for debt-free companies**: Debt/Equity card showed `0.00x` flat line with no information when a company has no debt. Fixed by `hasData()` guard: cards are filtered out when fewer than 2 non-null data points exist or all values are effectively zero (`maxAbs < 0.001`). Grid `gridTemplateColumns` auto-adjusts to the number of remaining visible cards.
- **OAuth post-login redirect goes to localhost:3000 in production**: `FRONTEND_URL` was never set as a pod env var; `auth.py` always fell back to `http://localhost:3000`. Immediate fix: `kubectl set env deployment/finanalyse-backend FRONTEND_URL=https://finanalyse.hack.nurixlabs.tech -n team-ppo-nahi-milega`. Permanent fix: `FRONTEND_URL` added to `service-backend/config/deploy.yaml` env block so future deploys include it automatically.
- **All localhost fallbacks in production code**: `auth.py`, `app.py`, and `api.ts` all had localhost URLs as default fallbacks. These caused silent failures when env vars were not injected. Fixed: all three now default to production URLs. Local dev overrides via `.env.local` / `src/.env` (gitignored).
- **Frontend CSS updates not visible after code changes**: Next.js bakes all CSS/JS at Docker build time. Committing code changes has no effect on the running pod — a full image rebuild and redeploy is required. Steps: ECR login → `docker build --platform linux/amd64` → `docker push` → `helm upgrade --install` (see Manual Deploy section). The `kubectl rollout restart` command alone does NOT pick up new code.
- **Ingress hostname must be fully lowercase**: Kubernetes Ingress `spec.rules[0].host` requires RFC 1123 compliance (lowercase alphanumeric + hyphens only). `FinAnalyse.hack.nurixlabs.tech` fails with `Invalid value`; must be `finanalyse.hack.nurixlabs.tech`. Always use lowercase in `config/deploy.yaml` ingress hosts.
- **`PRAGMA foreign_keys=ON` breaks `/analyze` after pod restart**: SQLite FK enforcement is OFF by default. Enabling it with `PRAGMA foreign_keys=ON` causes `sqlite3.IntegrityError: FOREIGN KEY constraint failed` on every `POST /analyze` when the pod restarts with an empty `users` table but clients still hold valid JWTs. Fix: remove the pragma entirely. Do not re-add it.
- **OOMKill on 3+ large PDFs**: Processing three 300-page PDFs simultaneously (base64 encoding + image rendering + parallel Claude sub-agents) exceeds 3Gi RAM. Memory limit raised to 6Gi in `service-backend/config/deploy.yaml`. Do not lower it below 4Gi.
- **Shares outstanding 10x unit error**: Claude extracts "362 crore shares" and returns 362 without applying ×10 conversion to millions. Fixed by `_clean_income_statement_model` Step 4: computes `implied_EPS = PAT × unit_mult / shares_mn`, compares to `eps_basic`/`eps_diluted`; if ratio is 7-14, multiplies shares by 10; if 0.07-0.14, divides by 10. Do not remove this sanity check.
- **DA in PROFITABILITY section excluded from Total OpEx**: Moving DA row after `total_opex` meant Excel `SUM(cost_hdr+1:total_opex-1)` did not include DA, understating Total Expenses. DA must be placed BEFORE `_next("total_opex")` in `_build_is` layout and included in `_opex_t`. Do not move DA out of the Cost Structure section.
- **Finance costs removed from Total Expenses**: Step 2 of `_clean_income_statement_model` originally deleted Finance costs from `extra_cost_items` after copying to `interest_expense`. This caused Total OpEx to exclude Finance costs (796 Cr for TCS). Fix: copy only, never delete from `extra_cost_items`. Finance costs must appear in both `interest_expense` (for EBITDA formula) AND `extra_cost_items` (for Total OpEx SUM).
- **Duplicate "Other expenses" in Cost Structure**: Claude sometimes populates both `other_operating_expenses` and `extra_cost_items["Other expenses"]` with the same value. Fixed by `_clean_income_statement_model` Step 3: removes any `extra_cost_items` entry whose key contains "other" + "expense" OR whose value is within 1% of `other_operating_expenses`.
- **Thread-unsafe IS/BS/CF globals with concurrent uploads**: Module-level `IS: dict`, `BS: dict`, `CF: dict` in `excel_builder.py` are written by `_build_is/_build_bs/_build_cf` and read by all downstream builders. `run_in_executor` runs jobs in a thread pool, causing dict corruption when 3+ jobs run simultaneously. Fixed by `_WB_LOCK = threading.Lock()` serialising all `build_workbook` calls. Do not remove this lock.

---

## Google OAuth Setup

**Authorized redirect URIs registered on OAuth 2.0 Client ID `503986173072-...`:**
- `http://localhost:8000/auth/callback` (local dev)
- `https://finanalyse-backend-in.hack.nurixlabs.tech/auth/callback` (production)

**Local dev setup:**
1. Credentials already in `service-backend/src/.env` (gitignored)
2. Backend must run from `service-backend/src/` with conda env `venv`
3. `GOOGLE_REDIRECT_URI` in `.env` must be `http://localhost:8000/auth/callback`

**Production:**
- `GOOGLE_REDIRECT_URI` injected at Helm deploy time via `--set-string "application.env.GOOGLE_REDIRECT_URI=https://finanalyse-backend-in.hack.nurixlabs.tech/auth/callback"`

---

## Local Development

```bash
# Backend
cd service-backend/src
uvicorn web.app:app --reload --port 8000

# Frontend
cd service-frontend
yarn dev   # or npm run dev
```

- Backend must be run from `service-backend/src/` (not `service-backend/`) - module imports are relative to `src/`
- Frontend `.env.local` must be at `service-frontend/.env.local` with `NEXT_PUBLIC_API_URL=http://localhost:8000`
- If port 8000 is in use: `lsof -ti:8000 | xargs kill -9`

---

## What Claude Should NOT Do

- Do not rename or move `docs/`, `docs/PRD.md`, or `docs/LLD.md`
- Do not create a top-level `backend/` or `frontend/` folder
- Do not push to any branch other than `stage`
- Do not edit `.github/workflows/deploy.yml`
- Do not put secrets in source code
- Do not use the n-dash character (--) anywhere in frontend files - use hyphen (-) instead
- Do not hardcode Excel cell references or formula strings - use `formula_registry.py`
- Do not hardcode Excel formatting - use `excel_styles.py` StyleBook
- Do not add features beyond what is needed for a convincing demo
- Do not use `dataclasses.fields()` on Pydantic models - use `model_fields` instead
- Do not reintroduce hardcoded spare-row counts or static IS/BS/CF dicts in `excel_builder.py` - the builders are fully dynamic; all extra_* items get their own rows with no limit
- Do not access IS/BS/CF keys directly (e.g. `IS["cogs"]`) in downstream builders - use `.get(key, 0)` for any key that is conditionally present (everything except the always-present subtotals like revenue, total_ca, total_assets, pat, etc.)
- Do not reduce `PDF_MAX_SECTION_PAGES` below 60 - lower values risk missing financial sections in large reports
- Do not call `router.replace('/analyse')` when `handleAuthCallback()` returns `False` - that means already logged in, not a fresh sign-in
- Do not apply the logo filter via CSS class only - always set it as an inline `style` prop on `<Image src="/logo_cropped.png">` so it survives the Next.js standalone production build
- Do not hardcode localhost URLs in any source file - all defaults must point to production; local dev uses gitignored `.env.local` / `src/.env` overrides
- After any frontend code change, a full Docker rebuild and redeploy is required - `kubectl rollout restart` alone does NOT pick up new code

---

## Version History

### v1.0 — Initial hackathon build (13 Apr 2026, pre-review)
All 6 pipeline steps complete, all 19 Excel sheets, Google OAuth, chatbot, comparison chat, frontend fully deployed to `finanalyse.hack.nurixlabs.tech`.

### v1.1 — Post-review fixes (13 Apr 2026, Tier 1)
Fixes applied based on 5-persona review:
- **"View Sample Report" CTA** now dynamically fetches latest `done` job from `/history` and navigates to it (was a dead-end to empty upload page)
- **Upload hint** changed from "50 MB" to "1 GB (chunked upload)"
- **AnimatedCounter zeros bug** fixed: `threshold` lowered from 0.5 to 0.1, `started` ref reset on each effect to prevent StrictMode double-fire
- **Dark mode is now the default** theme; inline script in `layout.tsx` defaults to dark unless `fa_theme === 'light'` is stored in localStorage

### v1.2 — Post-review improvements (13 Apr 2026, Tier 2)
Trust and credibility features:
- **Extraction confidence badge** shown in ResultsBanner: green ≥80%, amber 60-79%, red <60%; hover tooltip explains the score; sourced from average IS `extraction_confidence` across fiscal years, added to `_compute_metrics` → persists via existing metrics JSON column
- **Source citation column** added to IS, BS, CF Excel sheets: narrow "Src" column after CAGR/data columns showing page references (e.g. `p.23`) per row, populated from the `citations` dict already extracted by Claude sub-agents
- **Exceptional item highlighting** in IS sheet: rows in `extra_cost_items` / `extra_below_ebit_items` matching keywords (exceptional, extraordinary, one-off, one-time, write-off, impairment, non-recurring, restructuring) rendered with amber label + `#FFF3CD` background
- **Sparkline dot tooltips**: hover on any dot in MetricsGrid sparklines shows `YEAR: value` in a dynamically-sized SVG tooltip; tooltip width computed from label length (5.1 SVG units/char)
- `cite`, `cite_header`, `exceptional_label`, `exceptional_num` styles added to `StyleBook` in `excel_styles.py`

### v1.3 — Chat PDF upload / compare feature (13 Apr 2026)
New feature: upload a second annual report PDF directly in the chat widget to get instant comparison against the already-analysed company.
- **Backend** (`web/app.py`): new `POST /chat/{job_id}/compare-with-file` endpoint (multipart); accepts optional PDF `file` + `message` + `history` + `compare_context` (cached context for follow-up turns); runs full extraction pipeline on uploaded PDF via executor; builds side-by-side comparison system prompt; returns `{reply, compare_context, upload_company_name}`
- **Frontend** (`lib/api.ts`): new `compareWithFile()` helper using FormData
- **Frontend** (`analyse/page.tsx` ChatWidget): paperclip upload button; file badge with dismiss; "Comparing with X" mode indicator; first message with file → extracts + compares; subsequent messages reuse cached `compare_context` without re-uploading; clear button exits comparison mode

**New API route:**
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/chat/{job_id}/compare-with-file` | - | Upload second PDF, extract on-the-fly, compare with existing analysis |

**Bug fix:** Chat history is now reset whenever a new file is staged in the widget. Previously, stale history from a prior upload (e.g. a random/non-financial doc) was sent alongside the new file's system prompt, causing Claude to give confused "no file visible" responses. Fix: `onChange` now calls `setMessages([...])` to start a clean conversation for each new file.

### v1.4 — Red flags, sharing, error retry, WCAG motion, confidence on cover (13 Apr 2026)
Five improvements across backend, Excel, and frontend:

- **Red flag detection** (`web/app.py`): `_detect_red_flags(fd)` scans YoY data for revenue decline >15%, margin swing >5pp, PAT decline >20%, D/E jump >50%, FCF turning negative; returns list of `{year, metric, change_pct, description, severity}` dicts; computed before Excel generation and also stored in the `metrics` JSON column; `severity` is `"high"` or `"medium"` based on thresholds
- **Red flags in Excel** (`excel_builder.py`): new section G "RED FLAGS & ALERTS" at bottom of Ratio sheet; high flags rendered with red `#FFCCCC` background, medium with amber `#FFF3CD`; green "No anomalies" row shown when list is empty; `_build_ratios` now accepts `red_flags` parameter; `build_workbook` computes flags from FinancialData before calling builders
- **Extraction confidence on Excel cover** (`excel_builder.py`): `_build_cover` now accepts `confidence: Optional[float]` parameter; adds color-coded row 6 on Cover sheet (green >=80%, amber 60-79%, red <60%) with confidence % and explanation text; confidence computed from `income_stmts` average in `_build_workbook_locked`
- **Red flags in frontend** (`analyse/page.tsx`): new `RedFlagsSection` component shown between MetricsGrid and YOUR REPORTS on the done state; each flag shows severity badge (HIGH/MED), FY year tag, and description text; only rendered when `red_flags.length > 0`
- **Red flags in compare page** (`compare/page.tsx`): new `CompanyRedFlags` component; side-by-side red flags section between key metrics and AI summary; green "No anomalies" state when flags list is empty; `RedFlag` type imported from `lib/api.ts`
- **Shareable link** (`analyse/page.tsx`): Share button added to ResultsBanner; copies `window.location.href` to clipboard (already includes `?job_id=xxx`); button transitions to green "Copied!" state for 2 seconds using `Check` icon
- **Error retry button** (`analyse/page.tsx`): `ErrorCard` now accepts `onRetry?: () => void` prop; retry button shown on fresh analysis failures (not on history view); calls `handleNewAnalysis` to reset state to idle upload screen
- **`prefers-reduced-motion`** (`globals.css`): `@media (prefers-reduced-motion: reduce)` block at end of file disables all decorative animations (orbs, particles, shimmer, pulse rings, shine effects, glow); interactive transitions set to `none`; `.spin` intentionally preserved for functional loading feedback; WCAG 2.1 AA compliant
- **RedFlag type** (`lib/api.ts`): new `RedFlag` interface `{year, metric, change_pct, description, severity}`; added `red_flags?: RedFlag[]` to `JobMetrics` interface
