# FinAnalyse

**Version**: 1.2  
**Date**: 9 April 2026  
**Hackathon**: Nurix hack-apr-26  
**Status**: Updated — v1.2 incorporates competitor-informed features from Pascal AI analysis

----
## Table of Contents

1. [Product Overview](#1-product-overview)
2. [Problem Statement](#2-problem-statement)
3. [Goals](#3-goals)
4. [Non-Goals](#4-non-goals)
5. [Target Users & Personas](#5-target-users--personas)
6. [Key User Journeys](#6-key-user-journeys)
7. [Functional Requirements](#7-functional-requirements)
8. [Non-Functional Requirements](#8-non-functional-requirements)
9. [Success Metrics](#9-success-metrics)
10. [Constraints](#10-constraints)
11. [Risks and Mitigations](#11-risks-and-mitigations)
12. [MVP Scope for Hackathon](#12-mvp-scope-for-hackathon)
13. [Post-MVP Roadmap](#13-post-mvp-roadmap)

> **v1.1 Change Note**: Added Analysis Library and Cross-Document Comparison Chat.  
> **v1.2 Change Note**: Added source-linking, red-flag detection, XBRL support, transcript ingestion, segment extraction, and multi-document comparison — informed by competitive analysis of Pascal AI.

---

## 1. Product Overview

FinAnalyse is an AI-powered financial report analysis platform that converts raw annual report PDFs into complete, investment-grade analysis packages in minutes — with no human intervention.

A user uploads one or more annual report PDFs. The system autonomously extracts all three core financial statements (Income Statement, Balance Sheet, Cash Flow Statement) across all reported fiscal years, validates the data for internal consistency, generates professional multi-section written commentary, produces a formatted Word document ready for distribution, surfaces six prioritised analyst recommendations grounded in the specific figures extracted, and opens a contextual Q&A chatbot scoped to that company's data.

Every completed analysis is stored in a persistent **Analysis Library** — a browsable catalogue of all previously processed reports. From the Library, a user can revisit any past analysis, re-enter the chatbot for a single company, or initiate a **Cross-Document Comparison** session that grounds the chatbot simultaneously across two or more analyses. Comparison sessions let users ask questions like "How does Company A's leverage compare to Company B's?" or "Which company has stronger cash conversion?" with the AI reasoning over both datasets in a single conversation.

The output is not a summary. It is the kind of structured, data-grounded analysis that a trained equity analyst would produce — covering revenue trends, margin dynamics, balance sheet leverage, cash generation quality, key risks, and key strengths — delivered in minutes rather than days, and permanently accessible for future reference and comparison.

---

## 2. Problem Statement

### The Mechanical Tax on Analysts

Every reporting cycle, financial analysts spend a disproportionate share of their time on mechanical, rule-governed work: locating financial tables in dense PDFs, extracting values, building ratio models, and writing templated commentary around standard metrics. This work does not require the judgment that justifies hiring senior analysts — it requires pattern recognition, precision, and time.

For firms covering multiple companies, this creates a hard capacity constraint. Either coverage is delayed, depth is sacrificed, or junior analysts are bottlenecked on data entry rather than analysis. The problem is not skill scarcity — it is tooling scarcity.

### The Access Gap for Non-Institutional Investors

Individual investors, finance students, and small fund teams have no practical path to institutional-quality financial analysis without access to Bloomberg terminals, research desks, or expensive data providers. The gap between what a professional equity team produces and what a retail investor can produce unaided is enormous — not because of a knowledge gap, but because of a time and tooling gap.

### The Core Insight

Financial analysis has two distinct layers:
- **Mechanical layer**: Locate data, extract it, compute standard metrics, apply known frameworks. Rule-governed, repetitive, document-bound.
- **Interpretive layer**: Form a view on what the numbers mean, identify what is surprising or concerning, develop conviction. Requires judgment and domain expertise.

Most workflows conflate these layers. Analysts spend significant time on mechanical work not because it requires their judgment, but because no adequate tool exists to handle it reliably. FinAnalyse fully automates the mechanical layer so that the interpretive layer — where expertise creates value — receives all of the available time and attention.

---

## 3. Goals

### Hackathon Goals

| # | Goal | Measurable Outcome |
|---|------|--------------------|
| G1 | Demonstrate end-to-end automation from PDF upload to analysis output | Full pipeline completes on a real annual report within the demo |
| G2 | Generate investment-grade commentary that reads as professional analysis | Commentary passes a side-by-side review against a human-written research note |
| G3 | Produce a downloadable .docx report that is demo-shareable without post-processing | Report opens cleanly in Word/Google Docs, correctly formatted |
| G4 | Surface grounded chatbot answers that cite specific figures from the extracted data | Chatbot correctly answers ≥3 test questions without hallucinating numbers |
| G5 | System handles at least one real-world annual report end-to-end without manual intervention | Demonstrated live on a public company's filing |
| G6 | All completed analyses are persistently stored and accessible via an Analysis Library | Library renders previously processed reports; user can re-enter any past analysis |
| G7 | Users can initiate a cross-document comparison chat grounded on two analyses simultaneously | Chatbot correctly answers ≥2 comparison questions across two companies without confusing their data |

### Product Goals (Post-Hackathon)

| # | Goal |
|---|------|
| G6 | Reduce time-to-analysis from days to under 10 minutes for any annual report |
| G7 | Match or exceed institutional commentary quality on standard financial metrics |
| G8 | Support multi-company batch processing for analyst teams |
| G9 | Provide a confidence-graded extraction so users know where to verify manually |
| G10 | Become the default pre-read tool before an analyst writes their own note |

---

## 4. Non-Goals

The following are explicitly out of scope for the current product:

| # | Non-Goal | Reason |
|---|----------|--------|
| NG1 | Real-time market data, stock price feeds, or valuation modelling | Requires data licensing and a separate financial data infrastructure |
| NG2 | Peer comparison / sector benchmarking | Requires a database of pre-analysed peer companies |
| NG3 | User authentication and access control | Adds complexity without hackathon demo value; post-MVP. The library is shared/global in MVP. |
| NG4 | Quarterly report (10-Q) parsing | Annual reports (10-K, AR) are primary; quarterly is structurally similar but lower priority |
| NG5 | Multi-language annual report support | English-language reports only for MVP |
| NG6 | Investment rating (Buy / Hold / Sell) generation | Requires normalised benchmarks and regulatory considerations |
| NG7 | Integration with downstream tools (Bloomberg, Excel, Notion) | API extensibility is post-MVP |
| NG8 | Team collaboration, shared workspaces, comments | Multi-user features are post-MVP |
| NG11 | Comparison across more than 2 companies simultaneously in a single chat session | Context window management becomes significantly harder at N>2; 2-company comparison is MVP |
| NG12 | Semantic search / vector similarity across the Analysis Library | Full RAG pipeline is post-MVP; structured context injection is used for MVP comparison sessions |
| NG9 | Automated web scraping of filings from SEC EDGAR or similar | User uploads documents manually in MVP |
| NG10 | Fine-tuned domain-specific LLM | Using Claude API with structured prompting; fine-tuning is post-MVP |

---

## 5. Target Users & Personas

### Primary Persona: The Overloaded Analyst

**Name**: Priya, Equity Research Associate  
**Role**: At a mid-sized asset manager covering 12 companies  
**Pain**: Spends 2–3 days per company per reporting cycle on extraction and initial commentary. Has no time for deeper thesis work.  
**Goal**: Cut the mechanical overhead to under an hour so she can spend her time on interpretation and differentiated insights.  
**Behaviour**: Uploads the annual report PDF, reviews the extracted figures for accuracy, reads the AI commentary as a first draft, downloads the Word report, and asks the chatbot follow-up questions before writing her own note.  
**What she needs**: Fast, accurate extraction with a clear confidence signal so she knows what to verify. Commentary that is substantive, not fluffy.

---

### Secondary Persona: The Self-Directed Individual Investor

**Name**: Arjun, retail investor with a concentrated portfolio  
**Role**: Software engineer by day, active stock picker by hobby  
**Pain**: Reads annual reports himself but cannot build a full model or write structured commentary — lacks the time and templates.  
**Goal**: Understand a company's financial health at an institutional depth without spending a weekend on it.  
**Behaviour**: Uploads a PDF, reads the full report output, uses the chatbot to drill into specific years or line items, and downloads the Word report to share with friends or keep for records.  
**What he needs**: Plain but precise language. Clear structure. A chatbot that answers specific questions without guessing.

---

### Tertiary Persona: The Finance Student

**Name**: Mei, MBA student studying financial analysis  
**Role**: Learning equity research methodology  
**Pain**: Wants to see how professional commentary is structured on real companies; manual work is too slow for learning at scale.  
**Goal**: Use the tool to rapidly analyse companies she studies in class; understand the connection between financial figures and written analysis.  
**Behaviour**: Uploads teaching-case annual reports, compares AI commentary to her own analysis, uses the chatbot to test her understanding.  
**What she needs**: Accurate, well-explained analysis. Confidence scores help her understand extraction quality.

---

## 6. Key User Journeys

### Journey 1: Standard Analysis (Primary Flow)

```
1. User opens the web application
2. User drags and drops one or more annual report PDFs onto the upload area
3. User optionally enters company name and selects fiscal years of interest
4. User clicks "Analyse"
5. System shows a processing status screen with live stage updates:
   - Parsing document...
   - Extracting financial statements...
   - Validating data...
   - Generating commentary...
   - Building report...
6. Analysis completes (target: < 5 minutes)
7. User sees the analysis dashboard:
   - Extracted financial tables (IS, BS, CFS) with confidence indicators
   - 7-section commentary (tabbed or scrollable)
   - 6 prioritised recommendations panel
8. User downloads the .docx report
9. User types a question into the chatbot: "What drove the margin compression in FY2023?"
10. Chatbot responds with a grounded, figure-citing answer
```

---

### Journey 2: Multi-Year Upload

```
1. User uploads two separate annual report PDFs (FY2022 and FY2023 filed separately)
2. System processes both documents and merges the extracted data into a single coherent dataset
3. Conflicts resolved by confidence score (higher-confidence source wins per field)
4. Analysis dashboard shows unified multi-year view
5. Commentary references trends across both years
```

---

### Journey 3: Low-Confidence Extraction

```
1. User uploads an annual report with non-standard table formatting
2. Local parsing yields incomplete data (confidence < 0.7 on balance sheet)
3. AI gap-fill pass supplements the missing fields
4. Confidence score displayed per statement: "Income Statement: 0.94 | Balance Sheet: 0.71 | Cash Flow: 0.88"
5. Low-confidence fields highlighted in the UI with a "Verify manually" indicator
6. Commentary is generated with a caveat note on lower-confidence sections
```

---

### Journey 5: Analysis Library Browse and Revisit

```
1. User opens the application — sees the Analysis Library on the home screen
2. Library shows a list of all previously processed analyses:
   - Company name, fiscal years covered, processing date, confidence scores
3. User clicks on a past analysis → opens its full dashboard (financial tables, commentary, recommendations)
4. User can download the .docx report again
5. User can re-enter the single-company chatbot for that analysis
```

---

### Journey 6: Cross-Document Comparison via Chatbot

```
1. User has just completed a new analysis for Company A
2. From the Analysis Library, user selects Company B (a previously processed analysis)
3. User clicks "Compare" — opens a Comparison Chat session
4. System builds a structured context containing:
   - Key financial metrics and ratios for both Company A and Company B
   - Condensed per-section commentary summaries for both
   - Full extracted financial data for both (available for retrieval in responses)
5. User asks: "Which company has stronger operating margins?"
6. Chatbot responds with specific figures for both companies, citing the relevant fiscal years
7. User asks: "How does Company A's debt load compare to Company B's, and which is riskier?"
8. Chatbot reasons over both balance sheets, cites D/E ratios and interest coverage for both
9. Chatbot is grounded exclusively in the two selected analyses — does not speculate beyond them
10. Conversation history is maintained across all turns within the session
```

---

### Journey 4: Chatbot Deep-Dive

```
1. Analysis is complete for Company X
2. User reads the commentary and wants to understand a specific figure
3. User asks: "How does the debt-to-equity ratio compare across the three years shown?"
4. Chatbot retrieves the relevant extracted figures and commentary section
5. Chatbot responds: "D/E ratio moved from 1.2x (FY2021) to 1.8x (FY2022) to 2.3x (FY2023),
   reflecting the debt-funded acquisition noted in the balance sheet section..."
6. Chatbot cites the source data and does not extrapolate beyond what was extracted
```

---

## 7. Functional Requirements

Priority tags: **M** = Must Have (MVP), **S** = Should Have, **C** = Could Have, **W** = Won't Have (this cycle)

### 7.1 Document Ingestion

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | System accepts PDF file uploads via drag-and-drop and file picker in the web UI | M |
| FR-02 | System accepts multiple PDF files in a single submission (up to 5 files, up to 50MB each) | M |
| FR-03 | System validates uploaded files are PDFs before processing (MIME type + magic bytes) | M |
| FR-04 | System accepts optional metadata: company name, fiscal years of interest | S |
| FR-05 | System accepts structured JSON financial data as an alternative to PDF upload | W |
| FR-06 | System generates a unique Job ID per submission and returns it immediately after upload | M |
| FR-06a | System accepts XBRL (.xml) files as an alternative high-accuracy input format for SEC-filed companies — XBRL extraction bypasses the PDF parsing pass entirely and achieves near-perfect accuracy | S |
| FR-06b | System accepts plain-text earnings call transcripts as a supplementary document alongside the annual report PDF — transcript content is used to enrich commentary with management guidance and tone | C |

### 7.2 Financial Statement Extraction

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-07 | System extracts the Income Statement (revenue, COGS, gross profit, operating expenses, EBITDA, EBIT, net income, EPS) | M |
| FR-08 | System extracts the Balance Sheet (current assets, non-current assets, total assets, current liabilities, long-term debt, equity) | M |
| FR-09 | System extracts the Cash Flow Statement (operating, investing, financing cash flows, free cash flow) | M |
| FR-10 | System extracts data for all fiscal years present in the document (minimum 2 years for trend analysis) | M |
| FR-11 | System uses a two-pass extraction strategy: local PDF parsing first, Claude API gap-fill for low-confidence or missing fields | M |
| FR-12 | Each extracted field carries a confidence score (0.0–1.0) | M |
| FR-13 | System produces an aggregated confidence score per financial statement | M |
| FR-14 | When multiple documents are submitted, system merges extracted data, deferring to the higher-confidence source per field | S |
| FR-15 | Extraction conflicts between documents are logged and surfaced in the UI | S |
| FR-15a | Every extracted numeric value carries a source citation: document filename, page number, and the section/table it was found in | M |
| FR-15b | Source citations are displayed inline in the financial tables UI — user can see exactly where each number came from with one click (or hover) | S |
| FR-15c | System extracts segment-level revenue and margin data where present (revenue by geography, revenue by product/segment, operating income by segment) | S |
| FR-15d | Segment data is stored separately from consolidated financials and surfaced in its own table in the analysis UI | S |

### 7.3 Data Validation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-16 | System checks that the balance sheet balances (total assets = total liabilities + equity), within a tolerance | M |
| FR-17 | System checks that net income change ties to the retained earnings delta on the balance sheet | M |
| FR-18 | System checks that cash flow from operations + investing + financing ties to the net change in cash on the balance sheet | M |
| FR-19 | Validation failures are flagged as warnings (not errors) — analysis proceeds with a caveat | M |
| FR-20 | Validation results are visible in the analysis UI | S |
| FR-20a | System performs red-flag detection: automatically identifies metrics that deviate significantly from prior-period values (configurable threshold, default ≥15% YoY swing on margins, ≥20% on absolute revenue/debt) | S |
| FR-20b | Red flags are surfaced as a distinct "Alerts" panel in the analysis UI — separate from validation warnings — with the specific metric, the deviation magnitude, and the years being compared | S |
| FR-20c | Red flags are included in the Key Risks commentary section and may trigger a high-priority recommendation | S |
| FR-20d | System flags structural anomalies: auditor changes, significant one-time items, and restatements when detectable from the document | C |

### 7.3b Custom KPI Extraction

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-15e | At the time of upload, user can specify custom KPIs to extract beyond the standard financial statements (e.g., ARR, NRR, GMV, subscribers, same-store sales, DAU/MAU) | C |
| FR-15f | System attempts to locate and extract user-specified KPIs from the document text; if found, they are stored alongside the standard financial data and included in commentary | C |
| FR-15g | Custom KPIs are displayed in a dedicated "Operating Metrics" section of the analysis dashboard | C |

### 7.4 Financial Ratio Computation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-21 | System computes gross margin, operating margin, EBITDA margin, net margin per year | M |
| FR-22 | System computes revenue growth YoY, net income growth YoY | M |
| FR-23 | System computes current ratio, quick ratio, debt-to-equity ratio, interest coverage ratio | M |
| FR-24 | System computes return on equity (ROE), return on assets (ROA), return on invested capital (ROIC) | M |
| FR-25 | System computes free cash flow conversion (FCF / net income) | M |
| FR-26 | All computed ratios are stored and available for commentary generation and chatbot grounding | M |

### 7.5 AI Commentary Generation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-27 | System generates an Executive Summary (2–3 paragraphs): overall financial health, headline trend | M |
| FR-28 | System generates a Revenue Analysis (2–3 paragraphs): growth trajectory, drivers, YoY commentary | M |
| FR-29 | System generates a Profitability Analysis (2–3 paragraphs): margin trends, EBITDA, net income quality | M |
| FR-30 | System generates a Balance Sheet Analysis (2–3 paragraphs): capital structure, leverage, liquidity | M |
| FR-31 | System generates a Cash Flow Analysis (2–3 paragraphs): FCF generation, quality of earnings, capex | M |
| FR-32 | System generates a Key Risks section (2–3 paragraphs): deteriorating metrics, structural concerns, leverage risk | M |
| FR-33 | System generates a Key Strengths section (2–3 paragraphs): competitive moat signals, cash generation, balance sheet resilience | M |
| FR-34 | All commentary sections are grounded in the actual extracted figures and computed ratios — no hallucinated data | M |
| FR-35 | Commentary cites specific figures (e.g., "Revenue grew 14% YoY to $4.2B in FY2023") rather than vague statements | M |

### 7.6 Recommendations Generation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-36 | System generates exactly 6 analyst recommendations | M |
| FR-37 | Each recommendation is tagged with a priority level: high, medium, or low | M |
| FR-38 | At least one recommendation identifies an urgent concern (tagged high priority) | M |
| FR-39 | Each recommendation is grounded in a specific figure or ratio from the extracted data, with a citation | M |
| FR-40 | Recommendations cover a mix of: urgent concerns, due diligence items, valuation checks, areas for further investigation | S |

### 7.7 Report Generation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-41 | System generates a .docx Word document containing: company header, all three financial tables, all 7 commentary sections, 6 recommendations | M |
| FR-42 | Report is consistently formatted following an equity research note structure (clearly sectioned, no raw JSON, professional typography) | M |
| FR-43 | Report is downloadable from the analysis UI without post-processing | M |
| FR-44 | Report filename: `FinAnalyse_<CompanyName>_<Date>.docx` | S |

### 7.8 Contextual Chatbot

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-45 | After analysis completes, user has access to a chatbot interface grounded in the extracted data and commentary for that job | M |
| FR-46 | Chatbot answers are scoped exclusively to the current job's data — no web search, no cross-job context leakage | M |
| FR-47 | Chatbot cites specific figures and section sources in its responses | M |
| FR-48 | Chatbot gracefully declines questions outside the scope of the analysed document ("That information is not present in this report") | M |
| FR-49 | Chatbot maintains conversation context across multiple turns in a session | S |

### 7.8b Comparative Analysis (Comps)

> These features leverage the Analysis Library as a data source — they become available once ≥2 analyses exist in the Library.

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-72 | From the Analysis Library, user can select 2–5 companies and generate an auto-populated comps table showing key metrics side-by-side (revenue, growth, margins, D/E, ROE, FCF conversion) | S |
| FR-73 | Comps table rows are the companies selected; columns are the financial metrics; values come from the most recent fiscal year in each company's analysis | S |
| FR-74 | Comps table is downloadable as a .csv or included in a .docx summary report | C |
| FR-75 | For any company in the Library, UI shows how its key metrics rank relative to other Library companies in the same rough sector (user-tagged) | C |

### 7.9 Analysis Library

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-55 | All completed analyses are stored persistently in the database and remain accessible indefinitely | M |
| FR-56 | The application home screen displays an Analysis Library: a list of all completed analyses sorted by most recent | M |
| FR-57 | Each Library entry shows: company name, fiscal years covered, processing date, per-statement confidence scores, and status | M |
| FR-58 | User can click any Library entry to open its full analysis dashboard (financial tables, commentary, recommendations, report download) | M |
| FR-59 | User can re-enter the single-company chatbot for any Library entry at any time | M |
| FR-60 | User can delete an analysis from the Library | S |
| FR-61 | Library supports basic search/filter by company name | S |

### 7.10 Cross-Document Comparison Chat

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-62 | User can select exactly two completed analyses from the Library and initiate a Comparison Chat session | M |
| FR-63 | A Comparison Chat session maintains a shared conversation history scoped to the two selected analyses | M |
| FR-64 | System constructs a structured comparison context from both analyses: key financial metrics, computed ratios, per-section commentary summaries, and full extracted financial data for both companies | M |
| FR-65 | The comparison context is injected into the LLM system prompt such that the model reasons over both datasets simultaneously | M |
| FR-66 | Chatbot responses in a comparison session explicitly attribute figures to the correct company (e.g., "Company A's D/E ratio is 2.3x vs Company B's 1.1x") | M |
| FR-67 | Chatbot in a comparison session is grounded exclusively in the two selected analyses — it does not speculate beyond the extracted data | M |
| FR-68 | System degrades gracefully when a metric is available for one company but not the other: chatbot acknowledges the gap rather than guessing | M |
| FR-69 | Conversation history persists across all turns within a comparison session | M |
| FR-70 | Comparison session is accessible via a unique URL (sessionId) so the user can return to it | S |
| FR-71 | From a freshly completed analysis, user can immediately initiate a comparison by selecting one prior Library entry — no need to return to the Library first | M |

### 7.11 Job Status & UI

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-50 | Processing is asynchronous; UI polls job status and shows live stage updates | M |
| FR-51 | User can navigate away and return to an in-progress or completed job via the Job ID URL | S |
| FR-52 | UI shows per-statement confidence scores with clear visual treatment for low-confidence extractions | M |
| FR-53 | Low-confidence fields are highlighted with a "Verify manually" indicator | S |
| FR-54 | UI is responsive and works on desktop browsers (Chrome, Safari, Firefox) | M |

---

## 8. Non-Functional Requirements

### Performance

| ID | Requirement |
|----|-------------|
| NFR-01 | End-to-end analysis pipeline (upload to complete) completes within 5 minutes for a single-document submission under normal load |
| NFR-02 | API endpoints respond within 200ms for all non-processing requests (status polling, chatbot, download) |
| NFR-03 | UI renders the analysis dashboard within 2 seconds of job completion |

### Reliability

| ID | Requirement |
|----|-------------|
| NFR-04 | Failed pipeline jobs are retried automatically up to 3 times with exponential backoff |
| NFR-05 | Job state and all analysis outputs persist across backend restarts (stored in MySQL, not in-memory) |
| NFR-06 | A `mockExtraction` mode exists for demo reliability — returns fixture data without calling Claude API |
| NFR-06b | Analysis Library loads within 1 second for up to 50 stored analyses |
| NFR-06c | Comparison chat context construction (building the structured prompt from two analyses) completes within 2 seconds |

### Security

| ID | Requirement |
|----|-------------|
| NFR-07 | API keys and database credentials are never in source code — managed via GitHub Secrets and injected as pod env vars |
| NFR-08 | Uploaded files are validated for MIME type and size before processing |
| NFR-09 | File uploads are stored with UUID filenames to prevent path traversal |
| NFR-10 | SQL injection is prevented via Prisma parameterized queries only |
| NFR-11 | Rate limiting applied to the upload endpoint |

### Observability

| ID | Requirement |
|----|-------------|
| NFR-12 | Every HTTP request is logged with a unique `requestId`, method, path, status code, and duration |
| NFR-13 | Every pipeline stage transition is logged with jobId, stage name, and duration |
| NFR-14 | All LLM API calls log model, token count (prompt + completion), and latency |
| NFR-15 | A `/health` endpoint returns database and queue connectivity status |

### Maintainability

| ID | Requirement |
|----|-------------|
| NFR-16 | Backend is written in TypeScript with strict mode enabled |
| NFR-17 | Each pipeline stage is implemented as an independent, testable module |
| NFR-18 | Configuration (LLM model names, retry counts, confidence thresholds) is centralised in a config file — not scattered in business logic |

---

## 9. Success Metrics

### Hackathon Demo Success

| Metric | Target |
|--------|--------|
| End-to-end pipeline completes on a real annual report | Yes, demonstrated live |
| Commentary quality | Passes a side-by-side review against a human note; no hallucinated figures |
| .docx report quality | Opens cleanly, professionally formatted, judge-shareable |
| Chatbot accuracy (single) | Correctly answers 3 targeted test questions with figure citations |
| Analysis Library | Past analyses render; re-entry into single-company chat works |
| Comparison chat | Correctly answers 2 cross-company questions without attributing figures to the wrong company |
| Confidence scoring | Surfaced clearly in UI; low-confidence fields visually distinct |
| Processing time | < 5 minutes for a single annual report |

### Post-MVP Product Success

| Metric | Target |
|--------|--------|
| Time-to-analysis | < 10 minutes per annual report |
| Extraction accuracy | ≥ 95% field accuracy on a benchmark set of 20 diverse annual reports |
| Commentary NPS | Rated "useful" or "very useful" by ≥ 80% of analyst testers |
| Chatbot grounding | ≤ 5% hallucination rate on numeric questions |
| Report adoption | ≥ 70% of users download the .docx report |

---

## 10. Constraints

### Technical Constraints

| Constraint | Detail |
|------------|--------|
| Cloud infra | AWS ap-south-1; EKS (in-hack-eks-01); RDS MySQL 8.0; ElastiCache Valkey 8.1 |
| Service naming | All deployable services must be in `service-<name>/` folders |
| CI/CD | Push to `stage` branch; do not edit `.github/workflows/deploy.yml` |
| AI provider | Claude API (CLAUDE_API_KEY); Gemini available as backup |
| Backend language | Node.js (TypeScript) |
| Frontend framework | Next.js (aligns with hackathon-provided Dockerfile) |
| Word generation | Pure JS library (no LibreOffice or system dependencies) |

### Timeline Constraints

| Artifact | Deadline |
|----------|----------|
| PRD | 9 Apr 2026, 5:00 PM IST |
| LLD | 10 Apr 2026, 12:00 AM IST |
| Code | 13 Apr 2026, 12:00 AM IST |

### Scope Constraints

- No user authentication in MVP
- English-language annual reports only
- PDF format primary (structured JSON is stretch goal)

---

## 11. Risks and Mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|------------|
| R1 | PDF layout diversity causes extraction failures | High | High | Two-pass extraction (local + AI gap-fill); confidence score flags unreliable fields; demo uses tested documents |
| R2 | LLM hallucination on financial figures | Medium | High | Commentary is generated from structured extracted data, not raw PDF text; validation pass catches numeric inconsistencies |
| R3 | Claude API latency causes pipeline to exceed demo time budget | Medium | Medium | Async pipeline with polling; mock mode for demo fallback; use Haiku for low-stakes steps |
| R4 | Claude API quota exhaustion during live demo | Low | High | Pre-cache demo results; mock mode as fallback |
| R5 | Word document formatting breaks on specific report layouts | Medium | Medium | Standardised template structure in `docx`; tested before demo |
| R6 | MySQL or Valkey unreachable in EKS environment | Low | High | Health endpoint catches this; fallback to in-memory queue for demo if needed |
| R7 | Complex multi-column financial tables unreadable by local parser | High | Medium | AI gap-fill specifically handles this; confidence score makes it transparent |
| R8 | Demo environment cold-start latency | Medium | Low | Pre-warm the pipeline with a dummy job before the demo starts |
| R9 | Comparison chat context exceeds LLM context window when both analyses are large | Medium | High | Context is a condensed structured representation (key metrics + ratio table + one-sentence commentary summaries), not full raw text; full text available for retrieval if needed. Claude Sonnet 4.6 supports 200K token context — this is a practical safeguard, not a hard limit. |
| R10 | Chatbot attributes figures to the wrong company in a comparison session | Medium | High | System prompt explicitly labels all figures with the company name; output parsing validates no cross-contamination; demo uses clearly distinct companies |
| R11 | Library grows stale or slow with many entries | Low | Low | Pagination added if >20 entries; MySQL indexed by createdAt. Not a hackathon-scale concern. |

---

## 12. MVP Scope for Hackathon

The MVP must demonstrate the full end-to-end value proposition convincingly. It need not be production-hardened in every dimension, but it must be reliable enough for a live demo.

### Must be real (not mocked) for a convincing demo

- PDF upload and job creation
- Local extraction pass (even if partial)
- Claude API commentary generation (at least the executive summary, revenue, and profitability sections)
- .docx report download
- Single-company chatbot with ≥ 3 demonstrable Q&A exchanges
- Analysis Library showing at least 2 pre-loaded completed analyses
- Cross-document comparison chat demonstrating ≥ 2 comparison questions across 2 companies

### Can be simplified or stubbed without hurting demo quality

- Multi-document merge logic (demo with single document per company)
- All 7 commentary sections fully generated (can pre-generate or cache for demo speed)
- Balance sheet and cash flow extraction (can show IS extraction as the primary demo)
- Confidence scoring UI (can display static confidence values on a tested document)
- Validation logic (can show validation pass on a known-good document)
- Library search/filter (can be present but not heavily tested)
- Red-flag alerts (can be shown on a pre-tested document where flags are known)
- Source citations (can show page numbers statically on a tested document)
- Comps table (nice-to-have in demo, not critical for core value prop)

### Must not be skipped (pipeline integrity)

- Async job queue with status polling (synchronous processing would block the UI unacceptably)
- Structured data model (all outputs in DB, not in-memory — required for Library and comparison)
- LLM prompt design grounded in extracted data (not raw PDF prompting)
- Comparison context construction: structured prompt with both companies' data clearly labeled
- No cross-company data leakage in comparison sessions (must be verified in pre-demo QA)

---

## 13. Post-MVP Roadmap

### Phase 2: Analyst Productivity Suite (1–2 months post-hackathon)

- User authentication and per-user Analysis Library (analyses are private by default)
- Editable commentary (analyst can annotate AI output inline)
- Export to Excel with financial model template
- Auto-detection of filing type (10-K, 20-F, integrated report)
- Comparison across up to 5 companies simultaneously (RAG-backed context to manage scale)
- Saved comparison sessions with shareable links
- XBRL ingestion for SEC-filed companies (near-perfect extraction accuracy)
- Full source-linking: every number hyperlinked to document page
- Red-flag / outlier detection with analyst alert notifications
- Comps table generation from Library
- Custom KPI extraction (ARR, NRR, GMV, subscribers)

### Phase 3: Coverage Intelligence (3–6 months)

- Batch processing: upload multiple companies, generate analyses in parallel
- Sector benchmarking: compare a company's metrics against sector medians from the Library
- Trend alerting: re-analyse on new filing, surface delta vs prior year's analysis
- Scheduled ingestion from SEC EDGAR by ticker — no manual upload required
- Earnings call transcript ingestion enriching the commentary with management tone and guidance
- Actuals vs. consensus estimates comparison (requires external consensus data source integration)
- RAG pipeline: embed all Library analyses into a vector store, enabling semantic search and N-way comparison
- Multi-model AI routing: different pipeline stages routed to the best-suited model (e.g., Haiku for extraction, Sonnet for commentary)

### Phase 4: Platform & API (6–12 months)

- REST/GraphQL API for programmatic access
- Webhook notifications on completed analysis
- White-label report branding for research firms
- Fine-tuned commentary model on institutional research note corpus
- Investment rating framework (Buy / Hold / Sell with stated assumptions)

### Phase 5: Collaborative Research (12+ months)

- Team workspaces with shared analysis libraries
- Analyst annotation layer over AI commentary
- Version history for analyses with diff view
- Integration: Bloomberg, FactSet, Notion, Confluence export

---

*Document maintained by the FinAnalyse team. Next artifact: LLD (docs/LLD.md), due 10 Apr 2026, 12:00 AM IST.*
