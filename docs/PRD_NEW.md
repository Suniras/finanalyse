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

**FinAnalyse fills:** End-to-end PDF → model automation, accessible to students, independent analysts, boutique firms.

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
