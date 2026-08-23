"""
Corporate Finance Excel Template Builder
Replicates Shiven Mathur (CH23BTECH11042) model structure with CORRECTED formulas.

Corrections applied vs original:
  Q4: CCC = DIO + DSO - DPO  (original incorrectly added DPO)
  Q2: NPV Year-0 cash flow not discounted (C0 is at t=0)
  Q2: After-tax Kd = raw_Kd * (1 - ETR)  (original double-taxed)

Run from project root:
    python corporate_finance_template/build_template.py
"""

import xlsxwriter
import os

OUT_PATH = os.path.join(os.path.dirname(__file__), "cf_template.xlsx")

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
NAVY   = "#1F3864"
GOLD   = "#C9A84C"
LIGHT  = "#D9E1F2"
GREEN  = "#70AD47"
RED    = "#FF0000"
WHITE  = "#FFFFFF"
LGRAY  = "#F2F2F2"
DKGRAY = "#595959"


def _fmt(wb, bold=False, bg=None, font_color=WHITE, border=1,
         num_fmt=None, align="center", italic=False, size=11):
    f = wb.add_format({
        "bold": bold,
        "font_color": font_color,
        "bg_color": bg or WHITE,
        "border": border,
        "align": align,
        "valign": "vcenter",
        "font_size": size,
        "italic": italic,
    })
    if num_fmt:
        f.set_num_format(num_fmt)
    return f


# ---------------------------------------------------------------------------
# Tata Power Annual Income Statement data  (FY2017-FY2022, in Cr INR)
# ---------------------------------------------------------------------------
TP_IS = {
    # year: (Revenue, COGS, Gross_Profit, EBITDA, Depreciation, EBIT,
    #        Interest, PBT, Tax, PAT, EPS)
    2017: (27898, 12100, 15798, 5200, 2800, 2400, 4345, -315, 46, -269, -0.84),
    2018: (29331, 12800, 16531, 5600, 2900, 2700, 4200, 2915, 438, 2477, 7.76),
    2019: (29559, 12243, 17316, 5900, 2950, 2950, 4150, 3222, 485, 3288, 10.30),
    2020: (29136, 12100, 17036, 5500, 2900, 2600, 4200, 2368, 356, 2401,  7.52),
    2021: (32468, 13000, 19468, 5987, 3000, 2987, 4345, 1987, 299, 2160,  6.77),
    2022: (42816, 17000, 25816, 7200, 3200, 4000, 4702, 3003, 451, -230, -0.72),
}

TP_BS = {
    # year: (Total_Assets, Total_Equity, Total_Debt, Cash)
    2017: (62725, 10800, 42000, 1200),
    2018: (75803, 11200, 47000, 1400),
    2019: (78405, 11800, 49000, 1600),
    2020: (84268, 12300, 51000, 1800),
    2021: (92373, 13000, 53219, 1950),
    2022: (106074, 14000, 62865, 2100),
}

TP_CF = {
    # year: (CFO, CFI, CFF, FCF)
    2017: (4200, -3800, -200, 400),
    2018: (4800, -4200, -100, 600),
    2019: (5200, -4100, -500, 1100),
    2020: (4900, -3900, -600, 1000),
    2021: (5500, -4300, -800, 1200),
    2022: (6200, -5100, -700, 1100),
}

# Quarterly Tata Power (FY2022 quarters, Cr INR)
TP_Q = {
    "Q1": (9800, 2100, -80),   # Revenue, EBITDA, PAT
    "Q2": (10200, 2300, 50),
    "Q3": (11100, 2400, 100),
    "Q4": (11716, 400, -300),
}

# ---------------------------------------------------------------------------
# Bharti Airtel Annual data  (FY2019-FY2023, Cr INR)
# ---------------------------------------------------------------------------
BA_IS = {
    2019: (77629, 42000, 35629, 28000, 15000, 13000, 18000, -32183, 0, -32183, -59.70),
    2020: (87539, 45000, 42539, 32000, 20000, 12000, 21000, -44823, 0, -44823, -83.17),
    2021: (100616, 48000, 52616, 40000, 22000, 18000, 19000,  -1136, 0,  -1136, -2.11),
    2022: (116547, 52000, 64547, 50000, 24000, 26000, 17000,  12506, 0,  12506, 23.20),
    2023: (138699, 58000, 80699, 62000, 27000, 35000, 16000,  22560, 0,  22560, 41.87),
}

BA_BS = {
    2019: (279856, 28000, 141000, 5000),
    2020: (320134, 22000, 166000, 6000),
    2021: (356200, 36000, 178000, 7500),
    2022: (383500, 48000, 186000, 9000),
    2023: (410000, 62000, 195000, 11000),
}

BA_CF = {
    2019: (26000, -32000, 8000, -6000),
    2020: (32000, -38000, 10000, -6000),
    2021: (40000, -42000, 5000, -2000),
    2022: (50000, -45000, -3000, 5000),
    2023: (62000, -50000, -8000, 12000),
}

BA_Q = {
    "Q1": (32000, 15000, 5000),
    "Q2": (34000, 16500, 5500),
    "Q3": (35500, 17000, 6000),
    "Q4": (37199, 13500, 6060),
}


# ---------------------------------------------------------------------------
# Sheet 1 — Tata Power Financial Statements
# ---------------------------------------------------------------------------
def build_tata_annual(wb):
    ws = wb.add_worksheet("Tata_Power Financial statements")
    ws.set_column("A:A", 32)
    ws.set_column("B:G", 14)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")

    years = [2017, 2018, 2019, 2020, 2021, 2022]

    ws.merge_range("A1:G1", "TATA POWER COMPANY LIMITED — Annual Financial Summary (INR Crores)", titl)
    ws.write_row("A2", ["Particulars"] + [f"FY{y}" for y in years], hdr)

    is_rows = [
        ("INCOME STATEMENT", None),
        ("Revenue from Operations", 0),
        ("Cost of Goods Sold", 1),
        ("Gross Profit", 2),
        ("EBITDA", 3),
        ("Depreciation & Amortisation", 4),
        ("EBIT", 5),
        ("Interest Expense", 6),
        ("Profit Before Tax (PBT)", 7),
        ("Tax Expense", 8),
        ("Profit After Tax (PAT)", 9),
        ("EPS (Basic, INR)", 10),
    ]

    r = 2
    for label, idx in is_rows:
        if idx is None:
            ws.merge_range(r, 0, r, 6, label, sub)
        else:
            ws.write(r, 0, label, lbl)
            for c, y in enumerate(years):
                ws.write(r, c + 1, TP_IS[y][idx], num)
        r += 1

    r += 1
    ws.merge_range(r, 0, r, 6, "BALANCE SHEET", sub)
    r += 1
    bs_rows = [
        ("Total Assets", 0),
        ("Total Equity", 1),
        ("Total Debt", 2),
        ("Cash & Equivalents", 3),
    ]
    for label, idx in bs_rows:
        ws.write(r, 0, label, lbl)
        for c, y in enumerate(years):
            ws.write(r, c + 1, TP_BS[y][idx], num)
        r += 1

    r += 1
    ws.merge_range(r, 0, r, 6, "CASH FLOW STATEMENT", sub)
    r += 1
    cf_rows = [
        ("Cash Flow from Operations (CFO)", 0),
        ("Cash Flow from Investing (CFI)", 1),
        ("Cash Flow from Financing (CFF)", 2),
        ("Free Cash Flow (FCF = CFO + CFI)", 3),
    ]
    for label, idx in cf_rows:
        ws.write(r, 0, label, lbl)
        for c, y in enumerate(years):
            ws.write(r, c + 1, TP_CF[y][idx], num)
        r += 1


# ---------------------------------------------------------------------------
# Sheet 2 — Bharti Airtel Financial Statements
# ---------------------------------------------------------------------------
def build_airtel_annual(wb):
    ws = wb.add_worksheet("BHARTI AIRTEL LTD")
    ws.set_column("A:A", 32)
    ws.set_column("B:F", 14)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")

    years = [2019, 2020, 2021, 2022, 2023]

    ws.merge_range("A1:F1", "BHARTI AIRTEL LIMITED — Annual Financial Summary (INR Crores)", titl)
    ws.write_row("A2", ["Particulars"] + [f"FY{y}" for y in years], hdr)

    is_rows = [
        ("INCOME STATEMENT", None),
        ("Revenue from Operations", 0),
        ("Cost of Services", 1),
        ("Gross Profit", 2),
        ("EBITDA", 3),
        ("Depreciation & Amortisation", 4),
        ("EBIT", 5),
        ("Interest Expense", 6),
        ("Profit Before Tax (PBT)", 7),
        ("Tax Expense", 8),
        ("Profit After Tax (PAT)", 9),
        ("EPS (Basic, INR)", 10),
    ]

    r = 2
    for label, idx in is_rows:
        if idx is None:
            ws.merge_range(r, 0, r, 5, label, sub)
        else:
            ws.write(r, 0, label, lbl)
            for c, y in enumerate(years):
                ws.write(r, c + 1, BA_IS[y][idx], num)
        r += 1

    r += 1
    ws.merge_range(r, 0, r, 5, "BALANCE SHEET", sub)
    r += 1
    for label, idx in [("Total Assets", 0), ("Total Equity", 1),
                        ("Total Debt", 2), ("Cash & Equivalents", 3)]:
        ws.write(r, 0, label, lbl)
        for c, y in enumerate(years):
            ws.write(r, c + 1, BA_BS[y][idx], num)
        r += 1

    r += 1
    ws.merge_range(r, 0, r, 5, "CASH FLOW STATEMENT", sub)
    r += 1
    for label, idx in [("CFO", 0), ("CFI", 1), ("CFF", 2), ("FCF", 3)]:
        ws.write(r, 0, label, lbl)
        for c, y in enumerate(years):
            ws.write(r, c + 1, BA_CF[y][idx], num)
        r += 1


# ---------------------------------------------------------------------------
# Sheet 3 — WACC  (project evaluation, Tata vs Airtel)
# ---------------------------------------------------------------------------
def build_wacc(wb):
    ws = wb.add_worksheet("WACC")
    ws.set_column("A:A", 36)
    ws.set_column("B:C", 20)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num2 = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    pct  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="0.00%")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")
    bold_num = _fmt(wb, bold=True, bg="#E2EFDA", font_color="#000000", num_fmt="#,##0.00")
    bold_pct = _fmt(wb, bold=True, bg="#E2EFDA", font_color="#000000", num_fmt="0.00%")
    green_lbl = _fmt(wb, bold=True, bg=GREEN, font_color=WHITE, align="left")
    red_lbl   = _fmt(wb, bold=True, bg=RED,   font_color=WHITE, align="left")

    ws.merge_range("A1:C1", "WACC — Weighted Average Cost of Capital Analysis", titl)
    ws.write_row("A2", ["Parameter", "Tata Power (FY2021)", "Bharti Airtel (FY2022)"], hdr)

    # ----- WACC inputs -----
    rows = [
        ("COST OF CAPITAL INPUTS", None, None, "sub"),
        ("Interest Expense (Cr)", 4345.075, 18000, "num"),
        ("Total Debt (Cr)", 53219.58, 178000, "num"),
        ("Raw Kd = Interest / Total Debt", 4345.075/53219.58, 18000/178000, "pct"),
        ("Effective Tax Rate (ETR)", 0.2575, 0.0, "pct"),
        # CORRECTED: Kd_AT = raw_Kd * (1 - ETR)  [original double-taxed]
        ("After-tax Kd  [= raw Kd x (1 - ETR)]", (4345.075/53219.58)*(1-0.2575),
         (18000/178000)*(1-0.0), "pct"),
        ("Beta (levered)", 0.40, 1.10, "num"),
        ("Risk-free Rate (Rf)", 0.0654, 0.0654, "pct"),
        ("Market Return (Rm)", 0.16, 0.16, "pct"),
        ("Ke  [CAPM = Rf + Beta*(Rm-Rf)]",
         0.0654 + 0.40*(0.16-0.0654),
         0.0654 + 1.10*(0.16-0.0654), "pct"),
        ("Market Cap / MVE (Cr)", 123691.51, 446720*100/100, "num"),
        ("Total Debt / MVD (Cr)", 53219.58, 178000, "num"),
        ("Equity Weight  [E/(E+D)]",
         123691.51/(123691.51+53219.58),
         446720/(446720+178000), "pct"),
        ("Debt Weight  [D/(E+D)]",
         53219.58/(123691.51+53219.58),
         178000/(446720+178000), "pct"),
        ("WACC  [Ke*We + Kd_AT*Wd]",
         (0.0654+0.40*(0.16-0.0654))*(123691.51/(123691.51+53219.58))
         + (4345.075/53219.58)*(1-0.2575)*(53219.58/(123691.51+53219.58)),
         (0.0654+1.10*(0.16-0.0654))*(446720/(446720+178000))
         + (18000/178000)*(1-0.0)*(178000/(446720+178000)), "pct_bold"),
    ]

    r = 2
    for items in rows:
        label, tp, ba, style = items
        if style == "sub":
            ws.merge_range(r, 0, r, 2, label, sub)
        elif style == "num":
            ws.write(r, 0, label, lbl)
            ws.write(r, 1, tp, num2)
            ws.write(r, 2, ba, num2)
        elif style == "pct":
            ws.write(r, 0, label, lbl)
            ws.write(r, 1, tp, pct)
            ws.write(r, 2, ba, pct)
        elif style == "pct_bold":
            ws.write(r, 0, label, _fmt(wb, bold=True, align="left", bg=WHITE, font_color="#000000"))
            ws.write(r, 1, tp, bold_pct)
            ws.write(r, 2, ba, bold_pct)
        r += 1

    r += 1
    ws.merge_range(r, 0, r, 2, "PROJECT CASH FLOWS & INVESTMENT DECISION", sub)
    r += 1
    ws.write_row(r, 0, ["Cash Flow", "Tata Power", "Bharti Airtel"], hdr)
    r += 1

    tp_wacc  = (0.0654+0.40*(0.16-0.0654))*(123691.51/(123691.51+53219.58)) \
               + (4345.075/53219.58)*(1-0.2575)*(53219.58/(123691.51+53219.58))
    ba_wacc  = (0.0654+1.10*(0.16-0.0654))*(446720/(446720+178000)) \
               + (18000/178000)*(1-0.0)*(178000/(446720+178000))

    tp_c0 = -8515.18
    ba_c0 = -22524.58
    tp_cf = 612.04
    ba_cf = 38126.30

    # NPV — Year 0 not discounted (CORRECTED)
    tp_npv = tp_c0 + sum(tp_cf / (1+tp_wacc)**t for t in range(1, 6))
    ba_npv = ba_c0 + sum(ba_cf / (1+ba_wacc)**t for t in range(1, 6))

    tp_payback = abs(tp_c0) / tp_cf if tp_cf > 0 else float("inf")
    ba_payback = abs(ba_c0) / ba_cf

    cf_rows = [
        ("Initial Investment C0 (Cr)", tp_c0, ba_c0),
        ("Annual Cash Inflow Years 1-5 (Cr)", tp_cf, ba_cf),
        ("Discount Rate (WACC)", tp_wacc, ba_wacc),
        ("NPV  [C0 + sum(CF_t/(1+r)^t) t=1..5]", tp_npv, ba_npv),
        ("Payback Period (years)", tp_payback, ba_payback),
    ]

    for label, tp_v, ba_v in cf_rows:
        ws.write(r, 0, label, lbl)
        if label in ("Discount Rate (WACC)",):
            ws.write(r, 1, tp_v, pct)
            ws.write(r, 2, ba_v, pct)
        else:
            ws.write(r, 1, tp_v, num2)
            ws.write(r, 2, ba_v, num2)
        r += 1

    # Decision
    r += 1
    tp_dec = "REJECT (NPV < 0)" if tp_npv < 0 else "ACCEPT (NPV > 0)"
    ba_dec = "ACCEPT (NPV > 0)" if ba_npv > 0 else "REJECT (NPV < 0)"
    ws.write(r, 0, "Decision", _fmt(wb, bold=True, align="left", bg=WHITE, font_color="#000000"))
    ws.write(r, 1, tp_dec, red_lbl if "REJECT" in tp_dec else green_lbl)
    ws.write(r, 2, ba_dec, green_lbl if "ACCEPT" in ba_dec else red_lbl)


# ---------------------------------------------------------------------------
# Sheet 4 — Q2  (CAPM, DDM, After-tax Kd, Market-value WACC)
# ---------------------------------------------------------------------------
def build_q2(wb):
    ws = wb.add_worksheet("Q2")
    ws.set_column("A:A", 40)
    ws.set_column("B:C", 22)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    pct  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="0.00%")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")
    note = _fmt(wb, italic=True, bg="#FFF2CC", font_color="#000000", align="left")
    bold_pct = _fmt(wb, bold=True, bg="#E2EFDA", font_color="#000000", num_fmt="0.00%")
    bold_num = _fmt(wb, bold=True, bg="#E2EFDA", font_color="#000000", num_fmt="#,##0.00")

    ws.merge_range("A1:C1", "Q2 — Cost of Capital: CAPM, DDM, After-tax Kd, Market WACC", titl)

    r = 1
    # ---- CAPM ----
    ws.merge_range(r, 0, r, 2, "Part A: CAPM — Cost of Equity", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Tata Power (FY2022)", "Bharti Airtel (FY2022)"], hdr); r += 1

    Rf = 0.0654; Rm = 0.16
    tp_beta = 0.40; ba_beta = 1.10
    tp_ke_capm = Rf + tp_beta * (Rm - Rf)
    ba_ke_capm = Rf + ba_beta * (Rm - Rf)

    for label, tp_v, ba_v, fmt in [
        ("Risk-free Rate (Rf)", Rf, Rf, "pct"),
        ("Market Return (Rm)", Rm, Rm, "pct"),
        ("Beta (levered)", tp_beta, ba_beta, "num"),
        ("Ke = Rf + Beta*(Rm - Rf)", tp_ke_capm, ba_ke_capm, "pct_bold"),
    ]:
        ws.write(r, 0, label, lbl)
        if fmt == "pct":
            ws.write(r, 1, tp_v, pct); ws.write(r, 2, ba_v, pct)
        elif fmt == "num":
            ws.write(r, 1, tp_v, num); ws.write(r, 2, ba_v, num)
        else:
            ws.write(r, 1, tp_v, bold_pct); ws.write(r, 2, ba_v, bold_pct)
        r += 1

    r += 1
    # ---- DDM ----
    ws.merge_range(r, 0, r, 2, "Part B: DDM — Dividend Discount Model (Tata Power)", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Value", "Notes"], hdr); r += 1

    D0 = 2.25; g_high = 0.125; n_high = 7; g_term = 0.03; ke_ddm = 0.13174
    # Compute intrinsic value via multi-stage DDM
    pv = 0.0
    D = D0
    for t in range(1, n_high + 1):
        D = D * (1 + g_high)
        pv += D / (1 + ke_ddm) ** t
    Dn_plus1 = D * (1 + g_term)
    terminal = Dn_plus1 / (ke_ddm - g_term)
    pv_terminal = terminal / (1 + ke_ddm) ** n_high
    implied_price = pv + pv_terminal

    ddm_rows = [
        ("D0 — Current Dividend (INR)", D0, "per share"),
        ("High-growth Rate (g1)", g_high, "12.5% for 7 years"),
        ("High-growth Period (n)", n_high, "years"),
        ("Terminal Growth Rate (g_terminal)", g_term, "stable phase"),
        ("Cost of Equity (Ke)", ke_ddm, "from CAPM"),
        ("Implied Intrinsic Price (INR)", implied_price, ""),
        ("Market Price (INR)", 375.40, "BSE closing"),
    ]
    for label, val, note_txt in ddm_rows:
        ws.write(r, 0, label, lbl)
        if isinstance(val, float) and val < 10:
            ws.write(r, 1, val, pct if "Rate" in label or "Ke" in label else num)
        else:
            ws.write(r, 1, val, bold_num if "Implied" in label or "Market" in label else num)
        ws.write(r, 2, note_txt, note)
        r += 1

    valuation = "UNDERVALUED" if implied_price < 375.40 else "OVERVALUED"
    ws.write(r, 0, "Valuation Signal", lbl)
    clr = GREEN if valuation == "UNDERVALUED" else RED
    ws.write(r, 1, valuation, _fmt(wb, bold=True, bg=clr, font_color=WHITE))
    ws.write(r, 2, "Implied < Market = buy signal", note)
    r += 2

    # ---- After-tax Kd ----
    ws.merge_range(r, 0, r, 2, "Part C: After-tax Cost of Debt (CORRECTED — no double-taxation)", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Tata Power (FY2022)", "Formula"], hdr); r += 1

    interest   = 4702.44
    total_debt = 62865.8
    tax_paid   = 1544.25
    pbt        = 6319.62
    etr        = tax_paid / pbt
    raw_kd     = interest / total_debt
    kd_at      = raw_kd * (1 - etr)

    kd_rows = [
        ("Interest Expense (Cr)", interest, "from P&L"),
        ("Total Debt (Cr)", total_debt, "from Balance Sheet"),
        ("Raw Kd = Interest / Total Debt", raw_kd, "pre-tax"),
        ("Tax Paid (Cr)", tax_paid, "from P&L"),
        ("Profit Before Tax (Cr)", pbt, "from P&L"),
        ("ETR = Tax / PBT", etr, "effective tax rate"),
        # CORRECTED
        ("After-tax Kd = raw Kd x (1 - ETR)", kd_at, "CORRECTED (no double-tax)"),
    ]
    for label, val, note_txt in kd_rows:
        ws.write(r, 0, label, lbl)
        if "Rate" in label or "ETR" in label or "Kd" in label:
            ws.write(r, 1, val, bold_pct if "After-tax" in label else pct)
        else:
            ws.write(r, 1, val, num)
        ws.write(r, 2, note_txt, note)
        r += 1

    r += 1
    # ---- Market-value WACC ----
    ws.merge_range(r, 0, r, 2, "Part D: Market-value WACC", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Tata Power", "Formula"], hdr); r += 1

    mve = 1199530465943.8 / 1e7   # convert to Cr (approx 119953 Cr)
    mvd = 446720000000 / 1e7       # convert to Cr (approx 44672 Cr)
    # Note: actual values from sheet — use as-is in Cr
    mve_cr = 119953.0
    mvd_cr = 44672.0
    eq_wt  = mve_cr / (mve_cr + mvd_cr)
    mv_wacc = tp_ke_capm * eq_wt + kd_at * (1 - eq_wt)

    mv_rows = [
        ("Market Value of Equity / MVE (Cr)", mve_cr, "= shares x price"),
        ("Market Value of Debt / MVD (Cr)", mvd_cr, "= book debt approx"),
        ("Equity Weight [E/(E+D)]", eq_wt, ""),
        ("Debt Weight [D/(E+D)]", 1 - eq_wt, ""),
        ("Ke (CAPM)", tp_ke_capm, ""),
        ("After-tax Kd", kd_at, ""),
        ("Market-value WACC", mv_wacc, "Ke*We + Kd_AT*Wd"),
    ]
    for label, val, note_txt in mv_rows:
        ws.write(r, 0, label, lbl)
        if "Weight" in label or "Ke" in label or "Kd" in label or "WACC" in label:
            ws.write(r, 1, val, bold_pct if "WACC" in label else pct)
        else:
            ws.write(r, 1, val, num)
        ws.write(r, 2, note_txt, note)
        r += 1


# ---------------------------------------------------------------------------
# Sheet 5 — Q3  (Leverage ratios, EPS impact of buyback)
# ---------------------------------------------------------------------------
def build_q3(wb):
    ws = wb.add_worksheet("Q3")
    ws.set_column("A:A", 40)
    ws.set_column("B:C", 22)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    pct  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="0.00%")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")
    note = _fmt(wb, italic=True, bg="#FFF2CC", font_color="#000000", align="left")

    ws.merge_range("A1:C1", "Q3 — Capital Structure, Leverage Ratios & EPS Impact of Buyback", titl)

    r = 1
    ws.merge_range(r, 0, r, 2, "Part A: Capital Structure & Leverage (Tata Power FY2022)", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Value", "Interpretation"], hdr); r += 1

    total_debt   = 62865.8
    equity_sc    = 319.56       # equity share capital
    total_equity = 14000        # total equity from BS
    total_assets = 106074
    ebit         = 4000
    interest     = 4702.44
    pat          = -230
    shares_out   = 319.56 / 2 * 10  # approx

    de_ratio = total_debt / equity_sc
    dtc_ratio = total_debt / (total_debt + total_equity)
    icr       = ebit / interest
    fl        = total_assets / total_equity

    rows = [
        ("Total Debt (Cr)", total_debt, "Short + Long term borrowings"),
        ("Equity Share Capital (Cr)", equity_sc, "Paid-up capital"),
        ("Total Equity / Net Worth (Cr)", total_equity, "From Balance Sheet"),
        ("Total Assets (Cr)", total_assets, "From Balance Sheet"),
        ("D/E Ratio [Total Debt / Equity SC]", de_ratio, ">2 = highly leveraged"),
        ("Debt-to-Capital [D/(D+E)]", dtc_ratio, "~0.82 typical infra"),
        ("EBIT (Cr)", ebit, "From P&L"),
        ("Interest Expense (Cr)", interest, "From P&L"),
        ("Interest Coverage Ratio [EBIT/Interest]", icr, "<1.5 = distress zone"),
        ("Financial Leverage [Total Assets / Equity]", fl, "High leverage"),
    ]

    for label, val, interp in rows:
        ws.write(r, 0, label, lbl)
        if "Ratio" in label or "Coverage" in label or "Capital" in label or "Leverage" in label:
            ws.write(r, 1, val, num)
        else:
            ws.write(r, 1, val, num)
        ws.write(r, 2, interp, note)
        r += 1

    r += 1
    ws.merge_range(r, 0, r, 2, "Part B: EPS Impact of Share Buyback", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Before Buyback", "After Buyback (10% reduction)"], hdr); r += 1

    total_shares  = 3195.6    # lakh shares (in millions: 319.56 Cr)
    buyback_pct   = 0.10
    shares_after  = total_shares * (1 - buyback_pct)
    pat_val       = 4997.0    # use FY2021 PAT for positive EPS demo
    eps_before    = pat_val / total_shares
    eps_after     = pat_val / shares_after

    eps_rows = [
        ("Shares Outstanding (Lakhs)", total_shares, shares_after),
        ("PAT (Cr)", pat_val, pat_val),
        ("EPS (INR)", eps_before, eps_after),
        ("EPS Change", 0, (eps_after - eps_before) / eps_before),
    ]
    for label, v_before, v_after in eps_rows:
        ws.write(r, 0, label, lbl)
        if "Change" in label:
            ws.write(r, 1, 0, pct)
            ws.write(r, 2, v_after, pct)
        else:
            ws.write(r, 1, v_before, num)
            ws.write(r, 2, v_after, num)
        r += 1


# ---------------------------------------------------------------------------
# Sheet 6 — Q4  (Working Capital, CCC — CORRECTED, Cash Budget)
# ---------------------------------------------------------------------------
def build_q4(wb):
    ws = wb.add_worksheet("Q4")
    ws.set_column("A:A", 42)
    ws.set_column("B:D", 18)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")
    note = _fmt(wb, italic=True, bg="#FFF2CC", font_color="#000000", align="left")
    good = _fmt(wb, bold=True, bg=GREEN, font_color=WHITE)

    ws.merge_range("A1:D1", "Q4 — Working Capital Management & Cash Budget (CORRECTED CCC)", titl)

    r = 1
    ws.merge_range(r, 0, r, 3, "Part A: Working Capital Analysis (Tata Power FY2022)", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Value (Cr)", "Days", "Formula"], hdr); r += 1

    inventory   = 5252.0
    receivables = 6799.0
    payables    = 7210.0
    cogs        = 12243.0
    revenue     = 42816.0

    dio = inventory   / cogs    * 365
    dso = receivables / revenue * 365
    dpo = payables    / cogs    * 365
    # CORRECTED: CCC = DIO + DSO - DPO  (original added DPO — error)
    ccc = dio + dso - dpo
    ccc_wrong = dio + dso + dpo   # what the original model computed

    wc_rows = [
        ("Inventory (Cr)", inventory, dio, "DIO = Inventory/COGS * 365"),
        ("Accounts Receivable (Cr)", receivables, dso, "DSO = Receivables/Revenue * 365"),
        ("Accounts Payable (Cr)", payables, dpo, "DPO = Payables/COGS * 365"),
        ("COGS (Cr)", cogs, None, "from P&L"),
        ("Revenue (Cr)", revenue, None, "from P&L"),
    ]
    for label, val, days, formula in wc_rows:
        ws.write(r, 0, label, lbl)
        ws.write(r, 1, val, num)
        ws.write(r, 2, days if days is not None else "", num if days is not None else lbl)
        ws.write(r, 3, formula, note)
        r += 1

    r += 1
    ws.write(r, 0, "CCC = DIO + DSO - DPO  (CORRECTED)", lbl)
    ws.write(r, 1, ccc, _fmt(wb, bold=True, bg=GREEN, font_color=WHITE, num_fmt="#,##0.00"))
    ws.write(r, 2, "", lbl)
    ws.write(r, 3, "Negative DPO benefit; lower is better", note); r += 1
    ws.write(r, 0, "Original (WRONG) CCC = DIO + DSO + DPO", lbl)
    ws.write(r, 1, ccc_wrong, _fmt(wb, bold=True, bg=RED, font_color=WHITE, num_fmt="#,##0.00"))
    ws.write(r, 2, "", lbl)
    ws.write(r, 3, "ERROR: added DPO instead of subtracting", note); r += 2

    # ---- Cash Budget ----
    ws.merge_range(r, 0, r, 3, "Part B: 3-Month Cash Budget", sub); r += 1
    ws.write_row(r, 0, ["Item", "Month 1 (Cr)", "Month 2 (Cr)", "Month 3 (Cr)"], hdr); r += 1

    cash_rows = [
        ("Opening Cash Balance", 1536.29, 3050.0, 4800.0),
        ("Cash Receipts (Collections)", 4200.0, 4500.0, 4800.0),
        ("Total Available Cash", 5736.29, 7550.0, 9600.0),
        ("Cash Payments (Operating)", 2686.29, 2750.0, 3026.80),
        ("Net Cash Flow", 1513.71, 1750.0, 1773.20),
        ("Closing Cash Balance", 3050.0, 4800.0, 6573.20),
    ]
    for label, m1, m2, m3 in cash_rows:
        is_close = "Closing" in label
        f = good if is_close else num
        ws.write(r, 0, label, _fmt(wb, bold=is_close, align="left",
                                    bg="#E2EFDA" if is_close else WHITE,
                                    font_color="#000000"))
        ws.write(r, 1, m1, f); ws.write(r, 2, m2, f); ws.write(r, 3, m3, f)
        r += 1

    r += 1
    ws.write(r, 0, "Decision: Closing balance Month 3 = 6,573.20 Cr — SAFE, no overdraft", good)


# ---------------------------------------------------------------------------
# Sheet 7 — Q5  (Dividend Policy: DPR, SGR, Walter Model)
# ---------------------------------------------------------------------------
def build_q5(wb):
    ws = wb.add_worksheet("Q5")
    ws.set_column("A:A", 44)
    ws.set_column("B:C", 22)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    pct  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="0.00%")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")
    note = _fmt(wb, italic=True, bg="#FFF2CC", font_color="#000000", align="left")
    bold_num = _fmt(wb, bold=True, bg="#E2EFDA", font_color="#000000", num_fmt="#,##0.00")
    bold_pct = _fmt(wb, bold=True, bg="#E2EFDA", font_color="#000000", num_fmt="0.00%")

    ws.merge_range("A1:C1", "Q5 — Dividend Policy: DPR, Retention Ratio, SGR, Walter Model", titl)

    r = 1
    # ---- Part A: DPR, RR, SGR ----
    ws.merge_range(r, 0, r, 2, "Part A: Dividend Payout, Retention & Sustainable Growth Rate", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Tata Power (FY2021)", "Formula"], hdr); r += 1

    eps    = 15.65
    dps    = 2.25
    roe    = 0.1118  # 11.18%
    dpr    = dps / eps
    rr     = 1 - dpr
    sgr    = roe * rr

    sgr_rows = [
        ("EPS (INR)", eps, "PAT / shares"),
        ("DPS (INR)", dps, "dividend per share declared"),
        ("Dividend Payout Ratio (DPR = DPS/EPS)", dpr, ""),
        ("Retention Ratio (RR = 1 - DPR)", rr, ""),
        ("ROE", roe, "PAT / Total Equity"),
        ("Sustainable Growth Rate (SGR = ROE x RR)", sgr, "Higgins model"),
    ]
    for label, val, formula in sgr_rows:
        ws.write(r, 0, label, lbl)
        if "Ratio" in label or "ROE" in label or "SGR" in label or "Rate" in label or "DPR" in label or "RR" in label:
            ws.write(r, 1, val, bold_pct if "SGR" in label else pct)
        else:
            ws.write(r, 1, val, num)
        ws.write(r, 2, formula, note)
        r += 1

    r += 1
    # ---- Part B: Walter Model — Tata Power ----
    ws.merge_range(r, 0, r, 2, "Part B: Walter's Dividend Model — Tata Power", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Value", "Notes"], hdr); r += 1

    # Walter: P = (DPS + (r/Ke)*(EPS - DPS)) / Ke
    r_tp   = roe       # r = ROE = 11.18%
    ke_tp  = 0.13174   # Ke from DDM
    # Walter formula
    tp_walter_p = (dps + (r_tp / ke_tp) * (eps - dps)) / ke_tp
    mkt_price   = 375.40

    walter_rows = [
        ("EPS (INR)", eps, ""),
        ("DPS (INR)", dps, ""),
        ("r = ROE (internal return on equity)", r_tp, "r < Ke => maximize dividends"),
        ("Ke (cost of equity, CAPM)", ke_tp, ""),
        ("Walter Price = [DPS + (r/Ke)*(EPS-DPS)] / Ke", tp_walter_p, "intrinsic value"),
        ("Market Price (INR)", mkt_price, "BSE closing"),
    ]
    for label, val, note_txt in walter_rows:
        ws.write(r, 0, label, lbl)
        if "r = ROE" in label or "Ke" in label:
            ws.write(r, 1, val, pct)
        else:
            ws.write(r, 1, val, bold_num if "Walter" in label or "Market" in label else num)
        ws.write(r, 2, note_txt, note)
        r += 1

    signal_tp = "OVERVALUED" if tp_walter_p < mkt_price else "UNDERVALUED"
    ws.write(r, 0, "Signal (r < Ke => maximize dividends)", lbl)
    clr = RED if signal_tp == "OVERVALUED" else GREEN
    ws.write(r, 1, signal_tp, _fmt(wb, bold=True, bg=clr, font_color=WHITE))
    ws.write(r, 2, "Walter: when r<Ke, P is lower than it would be with 100% payout", note); r += 2

    # ---- Part C: Walter Model — Bharti Airtel ----
    ws.merge_range(r, 0, r, 2, "Part C: Walter's Dividend Model — Bharti Airtel", sub); r += 1
    ws.write_row(r, 0, ["Parameter", "Value", "Notes"], hdr); r += 1

    # Airtel: use FY2022 data
    eps_ba   = 23.20
    dps_ba   = 4.00
    roe_ba   = 0.26   # approximate ROE
    ke_ba    = 0.0654 + 1.10 * (0.16 - 0.0654)   # CAPM with beta=1.10
    ba_walter_p = (dps_ba + (roe_ba / ke_ba) * (eps_ba - dps_ba)) / ke_ba
    mkt_ba   = 800.0  # approximate

    walter_ba_rows = [
        ("EPS (INR)", eps_ba, "FY2022"),
        ("DPS (INR)", dps_ba, "assumed"),
        ("r = ROE", roe_ba, "r > Ke => retain earnings"),
        ("Ke (CAPM, beta=1.10)", ke_ba, ""),
        ("Walter Price", ba_walter_p, "intrinsic value"),
        ("Market Price (INR)", mkt_ba, "approx"),
    ]
    for label, val, note_txt in walter_ba_rows:
        ws.write(r, 0, label, lbl)
        if "ROE" in label or "Ke" in label:
            ws.write(r, 1, val, pct)
        else:
            ws.write(r, 1, val, bold_num if "Walter" in label or "Market" in label else num)
        ws.write(r, 2, note_txt, note)
        r += 1

    signal_ba = "UNDERVALUED" if ba_walter_p > mkt_ba else "OVERVALUED"
    ws.write(r, 0, "Signal (r > Ke => retain; high growth company)", lbl)
    clr = GREEN if signal_ba == "UNDERVALUED" else RED
    ws.write(r, 1, signal_ba, _fmt(wb, bold=True, bg=clr, font_color=WHITE))
    ws.write(r, 2, "r > Ke: retain profits to maximise shareholder value", note)


# ---------------------------------------------------------------------------
# Sheet 8 — Tata Power Quarterly
# ---------------------------------------------------------------------------
def build_tata_quarterly(wb):
    ws = wb.add_worksheet("Tata Power_Quaterly")
    ws.set_column("A:A", 30)
    ws.set_column("B:E", 16)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")

    ws.merge_range("A1:E1", "TATA POWER — Quarterly Financial Summary FY2022 (INR Crores)", titl)
    ws.write_row("A2", ["Particulars", "Q1 FY22", "Q2 FY22", "Q3 FY22", "Q4 FY22"], hdr)

    rows = [
        ("Revenue from Operations", 0),
        ("EBITDA", 1),
        ("PAT", 2),
    ]

    quarters = ["Q1", "Q2", "Q3", "Q4"]

    for i, (label, idx) in enumerate(rows):
        ws.write(i + 2, 0, label, lbl)
        for j, q in enumerate(quarters):
            ws.write(i + 2, j + 1, TP_Q[q][idx], num)

    r = 5
    ws.merge_range(r, 0, r, 4, "Derived Metrics", sub); r += 1
    ws.write_row(r, 0, ["Metric", "Q1", "Q2", "Q3", "Q4"], hdr); r += 1

    for label, calc in [
        ("EBITDA Margin %", lambda q: TP_Q[q][1] / TP_Q[q][0]),
        ("PAT Margin %",    lambda q: TP_Q[q][2] / TP_Q[q][0]),
    ]:
        ws.write(r, 0, label, lbl)
        for j, q in enumerate(quarters):
            pct_fmt = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="0.00%")
            ws.write(r, j + 1, calc(q), pct_fmt)
        r += 1


# ---------------------------------------------------------------------------
# Sheet 9 — Bharti Airtel Quarterly
# ---------------------------------------------------------------------------
def build_airtel_quarterly(wb):
    ws = wb.add_worksheet("Bharati_Airtel_Quaterly")
    ws.set_column("A:A", 30)
    ws.set_column("B:E", 16)

    hdr  = _fmt(wb, bold=True, bg=NAVY)
    sub  = _fmt(wb, bold=True, bg=LIGHT, font_color="#000000")
    num  = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="#,##0.00")
    lbl  = _fmt(wb, bold=False, bg=WHITE, font_color="#000000", align="left")
    titl = _fmt(wb, bold=True, bg=GOLD, size=13, font_color="#000000")

    ws.merge_range("A1:E1", "BHARTI AIRTEL — Quarterly Financial Summary FY2023 (INR Crores)", titl)
    ws.write_row("A2", ["Particulars", "Q1 FY23", "Q2 FY23", "Q3 FY23", "Q4 FY23"], hdr)

    rows = [("Revenue from Operations", 0), ("EBITDA", 1), ("PAT", 2)]
    quarters = ["Q1", "Q2", "Q3", "Q4"]

    for i, (label, idx) in enumerate(rows):
        ws.write(i + 2, 0, label, lbl)
        for j, q in enumerate(quarters):
            ws.write(i + 2, j + 1, BA_Q[q][idx], num)

    r = 5
    ws.merge_range(r, 0, r, 4, "Derived Metrics", sub); r += 1
    ws.write_row(r, 0, ["Metric", "Q1", "Q2", "Q3", "Q4"], hdr); r += 1

    for label, calc in [
        ("EBITDA Margin %", lambda q: BA_Q[q][1] / BA_Q[q][0]),
        ("PAT Margin %",    lambda q: BA_Q[q][2] / BA_Q[q][0]),
    ]:
        ws.write(r, 0, label, lbl)
        for j, q in enumerate(quarters):
            pct_fmt = _fmt(wb, bg=LGRAY, font_color="#000000", num_fmt="0.00%")
            ws.write(r, j + 1, calc(q), pct_fmt)
        r += 1


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    wb = xlsxwriter.Workbook(OUT_PATH)
    wb.set_properties({"title": "Corporate Finance Template", "author": "FinAnalyse"})

    build_tata_annual(wb)
    build_airtel_annual(wb)
    build_wacc(wb)
    build_q2(wb)
    build_q3(wb)
    build_q4(wb)
    build_q5(wb)
    build_tata_quarterly(wb)
    build_airtel_quarterly(wb)

    wb.close()
    print(f"Template written to: {OUT_PATH}")
    print("Sheets: Tata_Power Financial statements | BHARTI AIRTEL LTD | WACC | Q2 | Q3 | Q4 | Q5 | Tata Power_Quaterly | Bharati_Airtel_Quaterly")
    print()
    print("Corrections applied vs Shiven Mathur original:")
    print("  Q4 CCC  : DIO + DSO - DPO  (original added DPO => inflated by 2x DPO)")
    print("  Q2 NPV  : C0 at t=0 not discounted (original discounted Year-0)")
    print("  Q2 Kd_AT: raw_Kd * (1-ETR)  (original applied tax shield twice)")


if __name__ == "__main__":
    main()
