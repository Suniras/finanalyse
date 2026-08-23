# Product Requirements Document
## FinAnalyse AI — Financial Analysis Automation Platform

**Version:** 1.0 (Hackathon)  
**Owner:** Shikhar Kansal  
**Status:** Live · Phase 5  
**Last Updated:** April 2026

---

## 1. Product Overview

**What it does:** FinAnalyse AI transforms any company's annual report (PDF or JSON) into a complete, investment-grade financial analysis package — a professional 11-sheet Excel model plus an AI-written Word report — in under 5 minutes.

**Core promise:** What an analyst does in 4–8 hours, FinAnalyse does in 3–8 minutes. At zero marginal cost per analysis.

**Built with:** Claude Sonnet 4.6 (Anthropic), FastAPI, Python, xlsxwriter, python-docx.

---

## 2. Problem Statement

### The Manual Process (Before FinAnalyse)
Every financial analysis starts with the same brutal workflow:

1. Download annual report PDF (200–400 pages)
2. Navigate to financial statements section
3. Manually transcribe IS + BS + CF into Excel — line by line, year by year
4. Build 20+ ratio formulas from scratch
5. Build DCF model (WACC, terminal value, sensitivity table)
6. Create charts — revenue trends, margin trends, cash flows
7. Write analysis report with commentary
8. Cross-check numbers for errors

**Time cost:** 4–8 hours per company for an experienced analyst. 8–16 hours for a student.

**Error rate:** High. Manual transcription introduces rounding errors, copy-paste mistakes, wrong row references.

### The Gap in the Market

| Tool | Problem |
|------|---------|
| Bloomberg / FactSet | $25,000+/year. Data only — no model builder |
| Generic AI (ChatGPT) | No PDF extraction, no Excel output, hallucination risk |
| Daloopa / Pascal AI | Enterprise-only, $10k+/year. Built for hedge funds |
| Free screeners | Aggregated data only. No model, no valuation, no download |

**FinAnalyse fills:** End-to-end PDF → model automation, accessible to students, independent analysts, boutique firms — at zero cost per run.

---

## 3. Target Users & Personas

### Persona 1 — Finance Student (Primary) 🎓
**Name:** Aditya, MBA Finance, IIM Ahmedabad  
**Pain:** "I know how to do a DCF. But setting up the model takes me 2 days and I still make errors."  
**Goal:** Submit a professional equity research report for an internship application  
**Success:** Upload Reliance's annual report → get a clean 11-sheet model + Word report in 5 minutes

### Persona 2 — Boutique Fund Analyst (Core Target) 📊
**Name:** Priya, equity research analyst at ₹500Cr long/short fund  
**Coverage:** 20 companies across FMCG and pharma  
**Pain:** "Earnings season is a nightmare. 8 companies report the same week. Models go stale before I can update them."  
**Goal:** Spend time on investment judgment, not data entry  
**Success:** Upload a 10-Q → model populated in 5 minutes → focus on qualitative thesis

### Persona 3 — Independent Researcher / Retail Investor 💼
**Name:** Karan, software engineer, manages ₹50L personal portfolio  
**Pain:** "I want real fundamental analysis, not just P/E ratios. But I can't justify ₹1.5L/year for Bloomberg."  
**Goal:** DCF model and ratio analysis on any company, self-service  
**Success:** Drop a PDF → get a model that rivals what institutional analysts produce

### Persona 4 — Finance Educator 🏫
**Name:** Dr. Ananya, finance professor teaching equity valuation  
**Pain:** "Students spend 80% of assignment time on data entry and 20% on actual analysis."  
**Goal:** Teach interpretation of models, not construction from scratch  
**Success:** Use FinAnalyse in class as a teaching tool — feed it a report, show students the output, teach them to interpret

---

## 4. User Journey Map

*(See Excalidraw diagrams — User Journey Map + Technical Pipeline)*

### Stage 1: DISCOVER
- **User action:** Finds FinAnalyse via LinkedIn / college / referral
- **System:** Landing page shows 4-step explainer + sample outputs
- **Emotion:** Curious / Skeptical

### Stage 2: UPLOAD
- **User action:** Drags PDF annual report or JSON file into drop zone
- **System:** File validation, type detection, form inputs enable
- **Emotion:** Hopeful

### Stage 3: CONFIGURE
- **User action:** Enters company name, fiscal years, currency, units
- **System:** Form validates, Run button activates
- **Emotion:** Engaged

### Stage 4: AI PROCESS
- **User action:** Watches live progress: Extract → Excel → Verify → Report
- **System:** pdfplumber parses PDF → Claude API fills gaps → xlsxwriter builds 11-sheet model → verifier checks equations → Claude writes commentary
- **Emotion:** Impressed, trust building

### Stage 5: DOWNLOAD
- **User action:** Downloads Excel + Word report
- **System:** Serves `.xlsx` + `.docx` via FastAPI download routes
- **Emotion:** Delighted

### Stage 6: RETURN
- **User action:** Reviews model, shares with team, comes back next quarter
- **System:** Retention and referral loop
- **Emotion:** Loyal / Advocate

---

## 5. Product Goals & OKRs

### Objective 1: Accuracy — Output analysts can trust
| Key Result | Target |
|------------|--------|
| Revenue extraction accuracy | > 97% vs. source document |
| Balance sheet equation pass rate | 100% (verified by verifier.py) |
| Confidence score calibration | High conf (> 90%) → > 99% accuracy |

### Objective 2: Speed — Faster than any alternative
| Key Result | Target |
|------------|--------|
| Clean PDF (3 years) → download | < 3 minutes |
| Complex PDF (5 years + API pass) → download | < 8 minutes |
| JSON input → download | < 60 seconds |

### Objective 3: Adoption — People actually use it
| Key Result | Target |
|------------|--------|
| Task completion rate (upload → download) | > 85% |
| First-time user success (no docs needed) | > 70% |
| NPS after first analysis | > 60 |
| Return for second analysis within 7 days | > 50% |

### Objective 4: Hackathon Demo — Judges impressed
| Key Result | Target |
|------------|--------|
| Live demos during presentation | 3 companies (Infosys, Sun Pharma, one US company) |
| Output quality vs. manual | Indistinguishable from analyst-built model |
| Use cases demonstrated | 3 (student, earnings update, due diligence) |

---

## 6. AARRR Metrics Framework

*(MoodBudget-style funnel analysis)*

### Acquisition
- **Channel:** LinkedIn posts, finance Twitter/X, college finance clubs, word-of-mouth
- **Metric:** Website visitors, demo requests
- **Target:** 100+ users in hackathon demo period

### Activation
- **Event:** User successfully completes first full analysis (upload → download)
- **Metric:** Completion rate of first analysis
- **Target:** > 70% of users who upload a file download the output

### Retention
- **Event:** User returns for a second analysis within 30 days
- **Metric:** 30-day retention rate
- **Target:** > 40%
- **Driver:** Coverage universe — analysts cover 15–25 companies, so they come back every quarter

### Revenue *(future)*
- **Model:** Freemium — unlimited runs free, premium features paid
- **Premium features:** Analysis history, batch processing, PDF export, comparison view
- **Metric:** Conversion rate free → paid
- **Target:** 5% of regular users (> 3 runs/month)

### Referral
- **Mechanism:** Share output with a colleague → they see the quality → they try it
- **Metric:** Referral rate (new users from existing user sharing)
- **Driver:** The Excel + Word output IS the marketing material — every file shared is an ad

---

## 7. Feature Requirements

### Currently Built ✅

**Data Ingestion**
- PDF annual reports (drag-drop upload)
- Structured JSON manual input
- TOC-based page detection for large PDFs (finds financial statements section)
- INR, USD, EUR, GBP currencies; Crores, Millions, Billions, Thousands units

**Extraction**
- 3 financial statements: Income Statement, Balance Sheet, Cash Flow
- Two-pass extraction: local pdfplumber → Claude API fallback if confidence < 75%
- Confidence scoring per statement (0–1 float)
- Self-verification pass (Claude verifies its own extraction)

**Excel Workbook (11 sheets)**
- Cover, Income Statement, Balance Sheet, Cash Flow
- Ratios (20+ live formula ratios: liquidity, profitability, leverage, efficiency, returns)
- Verification sheet (balance check, cash reconciliation, pass/fail)
- Settings (all WACC assumptions in one place)
- WACC, DCF Valuation (5-yr FCF + terminal value + sensitivity table), DDM, Comps
- Charts: Revenue & EBITDA, margin trends, cash flow breakdown, return metrics
- All cells use live Excel formulas — no hardcoded values
- Professional navy/gold investment bank style formatting

**AI Commentary & Report**
- Word `.docx` report with 7 sections: Executive Summary, Revenue, Profitability, Balance Sheet, Cash Flow, Key Risks, Key Strengths
- Claude Sonnet 4.6 — senior equity analyst tone, data-driven, specific numbers
- Fallback to template commentary when no API key

**Web App**
- FastAPI backend with background job processing
- Drag-drop upload UI (PDF + JSON)
- Step-by-step real-time progress tracking (Extract → Excel → Verify → Report)
- Download cards for Excel + Word
- Error handling with clear messages

---

### Missing — Priority Build List

#### P0: Critical (fix before demo)

| Feature | Why It Matters | Effort |
|---------|---------------|--------|
| **PDF column detection fix** | pdfplumber loses row labels and prior-year columns on multi-column layouts (common in Indian annual reports). Wrong year-column mapping corrupts the model. | 1–2 days |
| **Charts in Word report** | Word report has no visuals — can't stand alone. Fix: save chart sheets as PNG, embed with `python-docx add_picture()`. | 4–6 hrs |
| **Valuation section in Word report** | DCF implied price, DDM price, comps range — the most important output is missing from the report. | 4 hrs |

#### P1: High Value (adds major differentiation)

| Feature | Why It Matters | Effort |
|---------|---------------|--------|
| **Source-linked extraction** | Every number traceable to its page in the PDF — critical for trust and auditability. Store `(page, table, row)` per value, show in Excel as cell comment or Sources sheet. | 1 day |
| **Bull / Bear / Base scenarios in DCF** | Analysts always present valuation as a range. A single DCF number looks unsophisticated. Add 3 scenario columns to DCF sheet. | 1 day |
| **PDF export** | Users need to share analysis as PDF. Use `libreoffice --headless` or WeasyPrint. | 4 hrs |
| **Multi-year extraction from single PDF** | Currently limited. Most annual reports have 5-year history — extract all in one pass. | 1 day |

#### P2: Platform Features (post-hackathon roadmap)

| Feature | Why It Matters |
|---------|---------------|
| **Analysis history** | SQLite-based — re-access prior analyses without re-running |
| **Batch upload** | Run 5+ companies in one session, download as ZIP |
| **Side-by-side comparison** | 2-company comps view — sector analysis use case |
| **Actuals vs. estimates** | Store user's prior estimates, compare to reported actuals |
| **Investment thesis generation** | Buy/Hold/Sell with one-paragraph rationale — highest-value output |
| **User accounts** | Save and own analyses, team sharing |
| **Segment-level extraction** | Revenue and margin by business segment |
| **Management tone analysis** | Sentiment score from narrative sections |

---

## 8. User Stories

### Epic 1: Core Analysis (MVP — Done)
- **US-001:** As a finance student, I want to upload a PDF and get a complete Excel model, so I can submit a professional analysis without 2 days of data entry.
- **US-002:** As an analyst, I want all Excel cells to use live formulas, so I can change WACC assumptions and see the model update automatically.
- **US-003:** As a user, I want a step-by-step progress indicator, so I'm not anxious about whether the system is working.
- **US-004:** As a user, I want to download both Excel and Word files, so I have one file for analysis and one for written commentary.

### Epic 2: Accuracy & Trust (P0–P1)
- **US-010:** As an analyst, I want every extracted number to show which page of the PDF it came from, so I can verify any figure by clicking to the source.  
  *Acceptance criteria: Every cell in IS/BS/CF has a comment with page number and table reference.*
- **US-011:** As a user, I want low-confidence extractions flagged with a visual warning, so I know which numbers to double-check.  
  *Acceptance criteria: Cells below 80% confidence highlighted in yellow in Verification sheet.*
- **US-012:** As an analyst, I want a bull/bear/base scenario in the DCF, so I can present a valuation range rather than a single point estimate.  
  *Acceptance criteria: DCF sheet has 3 scenario columns. Settings sheet has scenario dropdown.*

### Epic 3: Richer Output (P1)
- **US-020:** As a user, I want the Word report to include the Excel charts as images, so I can send one document that tells the full visual story.
- **US-021:** As an analyst, I want the Word report to include a valuation summary section (DCF range, DDM price, comps-implied range), so the most important output is in the report.
- **US-022:** As a finance educator, I want to run the same company through FinAnalyse and compare the output to my own model, so I can use it as a teaching tool in class.

### Epic 4: Multi-Company (P2)
- **US-030:** As an analyst covering a sector, I want to upload 3 competitors' reports and get a side-by-side comparison sheet, so I can benchmark margins and valuation in one view.
- **US-031:** As a user, I want my past analyses saved so I can re-access them without re-running the pipeline.

---

## 9. Design & UX

### Visual Language
The design deliberately mirrors institutional investment bank tools — dark, professional, focused.

| Token | Value | Use |
|-------|-------|-----|
| Background | `#0D1B2A` (Navy) | Page background |
| Surface | `#1B2E45` (Navy Mid) | Cards, header |
| Accent | `#C9A84C` (Gold) | CTAs, borders, highlights |
| Text Primary | `#F4F6F9` | Body text |
| Text Muted | `#8A9BB0` | Labels, hints |
| Success | `#2ECC71` | Download cards, complete state |
| Error | `#E74C3C` | Failures, warnings |
| Border radius | 10px cards, 8px buttons | Consistent rounding |

This palette continues into the Excel workbook — the same navy/gold theme throughout, so the product feels cohesive from web UI to output file.

### UX Principles

1. **Zero learning curve** — 4-step "How it works" is the only instruction. No onboarding flow needed.
2. **Progressive disclosure** — Show only what's relevant: upload form → progress tracker → download cards.
3. **Confidence builds trust** — The step-by-step progress tracker (labelled stages, animated indicators) makes the pipeline legible and reduces anxiety.
4. **Professional output = professional credibility** — The Excel file should look like it came from Goldman Sachs, not a student.
5. **Error transparency** — Never fail silently. If confidence is low, tell the user which fields were uncertain.

### Missing UX Flows to Design

#### Flow A: Confidence Review (not built)
```
After processing → yellow banner: "3 values flagged low confidence"
→ List of affected cells with source page
→ User marks each "Verified" or "Override with manual value"
→ Model updates
```

#### Flow B: Scenario Toggle (not built)
```
DCF sheet: dropdown [Base Case v] [Bull] [Bear]
→ Changes revenue growth + margin assumptions
→ Implied price range: Bear ₹1,200 | Base ₹1,650 | Bull ₹2,100
```

#### Flow C: Source Link (not built)
```
User sees Revenue = ₹94,432 Cr in Excel
→ Cell comment: "Source: Page 148, Table 3, Row 2"
→ Click link → PDF opens to exact page
```

---

## 10. Technical Architecture

```
INPUT LAYER
──────────────────────────────────────────────────────────
  PDF Annual Report              Structured JSON
         │                              │
         ▼                              ▼
┌──────────────────────────────────────────────────────┐
│  pdf_parser.py (pdfplumber + pymupdf)                │
│  ↳ Word-position column detection                    │
│  ↳ Table extraction with confidence scoring          │
└───────────────────────┬──────────────────────────────┘
                        │ confidence < 75%?
                        ▼
┌──────────────────────────────────────────────────────┐
│  extractor.py (Claude API — tool_use)                │
│  ↳ Pass 1: Extract all 3 statements                  │
│  ↳ Pass 2: Self-verification against PDF             │
│  ↳ Merge: local values preferred, API fills gaps     │
└───────────────────────┬──────────────────────────────┘
                        │
                        ▼
            FinancialData (Pydantic)
            IS + BS + CF + confidence scores
                        │
         ┌──────────────┼──────────────┐
         ▼              ▼              ▼
  excel_builder    verifier.py    analyzer.py
  (11 sheets)      (BS equation,  (Claude API
   xlsxwriter)      cash check)    commentary)
         │                              │
         ▼                              ▼
     .xlsx file               report_generator.py
                                  (python-docx)
                                      │
                                      ▼
                                  .docx file
                                      │
                           ┌──────────┴──────────┐
                           ▼                     ▼
                    FastAPI (app.py)          Download
                    Job store (jobs.py)       links served
```

### Technology Choices

| Purpose | Library | Why |
|---------|---------|-----|
| AI extraction + commentary | `anthropic` Claude Sonnet 4.6 | Best PDF understanding + tool-use structured output |
| Local PDF parsing | `pdfplumber` + `pymupdf` | Free, fast, no API cost — handles most clean PDFs |
| Excel generation | `xlsxwriter` | Most complete formula/chart/format library for Python |
| Word report | `python-docx` | Standard Python `.docx` generation |
| Web backend | `FastAPI` + `uvicorn` | Fast, async, modern Python framework |
| Data validation | `pydantic` | Type-safe financial data models |

---

## 11. Competitive Positioning

```
             Single-company only ◄──────────────────► Full platform

Manual Excel             ░░░░░░  (0 automation, high error rate)
Screener.in / Finviz     ██░░░░  (data only, no model, no valuation)
Generic AI (ChatGPT)     █░░░░░  (no structured output, no Excel, hallucination)
Daloopa                  ████░░  (extraction + Excel, enterprise-only, expensive)
Pascal AI                █████░  (full platform, hedge funds only, $10k+/yr)
FinAnalyse AI            ████░░  (extraction + full model + AI report, free, accessible)
```

**FinAnalyse's unique position:**
- Only tool that goes from raw PDF → professional financial model + written report in one pipeline
- Accessible to everyone — not enterprise-gated, no subscription required
- Built on Claude API — best-in-class PDF document understanding
- Output quality matches institutional tools
- Local-first extraction (pdfplumber runs without API key — fast, private, no cost)

---

## 12. Phasing & Roadmap

### Phase 1–4 ✅ Complete
Core pipeline: extraction → Excel workbook → charts → Word report (all 11 sheets, live formulas, AI commentary, verification)

### Phase 5 ✅ (In Progress)
Web frontend: drag-drop upload, progress tracking, download cards, FastAPI backend

### Phase 6 — Hackathon Priority 🔲
- [ ] PDF column detection fix (word-position-based — top accuracy issue)
- [ ] Charts embedded in Word report (`add_picture()`)
- [ ] Valuation section in Word report
- [ ] Multi-year extraction from single PDF
- [ ] PDF export option

### Phase 7 — Post-Hackathon (V1.1)
- Analysis history (SQLite, re-access past runs)
- Bull/Bear/Base scenario toggle in DCF
- Source-linked extraction (page numbers per cell)
- Confidence review UX (flag + override flow)

### Phase 8 — V2
- User accounts + authentication
- Batch upload (5+ PDFs → ZIP download)
- Side-by-side company comparison
- Actuals vs. estimates comparison
- Investment thesis generation (Buy/Hold/Sell)
- Segment-level extraction
- API access

---

## 13. Go-To-Market Strategy (MoodBudget-style)

### Pre-Launch (Before Hackathon Demo)
- Record a 2-minute demo video: drop Infosys PDF → show 11-sheet Excel model
- Post on LinkedIn — finance communities, MBA groups, CFA study groups
- Reach out to 3 finance professors for classroom pilot

### Launch (Hackathon Demo)
- Live demo: 3 companies processed in real-time
- Show before/after: PDF + blank Excel vs. finished 11-sheet model
- Show output quality: open the Excel, navigate to DCF sensitivity table
- Show the Word report: "This is what an equity research analyst writes in 3 hours. We generate it in 3 minutes."

### Post-Launch (Growth)
- **Viral loop:** The Excel + Word output IS the marketing — every shared file is an ad
- **Community:** Finance Discord servers, Reddit r/CFA r/investing r/IndiaInvestments
- **Content:** Weekly "company analysis" posts using FinAnalyse output as the basis
- **Referral:** "Analysed with FinAnalyse AI" footer in Word report with link

---

## 14. Risks & Mitigations

| Risk | Severity | Mitigation |
|------|----------|------------|
| PDF column detection fails (Indian annual reports multi-column layout) | Critical | Word-position-based detection fix (Phase 6 top priority) |
| Claude API hallucination (fabricates a number) | Critical | Two-pass verification. Balance sheet equation check. Source-linking requirement |
| Balance sheet equation fails | High | Verifier.py catches and flags. User sees in Verification sheet |
| Fiscal year mismatch (company FY ends March vs December) | Medium | Explicit FY input by user. FY end date field |
| User uploads wrong PDF (not an annual report) | Medium | Confidence score will be near 0. Clear error message |
| API rate limits during demo with multiple submissions | High | Job queuing with max concurrency control in FastAPI |

---

## 15. What to Design More

Based on the MoodBudget PRD framework, here are the **design artifacts still needed** for a complete PRD:

### A. Low-Fidelity Wireframes (to sketch)
1. **Analysis History page** — grid of past runs with company, date, download links
2. **Confidence Review modal** — flagged extractions list with Override input fields
3. **Settings / Assumptions editor** — pre-analysis screen to confirm WACC, beta, growth rate
4. **Comparison view** — two companies side by side with delta columns

### B. High-Fidelity Screens (to design in Figma/Excalidraw)
1. **Home / Upload screen** — current web UI (exists, needs Figma spec)
2. **Progress tracker** — current animated step tracker (exists, needs spec)
3. **Download / Results screen** — current (exists, needs spec)
4. **History page** — new screen (doesn't exist yet)
5. **DCF Scenario toggle** — Excel UI showing bull/bear/base dropdown

### C. Product Flows to Map
1. **Confidence correction flow** — user reviews flagged extractions, overrides manually
2. **Multi-company comparison flow** — add competitor after first analysis
3. **Returning user flow** — opens history, re-downloads or updates with new quarter data

### D. What MoodBudget Does That We Should Add
| MoodBudget Element | FinAnalyse Equivalent |
|--------------------|----------------------|
| Gamification / rewards | Streak: "You've analysed 5 companies this quarter" badge |
| Social sharing | "Share this analysis" → generates shareable link to summary |
| Personalized recommendations | "You analyse pharma a lot — try Sun Pharma Q3?" |
| Financial education content | "What is WACC?" tooltips inline in Excel / web UI |
| AI chatbot | "Ask FinAnalyse" — query your model: "What was EBITDA margin in FY23?" |

---

## Appendix A: Output Artifact Inventory

| Output | Format | Status |
|--------|--------|--------|
| Excel Workbook | `.xlsx` — 11 sheets, live formulas | ✅ Built |
| Word Report | `.docx` — 7-section AI commentary | ✅ Built |
| PDF Report | `.pdf` — same as Word, for sharing | ❌ Missing |
| Charts in Word | Embedded PNG images | ❌ Missing |
| Source Links Sheet | Excel tab — cell → PDF page mapping | ❌ Missing |

## Appendix B: Demo Script

**Setup:** Infosys FY2024 PDF, Sun Pharma FY2024 PDF, Apple 10-K 2024

1. Show "Before" — open the raw 300-page PDF. "This is what an analyst faces." (30s)
2. Drop Infosys PDF → fill 3 fields → hit Run. "That's it."
3. While processing (~3 min), explain the pipeline architecture on a slide
4. Download Excel → open → show 11 sheets → highlight DCF sensitivity table
5. Download Word → show AI commentary → "This reads like a senior analyst wrote it"
6. "The same process that takes 6 hours now takes 3 minutes. Zero marginal cost. Built on Claude API."

---

---

# Part II — Enterprise B2B Product Strategy

> This section extends the hackathon PRD into a commercial enterprise offering targeting institutional buyers: asset managers, investment banks, equity research firms, and corporate strategy teams.

---

## 16. Enterprise Market Opportunity

### Why B2B Enterprise is the Right Go-To-Market

The consumer/prosumer version (free, self-serve) proves the technology and builds brand. The revenue model is enterprise — institutional buyers have the budget, the workflow fit, and the volume.

| Segment | Number of Target Firms (India) | Est. Seats/Firm | ACV Target |
|---------|-------------------------------|-----------------|------------|
| Domestic AMCs (mutual funds) | 45 | 15–30 analysts | ₹15–30L/yr |
| Equity research boutiques | 200+ | 5–15 analysts | ₹5–12L/yr |
| Investment banks (mid-market) | 50+ | 10–25 analysts | ₹12–25L/yr |
| Corporate strategy/M&A teams | 500+ | 3–8 analysts | ₹3–8L/yr |
| Wealth management firms | 300+ | 5–20 analysts | ₹5–15L/yr |
| Big 4 advisory (TS/FDD teams) | 4 firms | 20–80 analysts | ₹20–60L/yr |

**Total addressable market (India, conservative):** ₹800–1,200 Cr annually  
**Initial target (Year 1):** 20 enterprise clients → ₹3–5 Cr ARR

### The Institutional Pain (Different from Consumer)

Individual analysts waste time. Enterprise firms waste analyst headcount — their scarcest, most expensive resource.

- A 10-analyst equity research team covering 150 companies does ~600 model updates per year
- At 4 hrs per update: **2,400 analyst-hours/year burned on data entry**
- At ₹25L fully-loaded cost per analyst: **₹60L of pure cost with zero analytical value**
- FinAnalyse reclaims that time and redirects it to investment judgment

---

## 17. Enterprise Personas (Buyer vs. User)

Enterprise has two distinct personas: the **economic buyer** who approves the budget and the **end user** who uses the tool daily. Both must be satisfied.

### Economic Buyer Persona — Head of Research / CIO

**Name:** Vikram, Head of Equity Research, mid-sized AMC  
**Budget authority:** ₹10–50L annual software budget  
**Pain:**
- "My analysts are spending too much time on mechanics and not enough on differentiated thinking."
- "I can't justify hiring another analyst. I need to 10x the output of the ones I have."
- "Data accuracy issues in models have caused errors in client reports twice this year."

**Buying criteria:**
1. Accuracy — "Is the extracted data auditable? Can I defend every number?"
2. Security — "Where does our data go? Is it hitting a third-party AI?"
3. Integration — "Does this plug into Bloomberg, FactSet, or our internal systems?"
4. Compliance — "Is this SEBI-compliant in terms of data handling?"
5. ROI — "Show me a time-saving calculation I can put in front of my CFO."

**Success metric:** Approved budget, signed contract, rolled out to team within 30 days.

---

### End User Persona — Senior Equity Analyst (Enterprise)

**Name:** Neha, Senior Analyst at AMC, covers 18 pharma + FMCG companies  
**Daily tool stack:** Bloomberg, Excel, FactSet, internal CRM  
**Pain:**
- "Quarterly earnings season means 12-hour days just updating models."
- "I have to rebuild the model every time the company changes its reporting format."
- "I trust my own models more than AI outputs — I need to be able to verify every cell."

**Adoption barrier:** Trust. Neha won't use a tool she can't audit.  
**Adoption driver:** Time saved during earnings season. If she saves 3 hours per company × 18 companies = 54 hours per quarter, she will champion the tool internally.

**Success metric:** Independently verifies 5 extractions against source PDFs. All match. She becomes internal champion.

---

### Enterprise Admin Persona — IT / Compliance Lead

**Name:** Rajesh, VP Technology at the AMC  
**Concerns:**
- Data residency: "Where is the data processed? Can we get India-only hosting?"
- API key management: "We can't expose a shared API key to 25 analysts."
- SSO: "Our firm uses Okta. All tools must integrate."
- Audit log: "Who ran what analysis? What data was submitted?"

---

## 18. Enterprise Feature Requirements

### Tier 1: Enterprise Security & Control (Required to Close Any Deal)

| Feature | Description | Priority |
|---------|-------------|----------|
| **SSO / SAML integration** | Okta, Azure AD, Google Workspace — no separate logins | P0 |
| **Role-based access control (RBAC)** | Admin / Analyst / Viewer roles. Admins manage API keys and users | P0 |
| **Audit log** | Every analysis run: who, when, what company, what file, outcome | P0 |
| **Data isolation** | No cross-tenant data leakage. Each firm's data stored separately | P0 |
| **On-premises / VPC deployment option** | Deploy in client's AWS/Azure VPC. No data leaves their cloud | P1 |
| **API key vault** | Firm-level Anthropic API key management. Analysts don't hold keys | P0 |
| **Retention controls** | Admin sets how long analyses and uploaded files are stored | P1 |

### Tier 2: Workflow Integration (Increases Stickiness)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Bloomberg data connector** | Pull historical data from Bloomberg to pre-populate models | P1 |
| **FactSet connector** | Same — FactSet is common in Indian AMCs | P1 |
| **REST API access** | Enterprise clients can trigger analyses programmatically from their own systems | P1 |
| **Webhook notifications** | "Analysis complete" event → Slack / Teams / internal systems | P1 |
| **Excel add-in** | Run FinAnalyse from within Excel. Update a model with one click | P2 |
| **Custom output templates** | Firm-specific Excel and Word templates (brand colors, firm logo, disclaimer) | P1 |
| **CRM integration** | Push analysis outputs to Salesforce / HubSpot deal records | P2 |

### Tier 3: Scale & Collaboration (Differentiates from Individuals)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Team workspace** | Shared analysis library. Any analyst can access any firm's prior runs | P0 |
| **Coverage universe management** | Admin defines the firm's coverage list. Analysts assigned to sectors | P1 |
| **Batch processing** | Upload 20 PDFs, queue all, download as ZIP when complete | P0 |
| **Model versioning** | Track how a company's model changes across quarters. Compare FY24 Q1 vs Q2 | P1 |
| **Annotation & comments** | Analysts add notes to cells / sections. Visible to team members | P2 |
| **Approval workflow** | Senior analyst reviews before analysis is shared with client-facing team | P2 |

### Tier 4: Compliance & Reporting (Required for Regulated Firms)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Disclaimer management** | Auto-append firm-specific regulatory disclaimers to all Word/PDF outputs | P0 |
| **Data lineage report** | Full record of what PDF was submitted, what was extracted, what Claude generated | P1 |
| **Extraction confidence report** | Per-analysis PDF showing every flagged value and how it was resolved | P1 |
| **SEBI compliance mode** | Ensures all research outputs meet SEBI Research Analyst Regulations 2014 format | P2 |

---

## 19. Enterprise Pricing Model

### Pricing Philosophy
Enterprise SaaS pricing. Seat-based with volume tiers. Annual contracts only. No per-analysis charges — analysts need unlimited runs during earnings season.

### Pricing Tiers

| Tier | Seats | Annual Price | Per Seat/Month | Includes |
|------|-------|-------------|----------------|----------|
| **Starter** | 1–5 | ₹3.6L | ₹6,000 | Core features, standard templates, email support |
| **Growth** | 6–20 | ₹9.6L | ₹4,000 | + Batch processing, custom templates, audit log, SSO |
| **Enterprise** | 21–100 | ₹24L–₹96L | ₹2,000–₹3,000 | + API access, VPC deployment, SLA, dedicated CSM |
| **Enterprise+** | 100+ | Custom | Custom | + Bloomberg/FactSet connectors, on-prem, custom build |

### Add-Ons
| Add-On | Price |
|--------|-------|
| Bloomberg connector | ₹3L/yr |
| FactSet connector | ₹3L/yr |
| On-premises deployment | ₹5L one-time + ₹1L/yr maintenance |
| Custom Excel template design | ₹50K one-time |
| Dedicated training (half-day) | ₹25K |

### ROI Justification (for Buyer)
```
10-analyst team
Average analyst cost: ₹25L/yr fully loaded
Hours saved per analyst per year: 400 hrs (1 model × 4 hrs × 100 companies/year)
→ 400 hrs / 2,000 hrs/yr = 20% of analyst time reclaimed
→ 20% × ₹25L = ₹5L value per analyst
→ 10 analysts × ₹5L = ₹50L value generated
→ FinAnalyse cost (Growth tier, 10 seats): ₹9.6L/yr
→ ROI: 5.2x in year 1
```

---

## 20. Enterprise Sales Motion

### Sales Strategy: Land and Expand

**Land:** Start with one team (e.g., equity research) within a firm. 5–10 seat pilot.  
**Expand:** Prove ROI in earnings season → expand to full research team → cross-sell to corporate strategy / M&A team.

### Sales Cycle

```
DISCOVER                  EVALUATE               CLOSE               EXPAND
─────────────────────     ──────────────────     ─────────────────   ────────────────
Outbound to HOD/CIO  →   30-day pilot (free) →  Annual contract  →  Add seats/teams
LinkedIn / referral       Live onboarding         ACV ₹5–25L          Renew + upsell
Content marketing         Security review         MSA + DPA           QBRs quarterly
Finance conferences       IT/compliance sign-off
```

### Pilot Structure (30-Day Free Trial)
- **Week 1:** Onboarding. IT setup (SSO, API key), 5 analysts trained.
- **Week 2–3:** Analysts run their own coverage. FinAnalyse vs. manual model comparison.
- **Week 4:** ROI review with Head of Research. Usage report. Proposal delivered.

### Key Sales Objections & Responses

| Objection | Response |
|-----------|----------|
| "We don't trust AI accuracy" | Every extraction is auditable. Source-linked to exact PDF page. Verifier cross-checks BS equation. Show them the Verification sheet. |
| "Our data is sensitive — what happens to it?" | Data is processed in-memory, never stored on our servers beyond your retention setting. VPC deployment available for zero-data-egress. |
| "We already have Bloomberg/FactSet" | Bloomberg gives you data. FinAnalyse gives you a complete model in 3 minutes. They complement each other — we can pull Bloomberg data in. |
| "We have internal Excel models we've used for years" | FinAnalyse can output to your custom template. Your existing model structure, populated by AI. |
| "Too expensive" | Run the ROI calc. At ₹9.6L/yr for 10 analysts, you're paying ₹80K/analyst/year to save ₹5L of analyst time. 5x ROI. |

---

## 21. Enterprise Customer Success Model

### Onboarding Playbook (30-day)

**Day 1:** SSO configured, API key vault set up, admin RBAC assigned  
**Day 2–3:** Coverage universe imported, output templates customized to firm branding  
**Day 5:** Analyst training session (1 hour) — live walkthrough with 2 firms from their coverage  
**Day 14:** Mid-point check-in with HOD — adoption metrics, any accuracy issues flagged  
**Day 30:** ROI review — analyses run, hours saved, analyst feedback collected  

### Ongoing Success

| Cadence | Activity |
|---------|----------|
| Quarterly | Business review with HOD — usage, ROI, new use cases |
| Monthly | Product update briefing — new features, accuracy improvements |
| Earnings seasons | Proactive support — FinAnalyse team on standby for batch runs |
| Annual | Contract renewal + expansion conversation |

### Health Score Signals (Early Warning)
- **Green:** > 3 analyses/analyst/week, < 5% error flags per run
- **Yellow:** < 1 analysis/analyst/week, > 20% error flags
- **Red:** 0 analyses in 14 days → immediate CSM outreach

---

## 22. Enterprise Data & Security Architecture

### Data Flow (Enterprise Tenant)

```
ANALYST                     FINANALYSE ENTERPRISE             EXTERNAL
───────────                 ──────────────────────            ────────
Browser / API  ──HTTPS──►  Load balancer (TLS 1.3)
                           │
                           ▼
                    Auth gateway (SSO/SAML)
                           │
                    Tenant routing
                           │
                    ┌──────────────────────┐
                    │  Tenant-isolated VPC  │
                    │  ┌────────────────┐  │
                    │  │ PDF processor  │──┼──► Claude API (Anthropic)
                    │  │ (ephemeral)    │  │    [Data deleted post-call]
                    │  └────────────────┘  │
                    │  ┌────────────────┐  │
                    │  │ Excel builder  │  │
                    │  │ Report gen     │  │
                    │  └────────────────┘  │
                    │  ┌────────────────┐  │
                    │  │ Tenant DB      │  │  ◄── Encrypted at rest (AES-256)
                    │  │ (analyses,     │  │
                    │  │  audit logs)   │  │
                    │  └────────────────┘  │
                    └──────────────────────┘
```

### Security Standards Targeted

| Standard | Status |
|----------|--------|
| SOC 2 Type II | Target: 12 months post-launch |
| ISO 27001 | Target: 18 months post-launch |
| VAPT (Vulnerability assessment) | Before any enterprise deal closes |
| DPDP Act 2023 (India) compliance | Required for Indian institutional clients |
| Data Processing Agreement (DPA) | Standard DPA template ready at launch |

---

## 23. Enterprise Product Roadmap

### Q1 2026 (Hackathon → MVP)
- [x] Core pipeline (extraction, Excel, Word report)
- [x] Web UI (drag-drop, progress, download)
- [ ] PDF column detection fix
- [ ] Charts in Word report
- [ ] Multi-year extraction

### Q2 2026 (Enterprise Foundation)
- [ ] User accounts + JWT authentication
- [ ] Team workspaces (shared analysis library)
- [ ] RBAC (Admin / Analyst / Viewer)
- [ ] Audit log
- [ ] Custom output templates (logo, branding, disclaimer)
- [ ] Batch processing (10 PDFs → ZIP)
- [ ] SSO (Okta, Azure AD)

### Q3 2026 (Enterprise Sales-Ready)
- [ ] REST API (programmatic analysis trigger)
- [ ] Webhook notifications
- [ ] VPC / on-premises deployment option
- [ ] Data lineage and confidence report PDFs
- [ ] Bloomberg connector (beta)
- [ ] VAPT completion
- [ ] DPA and MSA templates finalized
- [ ] First 5 enterprise pilots live

### Q4 2026 (Scale)
- [ ] FactSet connector
- [ ] Model versioning (quarter-over-quarter diff)
- [ ] Approval workflow
- [ ] Excel add-in (beta)
- [ ] SOC 2 Type II audit initiated
- [ ] 20 enterprise clients, ₹3Cr ARR target

### 2027 (Platform)
- [ ] Actuals vs. estimates tracking (store prior quarter estimates, compare to reported)
- [ ] Investment thesis generation (Buy/Hold/Sell with rationale)
- [ ] Segment-level extraction (revenue and margin by business division)
- [ ] Management tone analysis (sentiment scoring of MD&A narrative)
- [ ] Multi-market support: SGX, LSE, NYSE/NASDAQ filings (10-K, 20-F, Annual Report)
- [ ] Mobile app (view analyses, share reports, not for input)

---

## 24. Enterprise vs. Consumer Feature Matrix

| Feature | Free (Consumer) | Starter | Growth | Enterprise |
|---------|----------------|---------|--------|------------|
| Analyses per month | 3 | Unlimited | Unlimited | Unlimited |
| PDF + JSON input | ✅ | ✅ | ✅ | ✅ |
| 11-sheet Excel output | ✅ | ✅ | ✅ | ✅ |
| Word report | ✅ | ✅ | ✅ | ✅ |
| PDF export | ❌ | ✅ | ✅ | ✅ |
| Analysis history | ❌ | 90 days | 2 years | Unlimited |
| Team workspace | ❌ | ❌ | ✅ | ✅ |
| Batch processing | ❌ | ❌ | ✅ (10 PDFs) | ✅ (unlimited) |
| Custom templates | ❌ | ❌ | ✅ | ✅ |
| SSO / SAML | ❌ | ❌ | ✅ | ✅ |
| RBAC | ❌ | ❌ | ✅ | ✅ |
| Audit log | ❌ | ❌ | ✅ | ✅ |
| REST API access | ❌ | ❌ | ❌ | ✅ |
| Bloomberg connector | ❌ | ❌ | ❌ | Add-on |
| VPC / on-premises | ❌ | ❌ | ❌ | ✅ |
| Dedicated CSM | ❌ | ❌ | ❌ | ✅ |
| SLA (99.5% uptime) | ❌ | ❌ | ❌ | ✅ |
| Support | Community | Email | Priority email | Named CSM + Slack |

---

## 25. Enterprise KPIs & Success Metrics

### Revenue Metrics
| Metric | Q2 2026 | Q4 2026 | EOY 2027 |
|--------|---------|---------|---------|
| Enterprise clients | 2 | 20 | 75 |
| ARR | ₹20L | ₹3Cr | ₹12Cr |
| ACV (avg contract value) | ₹10L | ₹15L | ₹16L |
| Net Revenue Retention | — | > 110% | > 120% |
| Sales cycle (days) | — | < 60 | < 45 |

### Product Metrics (Enterprise)
| Metric | Target |
|--------|--------|
| Analyses per analyst per week | > 3 |
| Extraction accuracy (verified by client) | > 98% |
| Onboarding time (SSO → first analysis) | < 2 hours |
| Enterprise NPS | > 50 |
| Renewal rate (Year 1 → Year 2) | > 85% |

### Expansion Metrics
| Metric | Target |
|--------|--------|
| Expansion revenue (upsells within existing clients) | > 30% of new ARR |
| Average seat expansion per client (Year 2) | +40% seats |
| Cross-team expansion (e.g., research → M&A) | > 40% of clients |

---

## Appendix C: Enterprise Competitive Landscape

| Competitor | Price | Strengths | Weaknesses vs. FinAnalyse |
|-----------|-------|-----------|--------------------------|
| **Daloopa** | $10k–$50k/yr | Best-in-class extraction accuracy, Bloomberg integration | No AI commentary, no valuation model, US-only focus |
| **Pascal AI** | $10k–$100k/yr | End-to-end hedge fund platform | Overkill for mid-market, no India coverage, very expensive |
| **AlphaSense** | $15k–$50k/yr | Search + NLP across filings | Not a model builder — different use case |
| **Visible Alpha** | Enterprise | Consensus estimates, model platform | Expensive, US-centric, not an extraction tool |
| **Bloomberg Excel** | $25k/yr | Deep data, Excel add-in | Data only — no model builder, no AI commentary |
| **Manual + ChatGPT** | $20/month | Familiar, flexible | No structured output, hallucination risk, still hours of work |

**FinAnalyse's enterprise moat:**
- Only tool that produces a complete valuation model (not just data) in one pipeline
- Purpose-built for Indian financial reporting formats (Indian GAAP, Ind AS, SEBI filings)
- Claude API — best document understanding, tool-use structured extraction, lowest hallucination rate
- Priced for mid-market (₹3–25L range) — below the threshold that requires extensive procurement cycles

---

## Appendix D: Enterprise Deal Qualification (MEDDIC)

| MEDDIC Element | What to Identify |
|---------------|-----------------|
| **Metrics** | How many analysts? How many models updated per quarter? Current hours/model? |
| **Economic Buyer** | Head of Research or CIO — who signs the contract? |
| **Decision Criteria** | Accuracy, security, integration, ROI — rank order their priorities |
| **Decision Process** | IT security review? Legal DPA sign-off? Board approval for ₹10L+? |
| **Identify Pain** | Earnings season overload? Specific accuracy incident? Headcount freeze? |
| **Champion** | Which analyst loves the product and will fight for budget internally? |
