# Product Requirements Document (PRD)
## Pascal AI — Financial Model Updates Agent

**Product:** Financial Model Updates Agent  
**Product Area:** Core Research Automation Suite  
**Owner:** Product (Vibhav Viswanathan, CEO)  
**Engineering Lead:** Mithun Madhusudan, Chief AI Officer  
**Status:** Live (Iterating)  
**Last Updated:** April 2026  
**Confidentiality:** Internal

---

## 1. Executive Summary

The Financial Model Updates Agent is a core workflow within the Pascal AI platform that automatically extracts financial data from public filings, earnings transcripts, presentations, and internal documents — then maps and refreshes the fund's existing financial models in minutes rather than hours. Every output is source-linked and auditable via Pascal's proprietary Knowledge Graph.

This agent is a foundational pillar of Pascal's long-term vision: building a fully autonomous investment research platform that reasons like an investor.

---

## 2. Problem Statement

### 2.1 Current State (The Pain)

Investment analysts spend a disproportionate amount of time on low-value, repetitive data work rather than high-value judgment and decision-making.

**During earnings season (peak pain):**
- An analyst covering 20–30 companies receives hundreds of pages of filings, transcripts, and presentations within a 3-week window
- For each company, the analyst must manually: locate the filing → read 50–200 pages → find the relevant numbers → cross-reference with prior periods → open their Excel model → update actuals → adjust formulas → compare estimates vs. actuals → recalibrate forward estimates → document changes
- This takes **2–5 hours per company, per quarter**
- At 25 companies, that's 50–125 hours of model maintenance per quarter — roughly 3+ weeks of an analyst's time consumed by data entry
- During this crunch, mistakes increase (wrong cells, transposed numbers, missed restatements) and insights are delayed

**Outside earnings season:**
- Ongoing model maintenance for ad-hoc events (M&A, guidance revisions, management changes, macro shifts)
- PE diligence requires building models from scratch using messy data room documents
- Portfolio monitoring models go stale between quarterly updates, leaving CIOs with lagging views

**Quantified impact:**
- Deloitte estimates AI can save ~45.5 working days per analyst annually
- 5–10% of AUM is lost firm-wide from missed insights due to time on redundant tasks
- Manual model errors have led to documented cases of significant investment losses across the industry

### 2.2 Why Existing Solutions Fall Short

| Solution | Gap |
|----------|-----|
| **Bloomberg / FactSet / Capital IQ** | Provide raw data but not model-aware. Analyst must still manually plug numbers into their model. No understanding of the fund's specific model structure or process. |
| **Generic AI (ChatGPT, etc.)** | No native financial data connectors, no source-linking, no auditability, no model structure awareness, insufficient security for institutional use. |
| **Daloopa / Modelspark** | Automate data extraction and deliver Excel-ready data, but operate as a data layer only — no institutional learning, no integration with broader research workflows (memos, comps, monitoring). |
| **In-house tools** | Large quant funds build proprietary systems, but these require significant engineering investment ($1M+), ongoing maintenance, and are not accessible to mid-market funds ($300M–$5B AUM). |

### 2.3 Opportunity

The financial intelligence tools market is ~$40B. There are 35,000+ potential customers across buy-side and sell-side globally. A typical $300M–$500M PE firm already pays for 3–5 financial platforms. These tools are mission-critical — if they improve operational efficiency or alpha generation, willingness to pay is high.

---

## 3. Target Users & Personas

### Primary Persona: The Buy-Side Equity Analyst

**Name:** "Rohan" — Senior Equity Research Analyst  
**Firm:** $2B long/short equity hedge fund, 15 investment professionals  
**Coverage:** 25 companies across US technology sector  
**Tools today:** Bloomberg Terminal, FactSet, Excel (custom models), internal SharePoint for research notes  

**Day-in-the-life pain:**
- Spends 60–70% of time on data collection and model maintenance
- During Q3 earnings season, works 14-hour days just to keep models current
- Has missed trade signals because models weren't updated fast enough
- Dreads segment reclassifications and restatements — they break his model formulas
- Wishes he could spend more time on qualitative judgment (management quality, competitive dynamics) rather than plugging numbers

**What success looks like:** Rohan's models are updated within 30 minutes of a filing drop. He reviews AI-populated actuals, validates against his expectations, adjusts forward assumptions based on management tone, and writes his investment thesis — all before the market opens the next morning.

---

### Secondary Persona: The PE Associate

**Name:** "Sarah" — Associate at a $2B PE fund  
**Role:** Due diligence and portfolio monitoring  
**Tools today:** Excel, Capital IQ, data room platforms (Intralinks, Datasite)  

**Day-in-the-life pain:**
- Receives 500+ documents in a data room for a potential acquisition
- Must build an LBO model from scratch using unstructured financials (often PDFs of management accounts with inconsistent formatting)
- Spends 2 weeks just extracting and normalizing data before modelling begins
- Portfolio company reporting is inconsistent — monthly packs arrive in different formats from different companies

**What success looks like:** Sarah uploads data room documents into Pascal. Within hours, the AI has extracted all financials, normalized them, flagged inconsistencies, and populated a draft model. She spends her time on assumption validation and thesis building, not data entry.

---

### Tertiary Persona: The CIO / Portfolio Manager

**Name:** "James" — CIO at a $5B multi-strategy asset manager  
**Role:** Portfolio construction, risk oversight, investment committee chair  

**Pain:** Relies on analysts to manually update portfolio exposure views. By the time models are refreshed after earnings, the data is already 2–3 weeks old. Lacks a real-time, forward-looking view of portfolio risk and performance.

**What success looks like:** James has a continuously refreshed dashboard showing portfolio-level exposure, performance attribution, and risk metrics — powered by automatically updated models across the entire coverage universe.

---

## 4. Product Goals & Success Metrics

### 4.1 Goals

| Priority | Goal |
|----------|------|
| **P0** | Reduce time-to-model-update from hours to minutes for public equity filings (10-K, 10-Q, earnings transcripts) |
| **P0** | Ensure 100% source-linking — every extracted data point must link to its origin document and location |
| **P0** | Adapt to each client's existing model structure — no forced templates |
| **P1** | Support cross-sectional analysis (comps, benchmarking) across a client's coverage universe |
| **P1** | Feed updated model outputs into downstream Pascal workflows (IC memos, portfolio monitoring, datasheets) |
| **P2** | Support PE data room ingestion and model building from unstructured private company financials |
| **P2** | Enable CIO-level portfolio monitoring with continuously refreshed model data |

### 4.2 Success Metrics (KPIs)

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Time to model update** | <15 min per company (from filing drop to updated model) | Platform telemetry |
| **Extraction accuracy** | >97% accuracy on key financial line items (revenue, EBITDA, EPS, segment data) | Quarterly audit vs. manually verified actuals |
| **Source-link coverage** | 100% of extracted data points have source links | Automated QA check |
| **User adoption** | >80% of licensed analysts use the agent at least 1x/week | Product analytics |
| **Model coverage** | Support for 16,000+ public companies across 27 markets | Data coverage audit |
| **Client NPS** | >50 NPS among users of the financial modelling agent | Quarterly survey |
| **Revenue impact** | Financial modelling agent cited as top-3 reason for purchase in >60% of deals | Sales CRM data |
| **Error rate** | <0.5% critical errors (numbers that would materially change an investment decision) | Client-reported issues + internal QA |

---

## 5. Functional Requirements

### 5.1 Data Ingestion

| ID | Requirement | Priority | Acceptance Criteria |
|----|-------------|----------|---------------------|
| FIN-001 | Ingest SEC filings (10-K, 10-Q, 8-K, 20-F) in XBRL and PDF formats | P0 | System parses both XBRL-tagged data and unstructured PDF text/tables within 60 seconds of filing availability |
| FIN-002 | Ingest earnings call transcripts | P0 | Full transcript parsed, speaker-attributed, with quantitative figures extracted from spoken content |
| FIN-003 | Ingest investor presentations and slide decks (PDF, PPTX) | P0 | Tables, charts, waterfall diagrams, and embedded visuals are parsed and data extracted |
| FIN-004 | Ingest press releases and 8-K filings for ad-hoc updates | P1 | Key metrics (guidance, one-time items, M&A terms) extracted within 5 minutes of publication |
| FIN-005 | Ingest internal fund documents (prior memos, research notes, existing models) | P1 | System indexes and cross-references internal documents with external data |
| FIN-006 | Ingest PE data room documents (management accounts, CIMs, financial packs) | P2 | Handles inconsistent formatting, non-standard accounting, and scanned PDFs |
| FIN-007 | Native connector with Quartr for earnings data | P0 | Transcripts and audio data flow automatically without manual upload |
| FIN-008 | Support for international filings (non-SEC: UK Companies House, SEDAR, EDINET, etc.) | P2 | Coverage across 27 markets as advertised |

### 5.2 KPI Extraction & Intelligence

| ID | Requirement | Priority | Acceptance Criteria |
|----|-------------|----------|---------------------|
| FIN-010 | Extract standard financial line items (revenue, COGS, gross profit, OpEx, EBITDA, net income, EPS, FCF, balance sheet items, cash flow items) | P0 | >97% accuracy across all standard GAAP/IFRS line items, validated against FactSet/Bloomberg actuals |
| FIN-011 | Extract segment-level data (revenue by segment, margin by segment, geographic breakdowns) | P0 | Correctly identifies and maps segment structure, even when companies change segment definitions |
| FIN-012 | Extract company-specific KPIs (subscribers, ARR, GMV, DAU/MAU, same-store sales, NRR, etc.) | P0 | User can define custom KPIs; system learns which KPIs matter per company over time |
| FIN-013 | Extract management guidance (revenue range, margin targets, capex plans) | P0 | Captures low/mid/high guidance ranges, distinguishes between reiterated vs. revised guidance |
| FIN-014 | Red-flag / outlier detection | P1 | Automatically flags: numbers deviating >10% from prior period or consensus, restatements, segment reclassifications, unusual one-time items, auditor changes |
| FIN-015 | Actuals vs. estimates comparison | P0 | For every extracted actual, show: prior estimate, consensus estimate, beat/miss magnitude, and percentage deviation |
| FIN-016 | Source-linking for every data point | P0 | Every extracted number links to: document name, page number, paragraph/table, and highlighted text. One click takes the user to the exact source. |
| FIN-017 | Confidence scoring | P1 | Each extracted value has a confidence score (high/medium/low). Values below threshold are flagged for human review. |

### 5.3 Model Mapping & Refresh

| ID | Requirement | Priority | Acceptance Criteria |
|----|-------------|----------|---------------------|
| FIN-020 | Learn the client's existing model structure | P0 | On first use, system analyzes the client's model template and maps its structure (row labels, column layout, formula logic, sheet organization). No manual mapping required after initial calibration. |
| FIN-021 | Map extracted data to correct model line items | P0 | Revenue maps to the revenue row, segment data maps to the correct segment tab, etc. — even when document labels don't exactly match model labels (e.g., "Net Sales" in filing → "Revenue" in model) |
| FIN-022 | Populate actuals into the correct time period columns | P0 | Q3 FY2025 actuals go into the Q3 FY2025 column, not Q2 or Q4. Handles fiscal year mismatches (e.g., company FY ends in June) |
| FIN-023 | Preserve existing model formulas and custom calculations | P0 | The agent updates input cells only; all calculated cells (margins, ratios, valuation metrics) recalculate automatically based on the analyst's existing formulas. No formulas are overwritten. |
| FIN-024 | Handle segment reclassifications | P1 | When a company changes segment reporting, system alerts the analyst, proposes a mapping, and restates historical data if possible |
| FIN-025 | Handle restatements and corrections | P1 | System identifies restated figures, flags them, and updates affected historical periods in the model |
| FIN-026 | Batch model refresh | P0 | Analyst can trigger model updates for entire coverage universe (e.g., "Update all 25 models for Q3 earnings") in a single action |
| FIN-027 | Incremental updates | P1 | For ad-hoc events (guidance revision, M&A announcement), update only the affected parts of the model without re-running the full refresh |

### 5.4 Comparative Analysis

| ID | Requirement | Priority | Acceptance Criteria |
|----|-------------|----------|---------------------|
| FIN-030 | Automated comp table generation | P1 | Given a peer set, produce a standardized comp table with key metrics (EV/EBITDA, P/E, revenue growth, margins) refreshed with latest data |
| FIN-031 | Benchmarking against peers | P1 | For any company, show how its key metrics compare to peer median/average, sector averages, and historical ranges |
| FIN-032 | Cross-sectional earnings analysis | P1 | After earnings season, synthesize: which companies in the universe beat/missed, sector-level trends, common themes in management commentary |
| FIN-033 | Precedent transaction analysis (for IB use case) | P2 | Given a target company profile, identify and compile relevant precedent transactions with key deal metrics |

### 5.5 Output & Integration

| ID | Requirement | Priority | Acceptance Criteria |
|----|-------------|----------|---------------------|
| FIN-040 | Export updated model as structured data (JSON/CSV) | P0 | Data available via API for integration into client's own systems |
| FIN-041 | Generate Pascal Datasheets | P0 | Auto-generate visual datasheet with: financials, key drivers, forecast vs. actuals, benchmarks, trends, risks — all source-linked |
| FIN-042 | Feed into IC Memo Agent | P1 | Model outputs (valuation, key metrics, estimate changes) automatically flow into memo generation workflow |
| FIN-043 | Feed into Portfolio Monitoring Agent | P1 | Updated model data refreshes portfolio-level dashboards (exposure, performance attribution, risk) |
| FIN-044 | Query interface integration | P0 | User can ask natural-language questions about any model: "What was AAPL's gross margin last quarter vs. my estimate?" and get cited answers |
| FIN-045 | Excel/spreadsheet export | P1 | Analysts can download updated data in Excel-compatible format that can be pasted or linked into their existing workbooks |

---

## 6. Non-Functional Requirements

### 6.1 Performance

| Requirement | Target |
|-------------|--------|
| Time from filing availability to model-ready output | <15 minutes for standard 10-Q |
| Batch refresh (25 companies) | <2 hours |
| Query response time | <10 seconds for standard model queries |
| System uptime | 99.9% (critical during earnings season) |
| Concurrent users per tenant | Support 50+ simultaneous users |

### 6.2 Security & Compliance

| Requirement | Details |
|-------------|---------|
| Deployment model | Single-tenant dedicated instances; on-premise option available |
| Data isolation | Complete isolation between client tenants — no data sharing or cross-contamination |
| Encryption | AES-256 at rest; TLS 1.3 in transit; encrypted internal protocols |
| Access control | Role-based permissions (admin, analyst, read-only, compliance) |
| Audit trail | Complete log of every data extraction, model update, and user action via Knowledge Graph |
| Data training policy | Zero — Pascal never trains or fine-tunes models on client data |
| Infrastructure | Azure and AWS with hardened hardware and network segmentation |
| Compliance certifications | SOC 2 Type II (target), regular third-party penetration testing |
| Data retention | Client-configurable retention policies; right to deletion |

### 6.3 Scalability

| Requirement | Target |
|-------------|--------|
| Company coverage | 16,000+ public companies across 27 markets at launch |
| Document volume | Handle 10,000+ documents per client per quarter |
| Model complexity | Support models with 50+ tabs, 10,000+ rows, custom macros |
| Geographic expansion | Support non-English filings (Japanese, Korean, German, etc.) in P2 |

---

## 7. Knowledge Graph Requirements

The Knowledge Graph is the foundational data layer that enables auditability and institutional learning.

| Requirement | Details |
|-------------|---------|
| **Entity resolution** | Map companies across different identifiers (ticker, CIK, ISIN, LEI, internal fund codes) |
| **Temporal modeling** | Store all data with time dimensions — historical actuals, estimate vintages, guidance revisions |
| **Lineage tracking** | Every data point traces back to: source document → extraction method → confidence score → model location → user who reviewed |
| **Institutional memory** | Store fund-specific annotations, prior investment theses, analyst notes, and historical model assumptions. Make these accessible to the AI for contextual reasoning. |
| **Relationship mapping** | Model relationships between companies (subsidiaries, competitors, suppliers, customers) for contextual analysis |
| **Versioning** | Full version history of every model state — ability to diff any two versions and see what changed and why |

---

## 8. User Stories

### Epic 1: Quarterly Model Refresh (P0)

**US-001:** As an equity analyst, I want to trigger a model update for a specific company after its quarterly filing is released, so that my model reflects the latest actuals without manual data entry.

**US-002:** As an equity analyst, I want to see actuals vs. my prior estimates side-by-side with beat/miss indicators, so that I can quickly assess whether the quarter was better or worse than expected.

**US-003:** As an equity analyst, I want every updated number to have a clickable source link, so that I can verify any figure by going directly to the original document.

**US-004:** As an equity analyst, I want the system to alert me when a company has changed its segment structure, so that I can decide how to adjust my model rather than discovering broken formulas later.

**US-005:** As an equity analyst, I want to batch-update all 25 models in my coverage universe after earnings season, so that I don't spend 3 weeks on data entry.

### Epic 2: Custom KPI Tracking (P0)

**US-010:** As an analyst covering SaaS companies, I want to define custom KPIs (ARR, NRR, logo count, expansion rate) and have Pascal extract them from filings and calls, so that my model captures metrics that Bloomberg doesn't track.

**US-011:** As an analyst, I want Pascal to learn over time which KPIs I track for each company, so that I don't have to re-specify them every quarter.

### Epic 3: Red-Flag Detection (P1)

**US-020:** As an analyst, I want to be automatically alerted when a company restates prior-period financials, so that I can investigate before it impacts my model.

**US-021:** As an analyst, I want to see outlier flags when any metric deviates significantly from the historical trend or consensus, so that I can prioritize investigating the most important changes first.

**US-022:** As a compliance officer, I want a complete audit trail of every model change including the source data and extraction confidence, so that I can demonstrate to regulators that our investment process is rigorous.

### Epic 4: PE Data Room Analysis (P2)

**US-030:** As a PE associate, I want to upload a data room folder and have Pascal extract financials from management accounts, normalize them, and populate a draft model, so that I can cut diligence time from 2 weeks to 2 days.

**US-031:** As a PE associate, I want Pascal to flag data inconsistencies across data room documents (e.g., revenue in the CIM doesn't match the management accounts), so that I can raise these in diligence calls.

### Epic 5: CIO Portfolio View (P2)

**US-040:** As a CIO, I want a continuously updated portfolio dashboard that reflects the latest model data across all holdings, so that I have a real-time view of exposures and performance without waiting for quarterly analyst updates.

---

## 9. Scope & Phasing

### Phase 1 (MVP — Shipped)
- Core extraction engine for US public equity filings (10-K, 10-Q, transcripts)
- Standard financial line item extraction + segment data
- Model structure learning and mapping
- Source-linking and Knowledge Graph auditability
- Single-company and batch model refresh
- Datasheet generation
- Query interface for model data

### Phase 2 (Current Iteration)
- Custom KPI extraction and learning
- Red-flag / outlier detection
- Actuals vs. estimates comparison
- Comp table automation
- Cross-sectional earnings analysis
- Integration with IC Memo Agent and Portfolio Monitoring Agent
- Confidence scoring on extractions
- International filing support (expanding beyond SEC)

### Phase 3 (Roadmap)
- PE data room ingestion and model building
- Precedent transaction analysis
- CIO portfolio monitoring dashboard
- Non-English document support
- Advanced model manipulation (formula-aware updates, scenario modelling)
- Excel add-in / direct Excel integration
- Autonomous forward estimate recalibration (AI adjusts forecasts based on new data + management tone)

---

## 10. Out of Scope

The following are explicitly **not** part of this product's scope:

- **Trade execution** — Pascal does not place trades or connect to OMS/EMS systems
- **Quantitative / factor models** — This agent focuses on fundamental financial models, not statistical or factor-based approaches
- **Accounting / audit** — Pascal extracts and maps data but does not perform accounting reconciliation or audit sign-off
- **Model building from scratch for public companies** — The agent updates existing models; initial model creation is a separate (future) workflow
- **Real-time market data** — Stock prices, trading volumes, and intraday data are out of scope; Pascal focuses on fundamental financial data from filings and documents

---

## 11. Dependencies & Integrations

| Dependency | Type | Details |
|------------|------|---------|
| SEC EDGAR / Filing APIs | External | Real-time access to newly filed documents |
| Quartr | Partner | Earnings transcript and audio data |
| Pascal Knowledge Graph | Internal | Core data layer for auditability, lineage, and institutional memory |
| Pascal Query Engine | Internal | Natural-language querying of model data |
| Pascal IC Memo Agent | Internal | Downstream consumer of model outputs |
| Pascal Portfolio Monitoring Agent | Internal | Downstream consumer of model outputs |
| Pascal Datasheet Generator | Internal | Visual output layer for model data |
| Multi-Model LLM Router | Internal | Routes extraction, reasoning, and vision tasks to optimal models |
| Azure / AWS Infrastructure | External | Hosting, compute, security |

---

## 12. Risks & Mitigations

| Risk | Severity | Likelihood | Mitigation |
|------|----------|------------|------------|
| **Extraction error on critical metric** (e.g., revenue off by 10x) | Critical | Medium | Confidence scoring + mandatory human review for low-confidence extractions. Automated validation against consensus data sources. |
| **LLM hallucination** — AI fabricates a number not in the source | Critical | Medium | Source-linking requirement (FIN-016) makes hallucinations immediately detectable. Knowledge Graph ensures no output exists without a source. |
| **Segment reclassification breaks model mapping** | High | High (happens frequently) | Alert system (FIN-024) + proposed remapping + historical restatement capability |
| **Client model too complex for AI to parse** (heavy macros, VBA, circular references) | High | Medium | Graceful degradation — extract and present data even if full model integration isn't possible. Offer structured export for manual paste. |
| **Earnings season load spike** | High | High (predictable) | Auto-scaling infrastructure. Pre-compute document parsing queues. SLA of <15 min applies per company, not aggregate. |
| **Competitor catches up (Daloopa, Bloomberg AI)** | Medium | High | Differentiate on institutional learning, full-platform integration, and agentic autonomy — not just data extraction. |
| **Data source reliability** (EDGAR downtime, Quartr gaps) | Medium | Low | Multiple data source redundancy. Alert users when source data is delayed. |

---

## 13. Open Questions

1. **Excel integration depth** — Should Phase 3 include a native Excel add-in that writes directly into .xlsx files, or is structured data export + API sufficient for V1?
2. **Forward estimate automation** — How much autonomy should the AI have in recalibrating forward estimates? Full auto-adjustment vs. suggested adjustments for analyst approval?
3. **Multi-currency handling** — For international coverage, should the system auto-convert currencies in models, or present in local currency and let the analyst handle FX?
4. **Pricing tier segmentation** — Should financial model updates be a premium feature or included in all subscription tiers?
5. **Human-in-the-loop threshold** — At what confidence score should extractions be auto-populated vs. flagged for human review? (Currently assumed: <90% confidence = flag)

---

## Appendix A: Competitive Positioning

```
                        Data Extraction Only ←————————→ Full Agentic Platform
                        
  Bloomberg/FactSet     ██░░░░░░░░  (raw data, no model awareness)
  Daloopa               █████░░░░░  (extraction + Excel, no workflow integration)  
  Modelspark            ████░░░░░░  (extraction + Excel workbooks)
  Pascal AI             █████████░  (extraction + model learning + institutional memory 
                                     + downstream workflow integration + auditability)
```

## Appendix B: User Workflow — Before vs. After Pascal

**Before (Manual):**
Filing drops → Analyst downloads PDF → Reads 100 pages → Opens Excel → Manually enters 50+ data points → Checks formulas → Compares to estimates → Writes up notes → Sends to PM  
⏱️ **3–5 hours per company**

**After (With Pascal):**
Filing drops → Pascal auto-ingests → AI extracts all metrics → Maps to analyst's model → Flags outliers & misses → Analyst reviews flagged items → Validates → Adjusts forward assumptions → Model ready  
⏱️ **10–15 minutes per company**
