'use client'

import { useState, useEffect, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { Download, X, Loader2, AlertTriangle, Lightbulb } from 'lucide-react'
import { fetchDocxPreview, getDownloadUrl } from '@/lib/api'

export type PreviewType = 'word' | 'excel'

interface PreviewModalProps {
  type: PreviewType
  jobId: string
  companyName: string
  onClose: () => void
}

interface SheetData {
  name: string
  html: string
  insights: string[]
}

// ── Chart data types ────────────────────────────────────────────────────────
interface ChartSeries {
  label: string
  values: number[]
  color: string
}
interface ChartDef {
  title: string
  type: 'bar' | 'line'
  series: ChartSeries[]
  isPercent?: boolean
}

// ── Chart Data sheet row indices (0-based, matches CD dict in charts_builder.py)
const CD_ROWS = {
  years:    0,
  rev:      1,
  ebitda:   2,
  pat:      3,
  gross_m:  4,
  ebitda_m: 5,
  net_m:    6,
  cfo:      7,
  cfi:      8,
  cff:      9,
  fcf:      10,
  roe:      11,
  roa:      12,
  roce:     13,
  equity:   14,
  net_debt: 15,
}

const CHART_COLORS = {
  navy:  '#1F3864',
  gold:  '#C9A84C',
  teal:  '#17A589',
  red:   '#E74C3C',
  gray:  '#95A5A6',
  blue:  '#3B82F6',
}

// ── Parse Chart Data sheet from raw 2D array ───────────────────────────────
function parseChartData(raw: (string | number)[][]): ChartDef[] | null {
  if (!raw || raw.length < 16) return null

  const getRow = (rowIdx: number): number[] =>
    (raw[rowIdx] || []).slice(1).map((v) => (typeof v === 'number' ? v : 0))

  const rev      = getRow(CD_ROWS.rev)
  const ebitda   = getRow(CD_ROWS.ebitda)
  const pat      = getRow(CD_ROWS.pat)
  const gross_m  = getRow(CD_ROWS.gross_m)
  const ebitda_m = getRow(CD_ROWS.ebitda_m)
  const net_m    = getRow(CD_ROWS.net_m)
  const cfo      = getRow(CD_ROWS.cfo)
  const cfi      = getRow(CD_ROWS.cfi)
  const cff      = getRow(CD_ROWS.cff)
  const fcf      = getRow(CD_ROWS.fcf)
  const roe      = getRow(CD_ROWS.roe)
  const roa      = getRow(CD_ROWS.roa)
  const roce     = getRow(CD_ROWS.roce)
  const equity   = getRow(CD_ROWS.equity)
  const net_debt = getRow(CD_ROWS.net_debt)

  // Check if any data exists at all
  if (rev.every((v) => v === 0)) return null

  return [
    {
      title: 'Revenue / EBITDA / PAT Trend',
      type: 'bar',
      series: [
        { label: 'Revenue',  values: rev,    color: CHART_COLORS.navy },
        { label: 'EBITDA',   values: ebitda, color: CHART_COLORS.gold },
        { label: 'PAT',      values: pat,    color: CHART_COLORS.teal },
      ],
    },
    {
      title: 'Margin Trends',
      type: 'line',
      isPercent: true,
      series: [
        { label: 'Gross Margin',  values: gross_m,  color: CHART_COLORS.navy },
        { label: 'EBITDA Margin', values: ebitda_m, color: CHART_COLORS.gold },
        { label: 'Net Margin',    values: net_m,    color: CHART_COLORS.teal },
      ],
    },
    {
      title: 'Cash Flow Breakdown',
      type: 'bar',
      series: [
        { label: 'CFO', values: cfo, color: CHART_COLORS.teal },
        { label: 'CFI', values: cfi, color: CHART_COLORS.red  },
        { label: 'CFF', values: cff, color: CHART_COLORS.gray },
      ],
    },
    {
      title: 'Free Cash Flow vs PAT',
      type: 'bar',
      series: [
        { label: 'FCF', values: fcf, color: CHART_COLORS.navy },
        { label: 'PAT', values: pat, color: CHART_COLORS.gold },
      ],
    },
    {
      title: 'Return Metrics — ROE / ROA / ROCE',
      type: 'line',
      isPercent: true,
      series: [
        { label: 'ROE',  values: roe,  color: CHART_COLORS.navy },
        { label: 'ROA',  values: roa,  color: CHART_COLORS.gold },
        { label: 'ROCE', values: roce, color: CHART_COLORS.teal },
      ],
    },
    {
      title: 'Capital Structure — Equity vs Net Debt',
      type: 'bar',
      series: [
        { label: 'Equity',   values: equity,   color: CHART_COLORS.navy },
        { label: 'Net Debt', values: net_debt, color: CHART_COLORS.red  },
      ],
    },
  ]
}

// ── SVG Bar Chart ──────────────────────────────────────────────────────────
function BarChart({ chart, years }: { chart: ChartDef; years: string[] }) {
  const W = 380, H = 220, PL = 52, PR = 12, PT = 16, PB = 48
  const chartW = W - PL - PR
  const chartH = H - PT - PB
  const n = years.length
  const groupW = chartW / Math.max(n, 1)
  const seriesCount = chart.series.length
  const barW = Math.max((groupW * 0.7) / seriesCount, 4)
  const gap  = (groupW - barW * seriesCount) / 2

  const allVals = chart.series.flatMap((s) => s.values)
  const minV = Math.min(0, ...allVals)
  const maxV = Math.max(...allVals, 1)
  const range = maxV - minV || 1

  const yScale = (v: number) => PT + chartH - ((v - minV) / range) * chartH
  const zeroY  = yScale(0)

  const yTicks = 4
  const tickVals = Array.from({ length: yTicks + 1 }, (_, i) =>
    minV + (range * i) / yTicks
  )

  return (
    <svg width={W} height={H} style={{ overflow: 'visible' }}>
      {/* Y grid + ticks */}
      {tickVals.map((tv, ti) => {
        const ty = yScale(tv)
        return (
          <g key={ti}>
            <line x1={PL} x2={PL + chartW} y1={ty} y2={ty} stroke="#e2e8f0" strokeWidth={1} />
            <text x={PL - 4} y={ty + 4} textAnchor="end" fontSize={9} fill="#94a3b8">
              {Math.abs(tv) >= 1000 ? `${(tv / 1000).toFixed(1)}k` : tv.toFixed(1)}
            </text>
          </g>
        )
      })}

      {/* Zero line */}
      {minV < 0 && (
        <line x1={PL} x2={PL + chartW} y1={zeroY} y2={zeroY} stroke="#94a3b8" strokeWidth={1.5} />
      )}

      {/* Bars */}
      {years.map((yr, xi) => {
        const groupX = PL + xi * groupW
        return chart.series.map((s, si) => {
          const v   = s.values[xi] ?? 0
          const barH = Math.abs(((v - 0) / range) * chartH)
          const barY = v >= 0 ? zeroY - barH : zeroY
          const bx   = groupX + gap + si * barW
          return (
            <rect
              key={`${xi}-${si}`}
              x={bx} y={barY} width={barW - 1} height={Math.max(barH, 1)}
              fill={s.color} rx={1}
              opacity={0.9}
            />
          )
        })
      })}

      {/* X labels */}
      {years.map((yr, xi) => (
        <text
          key={xi}
          x={PL + xi * groupW + groupW / 2}
          y={H - PB + 14}
          textAnchor="middle"
          fontSize={9}
          fill="#64748b"
        >
          {yr}
        </text>
      ))}

      {/* Legend */}
      {chart.series.map((s, si) => (
        <g key={si} transform={`translate(${PL + si * 90}, ${H - 10})`}>
          <rect x={0} y={-7} width={10} height={10} fill={s.color} rx={1} />
          <text x={13} y={2} fontSize={9} fill="#475569">{s.label}</text>
        </g>
      ))}
    </svg>
  )
}

// ── SVG Line Chart ─────────────────────────────────────────────────────────
function LineChart({ chart, years }: { chart: ChartDef; years: string[] }) {
  const W = 380, H = 220, PL = 52, PR = 12, PT = 16, PB = 48
  const chartW = W - PL - PR
  const chartH = H - PT - PB
  const n = Math.max(years.length - 1, 1)

  const allVals = chart.series.flatMap((s) => s.values)
  const minV = Math.min(...allVals) * 0.9
  const maxV = Math.max(...allVals) * 1.1
  const range = maxV - minV || 1

  const xPos  = (i: number) => PL + (i / n) * chartW
  const yPos  = (v: number) => PT + chartH - ((v - minV) / range) * chartH

  const yTicks = 4
  const tickVals = Array.from({ length: yTicks + 1 }, (_, i) =>
    minV + (range * i) / yTicks
  )

  const fmt = (v: number) =>
    chart.isPercent ? `${(v * 100).toFixed(1)}%` : v.toFixed(2)

  return (
    <svg width={W} height={H} style={{ overflow: 'visible' }}>
      {/* Y grid */}
      {tickVals.map((tv, ti) => {
        const ty = yPos(tv)
        return (
          <g key={ti}>
            <line x1={PL} x2={PL + chartW} y1={ty} y2={ty} stroke="#e2e8f0" strokeWidth={1} />
            <text x={PL - 4} y={ty + 4} textAnchor="end" fontSize={9} fill="#94a3b8">
              {fmt(tv)}
            </text>
          </g>
        )
      })}

      {/* Lines + dots */}
      {chart.series.map((s) => {
        const pts = s.values.map((v, i) => `${xPos(i)},${yPos(v)}`).join(' ')
        return (
          <g key={s.label}>
            <polyline
              points={pts}
              fill="none"
              stroke={s.color}
              strokeWidth={2.5}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
            {s.values.map((v, i) => (
              <circle key={i} cx={xPos(i)} cy={yPos(v)} r={4} fill={s.color} />
            ))}
          </g>
        )
      })}

      {/* X labels */}
      {years.map((yr, xi) => (
        <text
          key={xi}
          x={xPos(xi)}
          y={H - PB + 14}
          textAnchor="middle"
          fontSize={9}
          fill="#64748b"
        >
          {yr}
        </text>
      ))}

      {/* Legend */}
      {chart.series.map((s, si) => (
        <g key={si} transform={`translate(${PL + si * 100}, ${H - 10})`}>
          <line x1={0} x2={14} y1={-2} y2={-2} stroke={s.color} strokeWidth={2.5} />
          <circle cx={7} cy={-2} r={3} fill={s.color} />
          <text x={17} y={2} fontSize={9} fill="#475569">{s.label}</text>
        </g>
      ))}
    </svg>
  )
}

// ── Charts view ────────────────────────────────────────────────────────────
function ChartsView({ charts, years }: { charts: ChartDef[]; years: string[] }) {
  return (
    <div className="excel-charts-grid">
      {charts.map((chart, i) => (
        <div key={i} className="excel-chart-card">
          <div className="excel-chart-title">{chart.title}</div>
          {chart.type === 'bar'
            ? <BarChart chart={chart} years={years} />
            : <LineChart chart={chart} years={years} />
          }
        </div>
      ))}
    </div>
  )
}

// ── HTML post-processing ───────────────────────────────────────────────────
function processExcelHtml(rawHtml: string): { html: string; insights: string[] } {
  if (typeof document === 'undefined') return { html: rawHtml, insights: [] }

  const parser = new DOMParser()
  const doc = parser.parseFromString(rawHtml, 'text/html')
  const table = doc.querySelector('table')
  if (!table) return { html: rawHtml, insights: [] }

  const rows = Array.from(table.querySelectorAll('tr'))
  let insightColIndex = -1

  for (const row of rows) {
    const cells = Array.from(row.querySelectorAll('td'))
    for (let i = 0; i < cells.length; i++) {
      if ((cells[i].textContent?.trim().toUpperCase() ?? '') === 'KEY INSIGHTS') {
        insightColIndex = i
        break
      }
    }
    if (insightColIndex >= 0) break
  }

  const insights: string[] = []
  if (insightColIndex >= 0) {
    for (const row of rows) {
      const cells = Array.from(row.querySelectorAll('td'))
      for (let i = insightColIndex + 1; i < cells.length; i++) {
        const text = cells[i].textContent?.trim() ?? ''
        if (text && text !== '\u2022' && text !== '-' && text.length > 8) {
          insights.push(text)
        }
      }
    }
    for (const row of rows) {
      const cells = Array.from(row.querySelectorAll('td'))
      for (let i = cells.length - 1; i >= insightColIndex; i--) {
        cells[i]?.remove()
      }
    }
  }

  return { html: table.outerHTML, insights }
}

// ── Main component ─────────────────────────────────────────────────────────
export default function PreviewModal({ type, jobId, companyName, onClose }: PreviewModalProps) {
  const [loading, setLoading]   = useState(true)
  const [error, setError]       = useState('')
  const [wordHtml, setWordHtml] = useState('')
  const [sheets, setSheets]     = useState<SheetData[]>([])
  const [activeSheet, setActiveSheet] = useState(0)
  const [chartDefs, setChartDefs]     = useState<ChartDef[] | null>(null)
  const [chartYears, setChartYears]   = useState<string[]>([])

  const downloadUrl  = getDownloadUrl(jobId, type === 'word' ? 'report' : 'excel')
  const downloadName = type === 'word' ? `${companyName}_Report.docx` : `${companyName}_Model.xlsx`

  useEffect(() => {
    const load = async () => {
      try {
        if (type === 'word') {
          setWordHtml(await fetchDocxPreview(jobId))
        } else {
          const XLSX  = await import('xlsx')
          const res   = await fetch(downloadUrl)
          if (!res.ok) throw new Error('Could not load Excel file')
          const wb    = XLSX.read(new Uint8Array(await res.arrayBuffer()), { type: 'array' })

          // Parse Chart Data sheet (hidden) for chart rendering
          const cdSheet = wb.Sheets['Chart Data']
          if (cdSheet) {
            const raw = XLSX.utils.sheet_to_json<(string | number)[]>(cdSheet, { header: 1 }) as (string | number)[][]
            const years = (raw[0] || []).slice(1).map(String).filter(Boolean)
            const defs  = parseChartData(raw)
            if (defs) { setChartDefs(defs); setChartYears(years) }
          }

          const parsed: SheetData[] = wb.SheetNames
            .filter((n) => n !== 'Chart Data')  // hidden helper — skip in tabs
            .map((name) => {
              const rawHtml = XLSX.utils.sheet_to_html(wb.Sheets[name], { header: '', footer: '' })
              const { html, insights } = processExcelHtml(rawHtml)
              return { name, html, insights }
            })
          setSheets(parsed)
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Preview failed')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [type, jobId, downloadUrl])

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if (e.key === 'Escape') onClose()
  }, [onClose])

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [handleKeyDown])

  const badge      = type === 'word' ? 'DOCX' : 'XLSX'
  const badgeColor = type === 'word' ? '#3B82F6' : '#10b981'
  const title      = type === 'word' ? 'Word Report Preview' : 'Excel Model Preview'

  const currentSheet = sheets[activeSheet]
  const isChartsTab  = currentSheet?.name === 'Charts'

  const modal = (
    <div
      className="preview-overlay"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      <div className="preview-modal">
        {/* Header */}
        <div className="preview-header">
          <div className="preview-header-left">
            <span className="preview-badge" style={{ color: badgeColor, borderColor: badgeColor }}>
              {badge}
            </span>
            <div>
              <h3 className="preview-title">{title}</h3>
              <p className="preview-subtitle">{companyName}</p>
            </div>
          </div>
          <div className="preview-header-right">
            <a href={downloadUrl} className="preview-download-btn" download={downloadName}>
              <Download size={15} /> Download
            </a>
            <button className="preview-close-btn" onClick={onClose} aria-label="Close preview">
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="preview-body">
          {loading && (
            <div className="preview-state">
              <Loader2 size={32} className="spin" />
              <p>Loading preview...</p>
            </div>
          )}

          {!loading && error && (
            <div className="preview-state preview-error-state">
              <AlertTriangle size={28} />
              <p>{error}</p>
            </div>
          )}

          {!loading && !error && type === 'word' && (
            <div className="preview-word-content" dangerouslySetInnerHTML={{ __html: wordHtml }} />
          )}

          {!loading && !error && type === 'excel' && sheets.length > 0 && (
            <div className="preview-excel-content">
              <div className="excel-tabs">
                {sheets.map((sheet, i) => (
                  <button
                    key={sheet.name}
                    className={`excel-tab${activeSheet === i ? ' active' : ''}`}
                    onClick={() => setActiveSheet(i)}
                  >
                    {sheet.name}
                  </button>
                ))}
              </div>

              <div className="excel-sheet-content">
                {/* Charts sheet: render SVG charts */}
                {isChartsTab && chartDefs ? (
                  <div style={{ overflow: 'auto', flex: 1, padding: '1.25rem', background: '#f8fafc' }}>
                    <ChartsView charts={chartDefs} years={chartYears} />
                  </div>
                ) : (
                  <>
                    {currentSheet?.insights.length > 0 && (
                      <div className="excel-insights-panel">
                        <div className="excel-insights-header">
                          <Lightbulb size={14} />
                          <span>Key Insights</span>
                        </div>
                        <div className="excel-insights-list">
                          {currentSheet.insights.map((insight, idx) => (
                            <div key={idx} className="excel-insight-item">
                              <span className="excel-insight-dot" />
                              <span className="excel-insight-text">{insight}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    <div
                      className="excel-table-wrap"
                      dangerouslySetInnerHTML={{ __html: currentSheet?.html ?? '' }}
                    />
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )

  if (typeof document === 'undefined') return null
  return createPortal(modal, document.body)
}
