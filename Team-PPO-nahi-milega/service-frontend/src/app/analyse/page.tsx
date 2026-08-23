'use client'

import {
  useState,
  useCallback,
  useEffect,
  useRef,
  Suspense,
} from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import Image from 'next/image'
import {
  Upload,
  FileText,
  FileSpreadsheet,
  Download,
  Eye,
  X,
  Info,
  Check,
  AlertTriangle,
  Loader2,
  TrendingUp,
  TrendingDown,
  BarChart3,
  Activity,
  MessageSquare,
  Send,
  DollarSign,
  PieChart,
  Paperclip,
  GitCompare,
  Share2,
  RotateCcw,
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  startAnalysis,
  pollStatus,
  getDownloadUrl,
  sendChat,
  compareWithFile,
  autoDetect,
  getJobDetail,
  getHistory,
  fetchCurrentUser,
  type JobStatus,
  type ChatMessage,
  type UserProfile,
  type RedFlag,
  type HistoryEntry,
} from '@/lib/api'
import { getGoogleAuthUrl } from '@/lib/api'
import { handleAuthCallback, getToken, removeToken } from '@/lib/auth'
import PreviewModal, { type PreviewType } from '@/components/PreviewModal'
import ThemeToggle from '@/components/ThemeToggle'


// =====================================================
// File Upload
// =====================================================
interface FileItem {
  file: File
}

const FileUpload = ({
  files,
  setFiles,
}: {
  files: FileItem[]
  setFiles: React.Dispatch<React.SetStateAction<FileItem[]>>
}) => {
  const [isDragging, setIsDragging] = useState(false)

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
  }, [])

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      setIsDragging(false)
      const dropped = Array.from(e.dataTransfer.files)
      const valid = dropped.filter(
        (f) => f.type === 'application/pdf' || f.type === 'application/json'
      )
      setFiles((prev) => [...prev, ...valid.map((f) => ({ file: f }))])
    },
    [setFiles]
  )

  const handleSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = Array.from(e.target.files || [])
    setFiles((prev) => [...prev, ...selected.map((f) => ({ file: f }))])
    e.target.value = ''
  }

  const remove = (idx: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== idx))
  }

  const fmt = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  return (
    <div className="upload-section">
      <h3 className="section-label">UPLOAD FILES</h3>

      <div
        className={`upload-dropzone ${isDragging ? 'dragging' : ''}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => document.getElementById('file-input-analyse')?.click()}
      >
        <input
          id="file-input-analyse"
          type="file"
          multiple
          accept=".pdf,.json"
          onChange={handleSelect}
          style={{ display: 'none' }}
        />
        <div className="upload-icon-wrapper">
          <Upload className="upload-icon" />
          <div className="upload-pulse" />
        </div>
        <p className="upload-text">Click to upload or drag &amp; drop</p>
        <p className="upload-hint">PDF - Up to 100 MB per file</p>
      </div>

      {files.length > 0 && (
        <div className="file-list">
          {files.map((item, idx) => (
            <div key={idx} className="file-item" style={{ animationDelay: `${idx * 0.1}s` }}>
              <div className="file-icon pdf">
                <FileText size={18} />
              </div>
              <div className="file-info">
                <span className="file-name">{item.file.name}</span>
                <span className="file-size">{fmt(item.file.size)}</span>
              </div>
              <button className="file-remove" onClick={() => remove(idx)}>
                <X size={16} />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="upload-tip">
        <Info size={14} />
        <span>Upload 3+ fiscal years for full trend analysis and AI insights.</span>
      </div>
    </div>
  )
}

// =====================================================
// Config Panel
// =====================================================
interface Config {
  companyName: string
  fiscalYears: string
  currency: string
  units: string
  ticker: string
}

const ConfigPanel = ({
  config,
  setConfig,
  onRun,
  isRunning,
  isDetecting,
  hasFiles,
  onCancelDetection,
}: {
  config: Config
  setConfig: React.Dispatch<React.SetStateAction<Config>>
  onRun: () => void
  isRunning: boolean
  isDetecting: boolean
  hasFiles: boolean
  onCancelDetection: () => void
}) => (
  <div className="config-section">
    <h3 className="section-label">
      CONFIGURATION
      {isDetecting && (
        <span style={{ marginLeft: '0.5rem', display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
          <span style={{ fontSize: '0.7rem', color: 'var(--accent-blue)', fontWeight: 400, letterSpacing: 0 }}>
            <Loader2 size={11} className="spin" style={{ display: 'inline', marginRight: '0.25rem', verticalAlign: 'middle' }} />
            AI detecting...
          </span>
          <button
            onClick={onCancelDetection}
            style={{
              fontSize: '0.65rem', fontWeight: 600, color: 'var(--text-muted)',
              background: 'none', border: '1px solid var(--border-subtle)',
              borderRadius: '4px', padding: '0.1rem 0.4rem',
              cursor: 'pointer', letterSpacing: '0.02em',
              lineHeight: 1.4,
            }}
          >
            Enter manually
          </button>
        </span>
      )}
    </h3>

    <div className="config-field">
      <label>COMPANY NAME</label>
      <div style={{ position: 'relative' }}>
        <input
          type="text"
          value={config.companyName}
          onChange={(e) => setConfig((p) => ({ ...p, companyName: e.target.value }))}
          placeholder={isDetecting ? 'AI detecting...' : 'Enter company name...'}
          className="config-input"
          style={isDetecting && !config.companyName ? { opacity: 0.5 } : undefined}
        />
        {isDetecting && !config.companyName && (
          <Loader2 size={14} className="spin" style={{ position: 'absolute', right: '0.75rem', top: 'calc(50% - 7px)', color: 'var(--accent-blue)', pointerEvents: 'none' }} />
        )}
      </div>
    </div>

    <div className="config-field">
      <label>
        TICKER (optional)
        <span className="label-hint">for beta/VaR</span>
      </label>
      <input
        type="text"
        value={config.ticker}
        onChange={(e) => setConfig((p) => ({ ...p, ticker: e.target.value }))}
        placeholder="e.g. CL, INFY"
        className="config-input"
      />
    </div>

    <div className="config-field">
      <label>
        FISCAL YEARS
        <span className="label-hint">{config.fiscalYears || '2022,2023,2024'}</span>
      </label>
      <div style={{ position: 'relative' }}>
        <input
          type="text"
          value={config.fiscalYears}
          onChange={(e) => setConfig((p) => ({ ...p, fiscalYears: e.target.value }))}
          placeholder={isDetecting ? 'AI detecting...' : '2022,2023,2024'}
          className="config-input"
          style={isDetecting && !config.fiscalYears ? { opacity: 0.5 } : undefined}
        />
        {isDetecting && !config.fiscalYears && (
          <Loader2 size={14} className="spin" style={{ position: 'absolute', right: '0.75rem', top: 'calc(50% - 7px)', color: 'var(--accent-blue)', pointerEvents: 'none' }} />
        )}
      </div>
    </div>

    <div className="config-row">
      <div className="config-field half">
        <label>CURRENCY</label>
        <select
          value={config.currency}
          onChange={(e) => setConfig((p) => ({ ...p, currency: e.target.value }))}
          className="config-select"
        >
          <option value="USD">USD - Dollar</option>
          <option value="INR">INR - Rupee</option>
          <option value="EUR">EUR - Euro</option>
          <option value="GBP">GBP - Pound</option>
        </select>
      </div>
      <div className="config-field half">
        <label>UNITS</label>
        <select
          value={config.units}
          onChange={(e) => setConfig((p) => ({ ...p, units: e.target.value }))}
          className="config-select"
        >
          <option value="Millions">Millions</option>
          <option value="Crores">Crores</option>
          <option value="Billions">Billions</option>
        </select>
      </div>
    </div>

    <button
      className="run-analysis-btn"
      onClick={onRun}
      disabled={isRunning || isDetecting || !hasFiles}
    >
      {isRunning ? (
        <>
          <Loader2 size={18} className="spin" />
          <span>Analysing...</span>
        </>
      ) : (
        <>
          <Activity size={18} />
          <span>Run Analysis</span>
          <div className="btn-shine" />
        </>
      )}
    </button>
  </div>
)

// =====================================================
// Priority Badge
// =====================================================
const PriorityBadge = ({ priority }: { priority: string }) => {
  const styles: Record<string, React.CSSProperties> = {
    HIGH: { color: '#ef4444', backgroundColor: 'rgba(239,68,68,0.15)', borderColor: 'rgba(239,68,68,0.3)' },
    MEDIUM: { color: '#f97316', backgroundColor: 'rgba(249,115,22,0.15)', borderColor: 'rgba(249,115,22,0.3)' },
    LOW: { color: '#71717a', backgroundColor: 'rgba(113,113,122,0.15)', borderColor: 'rgba(113,113,122,0.3)' },
  }
  return (
    <span className="priority-badge" style={styles[priority] ?? styles.MEDIUM}>
      {priority}
    </span>
  )
}

// =====================================================
// Pipeline Progress
// =====================================================
const PIPELINE_STEPS = [
  { key: 'extract',    label: 'Extract Financial Data' },
  { key: 'commentary', label: 'Generate AI Commentary' },
  { key: 'excel',      label: 'Build Excel Model' },
  { key: 'report',     label: 'Generate Word Report' },
  { key: 'next_steps', label: 'Compute Next Steps' },
]

const PipelineProgress = ({ status }: { status: JobStatus | null }) => {
  const logEntries = status?.progress ?? status?.log ?? []

  const stepStates = PIPELINE_STEPS.map((step) => {
    const entries = logEntries.filter((e) => e.step === step.key)
    const isDone    = entries.some((e) => e.done)
    const isRunning = entries.length > 0 && !isDone
    const latestMsg = entries.length > 0 ? entries[entries.length - 1].message : null
    return { ...step, isDone, isRunning, latestMsg }
  })

  const company = status?.company_name || 'your document'

  return (
    <div className="pipeline-v2">
      <div className="pipeline-v2-header">
        <Loader2 size={16} className="spin pipeline-v2-spinner" />
        <span>Analysing {company}...</span>
      </div>

      <div className="pipeline-v2-steps">
        {stepStates.map((step, i) => {
          const state   = step.isDone ? 'done' : step.isRunning ? 'running' : 'pending'
          const isLast  = i === PIPELINE_STEPS.length - 1
          return (
            <div key={step.key} className="pipeline-v2-step">
              <div className="pipeline-v2-left">
                <div className={`pipeline-v2-circle pvc-${state}`}>
                  {step.isDone ? <Check size={11} /> : <span>{i + 1}</span>}
                </div>
                {!isLast && (
                  <div className={`pipeline-v2-line ${step.isDone ? 'pvl-done' : step.isRunning ? 'pvl-running' : ''}`} />
                )}
              </div>
              <div className="pipeline-v2-right">
                <span className={`pipeline-v2-label pvtext-${state}`}>{step.label}</span>
                {step.latestMsg && state !== 'pending' && (
                  <span className="pipeline-v2-sub">{step.latestMsg}</span>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// =====================================================
// Metrics Sparkline Grid
// =====================================================
type SparkSeries = (number | null)[]

// Chart area height; label strip below is extra
const CHART_H = 52
const LABEL_H = 16
const SVG_W = 200

const Sparkline = ({
  data,
  years,
  color,
  gradId,
  formatValue,
}: {
  data: SparkSeries
  years: number[]
  color: string
  gradId: string
  formatValue?: (v: number) => string
}) => {
  const [tooltip, setTooltip] = useState<{ x: number; y: number; label: string } | null>(null)
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null)

  const pts = data
    .map((v, i) => ({ v, i, yr: years[i] }))
    .filter((p) => p.v !== null) as { v: number; i: number; yr: number }[]

  if (pts.length < 2) return <svg width="100%" viewBox={`0 0 ${SVG_W} ${CHART_H + LABEL_H}`} style={{ display: 'block' }} />

  const ys = pts.map((p) => p.v)
  const minX = pts[0].i, maxX = pts[pts.length - 1].i
  const minY = Math.min(...ys), maxY = Math.max(...ys)
  const rangeY = maxY - minY || 1
  const rangeX = maxX - minX || 1
  const padX = 10

  const toX = (i: number) => padX + ((i - minX) / rangeX) * (SVG_W - padX * 2)
  const toY = (v: number) => 4 + (1 - (v - minY) / rangeY) * (CHART_H - 8)

  const polyline = pts.map((p) => `${toX(p.i).toFixed(1)},${toY(p.v).toFixed(1)}`).join(' ')
  const areaPath = [
    `M ${toX(pts[0].i).toFixed(1)},${CHART_H}`,
    ...pts.map((p) => `L ${toX(p.i).toFixed(1)},${toY(p.v).toFixed(1)}`),
    `L ${toX(pts[pts.length - 1].i).toFixed(1)},${CHART_H}`,
    'Z',
  ].join(' ')

  const TOOLTIP_H = 17
  // monospace 8.5px: ~5.1 SVG units per char + 10px padding
  const tipWidth = (label: string) => Math.max(50, label.length * 5.1 + 12)

  return (
    <svg
      width="100%"
      viewBox={`0 0 ${SVG_W} ${CHART_H + LABEL_H}`}
      preserveAspectRatio="xMidYMid meet"
      style={{ display: 'block' }}
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.2" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={areaPath} fill={`url(#${gradId})`} />
      <polyline
        points={polyline}
        fill="none"
        stroke={color}
        strokeWidth="1.8"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      {pts.map((p, i) => {
        const cx = toX(p.i)
        const cy = toY(p.v)
        const valStr = formatValue ? formatValue(p.v) : String(p.v)
        const tipLabel = `${p.yr}: ${valStr}`
        const tw = tipWidth(tipLabel)
        const tipX = Math.max(tw / 2 + 2, Math.min(SVG_W - tw / 2 - 2, cx))
        const tipY = cy <= TOOLTIP_H + 4 ? cy + 8 : cy - TOOLTIP_H - 4
        return (
          <g
            key={i}
            onMouseEnter={() => { setTooltip({ x: tipX, y: tipY, label: tipLabel }); setHoveredIdx(i) }}
            onMouseLeave={() => { setTooltip(null); setHoveredIdx(null) }}
            style={{ cursor: 'crosshair' }}
          >
            {/* invisible hit area */}
            <circle cx={cx} cy={cy} r="8" fill="transparent" />
            <circle cx={cx} cy={cy} r={hoveredIdx === i ? 4.2 : 2.8} fill={color} style={{ pointerEvents: 'none' }} />
            <text
              x={cx}
              y={CHART_H + LABEL_H - 1}
              textAnchor="middle"
              fontSize="9"
              fontFamily="JetBrains Mono, monospace"
              fill="currentColor"
              opacity="0.55"
              style={{ pointerEvents: 'none' }}
            >
              {String(p.yr)}
            </text>
          </g>
        )
      })}
      {tooltip && (
        <g style={{ pointerEvents: 'none' }}>
          <rect
            x={tooltip.x - tipWidth(tooltip.label) / 2}
            y={tooltip.y}
            width={tipWidth(tooltip.label)}
            height={TOOLTIP_H}
            rx="3"
            fill="rgba(7,10,15,0.92)"
            stroke={color}
            strokeWidth="0.6"
          />
          <text
            x={tooltip.x}
            y={tooltip.y + TOOLTIP_H - 5}
            textAnchor="middle"
            fontSize="8.5"
            fontFamily="JetBrains Mono, monospace"
            fill="#f8fafc"
          >
            {tooltip.label}
          </text>
        </g>
      )}
    </svg>
  )
}

const MetricsGrid = ({
  metrics,
  unit,
  currency,
}: {
  metrics: NonNullable<JobStatus['metrics']>
  unit?: string
  currency?: string
}) => {
  const { years, revenue, gross_margin_pct, fcf, debt_equity, margin_label } = metrics

  const unitShort = unit === 'Crores' ? 'Cr' : unit === 'Millions' ? 'Mn' : unit === 'Billions' ? 'Bn' : (unit ?? '')
  const currSymbol =
    currency === 'INR' ? '₹' :
    currency === 'USD' ? '$' :
    currency === 'EUR' ? '' :
    currency === 'GBP' ? '' :
    (currency ?? '')

  // Format a monetary value - no K/M scaling since numbers are already in a named unit (Crores/Millions)
  const fmtMoney = (v: number | null | undefined): string => {
    if (v == null) return '--'
    return `${currSymbol}${Math.round(Math.abs(v)).toLocaleString('en-IN')}${unitShort ? ' ' + unitShort : ''}`
  }

  const latestNonNull = (arr: SparkSeries): number | null => {
    for (let i = arr.length - 1; i >= 0; i--) if (arr[i] != null) return arr[i] as number
    return null
  }

  const trend = (arr: SparkSeries): 'up' | 'down' | 'flat' => {
    const valid = arr.filter((v) => v != null) as number[]
    if (valid.length < 2) return 'flat'
    const diff = valid[valid.length - 1] - valid[valid.length - 2]
    if (Math.abs(diff) < 0.01) return 'flat'
    return diff > 0 ? 'up' : 'down'
  }

  const trendColor = (d: 'up' | 'down' | 'flat', invertBad = false): string => {
    if (d === 'flat') return 'var(--text-muted)'
    const isGood = invertBad ? d === 'down' : d === 'up'
    return isGood ? 'var(--accent-green)' : 'var(--accent-red)'
  }

  const trendArrow = (d: 'up' | 'down' | 'flat') =>
    d === 'up' ? '\u2191' : d === 'down' ? '\u2193' : ''

  const hasData = (arr: SparkSeries): boolean => {
    const valid = arr.filter((v) => v != null) as number[]
    if (valid.length < 2) return false
    const maxAbs = Math.max(...valid.map(Math.abs))
    return maxAbs > 0.001
  }

  const allCards = [
    {
      label: 'Revenue',
      series: revenue,
      color: 'var(--accent-primary)',
      hexColor: '#3B82F6',
      gradId: 'spark-rev',
      value: fmtMoney(latestNonNull(revenue)),
      trendDir: trend(revenue),
      invertBad: false,
      formatValue: fmtMoney,
    },
    {
      label: margin_label || 'Gross Margin',
      series: gross_margin_pct,
      color: 'var(--accent-green)',
      hexColor: '#10b981',
      gradId: 'spark-gm',
      value: (() => { const v = latestNonNull(gross_margin_pct); return v != null ? `${v.toFixed(1)}%` : '--' })(),
      trendDir: trend(gross_margin_pct),
      invertBad: false,
      formatValue: (v: number) => `${v.toFixed(1)}%`,
    },
    {
      label: 'Free Cash Flow',
      series: fcf,
      color: 'var(--accent-cyan)',
      hexColor: '#06b6d4',
      gradId: 'spark-fcf',
      value: fmtMoney(latestNonNull(fcf)),
      trendDir: trend(fcf),
      invertBad: false,
      formatValue: fmtMoney,
    },
    {
      label: 'Debt / Equity',
      series: debt_equity,
      color: 'var(--accent-orange)',
      hexColor: '#f97316',
      gradId: 'spark-de',
      value: (() => { const v = latestNonNull(debt_equity); return v != null ? `${v.toFixed(2)}x` : '--' })(),
      trendDir: trend(debt_equity),
      invertBad: true,
      formatValue: (v: number) => `${v.toFixed(2)}x`,
    },
  ]

  const cards = allCards.filter((c) => hasData(c.series))

  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: `repeat(${cards.length}, 1fr)`,
      gap: '0.875rem',
      marginBottom: '1.5rem',
    }}>
      {cards.map((card) => (
        <div
          key={card.gradId}
          style={{
            background: 'var(--glass-bg)',
            border: '1px solid var(--border-subtle)',
            borderRadius: '12px',
            padding: '0.875rem 0.875rem 0.5rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.2rem',
            overflow: 'hidden',
            color: 'var(--text-muted)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{
              fontSize: '0.6375rem',
              fontWeight: 700,
              letterSpacing: '0.07em',
              textTransform: 'uppercase',
              fontFamily: 'Space Grotesk, sans-serif',
              color: 'var(--text-muted)',
            }}>
              {card.label}
            </span>
            <span style={{
              fontSize: '0.75rem',
              fontWeight: 700,
              color: trendColor(card.trendDir, card.invertBad),
            }}>
              {trendArrow(card.trendDir)}
            </span>
          </div>

          <span style={{
            fontSize: '1.125rem',
            fontWeight: 700,
            color: 'var(--text-primary)',
            fontFamily: 'Space Grotesk, sans-serif',
            letterSpacing: '-0.02em',
            lineHeight: 1.25,
          }}>
            {card.value}
          </span>

          <div style={{ marginTop: '0.375rem', marginLeft: '-0.875rem', marginRight: '-0.875rem' }}>
            <Sparkline
              data={card.series}
              years={years}
              color={card.hexColor}
              gradId={card.gradId}
              formatValue={card.formatValue}
            />
          </div>
        </div>
      ))}
    </div>
  )
}

// =====================================================
// Analysis Header (results)
// =====================================================



const AnalysisHeader = ({
  status,
  jobId,
}: {
  status: JobStatus
  jobId: string
}) => {
  const [preview, setPreview] = useState<PreviewType | null>(null)
  const companyName = status.company_name || 'Analysis'
  const reportUrl = getDownloadUrl(jobId, 'report')
  const excelUrl = getDownloadUrl(jobId, 'excel')
  return (
    <div className="analysis-header animate-on-scroll visible">
      {/* Reports section */}
      <div className="downloads-section">
        <h3 className="section-label" style={{ marginBottom: '0.75rem' }}>YOUR REPORTS</h3>
        <div className="download-cards">
          <div className="download-card" onClick={() => setPreview('word')} role="button" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setPreview('word')}>
            <div className="card-inner">
              <div className="download-preview word">
                <FileText size={28} />
              </div>
              <div className="download-info">
                <span className="download-type">WORD REPORT</span>
                <span className="download-title">AI Analysis Report</span>
                <span className="download-desc">7-section investment commentary</span>
              </div>
              <div className="download-actions">
                <button
                  className="download-btn preview"
                  title="Preview Word Report"
                  onClick={(e) => { e.stopPropagation(); setPreview('word') }}
                >
                  <Eye size={16} />
                </button>
                <a
                  href={reportUrl}
                  className="download-btn"
                  download
                  title="Download Word Report"
                  onClick={(e) => e.stopPropagation()}
                >
                  <Download size={16} />
                </a>
              </div>
            </div>
            <div className="card-glow" />
          </div>

          <div className="download-card" onClick={() => setPreview('excel')} role="button" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setPreview('excel')}>
            <div className="card-inner">
              <div className="download-preview excel">
                <FileSpreadsheet size={28} />
              </div>
              <div className="download-info">
                <span className="download-type">EXCEL MODEL</span>
                <span className="download-title">Financial Model</span>
                <span className="download-desc">IS - BS - CF - Ratios - DCF - DDM</span>
              </div>
              <div className="download-actions">
                <button
                  className="download-btn preview"
                  title="Preview Excel Model"
                  onClick={(e) => { e.stopPropagation(); setPreview('excel') }}
                >
                  <Eye size={16} />
                </button>
                <a
                  href={excelUrl}
                  className="download-btn"
                  download
                  title="Download Excel Model"
                  onClick={(e) => e.stopPropagation()}
                >
                  <Download size={16} />
                </a>
              </div>
            </div>
            <div className="card-glow" />
          </div>
        </div>
      </div>

      {preview && (
        <PreviewModal
          type={preview}
          jobId={jobId}
          companyName={companyName}
          onClose={() => setPreview(null)}
        />
      )}
    </div>
  )
}

// =====================================================
// Recommendations
// =====================================================
interface Recommendation {
  priority: string
  title: string
  description: string
  icon: React.ElementType
}

function iconForPriority(priority: string): React.ElementType {
  if (priority === 'HIGH') return AlertTriangle
  if (priority === 'MEDIUM') return TrendingUp
  return BarChart3
}

function buildRecommendations(status: JobStatus | null): Recommendation[] {
  const nextSteps = status?.next_steps ?? []
  if (!nextSteps.length) return defaultRecs
  return nextSteps.map((step) => ({
    priority: step.priority || 'MEDIUM',
    title: step.title,
    description: step.description,
    icon: iconForPriority(step.priority || 'MEDIUM'),
  }))
}

const defaultRecs: Recommendation[] = [
  {
    priority: 'HIGH',
    icon: AlertTriangle,
    title: 'Investigate EBIT Decline Before Adding Exposure',
    description:
      'The year-on-year EBIT decline is irreconcilable with reported gross margins and free cash flow. Management commentary is required before making a buy decision.',
  },
  {
    priority: 'HIGH',
    icon: TrendingUp,
    title: 'Stress-Test Refinancing Risk on Debt Stack',
    description:
      'With elevated net debt and interest expense, model three refinancing scenarios (base, adverse, stress) against current EBITDA coverage ratios.',
  },
  {
    priority: 'MEDIUM',
    icon: DollarSign,
    title: 'Quantify FX Drag on Reported Revenue',
    description:
      'Revenue growth appears constrained by emerging market currency headwinds. Strip out FX effects to understand organic growth trajectory.',
  },
  {
    priority: 'MEDIUM',
    icon: PieChart,
    title: 'Monitor Working Capital Deterioration',
    description:
      'Working capital has deteriorated materially over the past two years. Track DSO and DPO trends monthly as a leading liquidity indicator.',
  },
  {
    priority: 'LOW',
    icon: BarChart3,
    title: 'Validate DCF Assumptions Against Peer Set',
    description:
      'Compare implied WACC and terminal growth rate against sector peers to confirm the equity value range is within a defensible band.',
  },
  {
    priority: 'LOW',
    icon: TrendingDown,
    title: 'Review Dividend Sustainability',
    description:
      'Cross-check the dividend payout ratio against free cash flow generation and debt covenants to confirm dividend continuity is feasible.',
  },
]

const RecommendationsSection = ({
  recs,
}: {
  recs: Recommendation[]
}) => (
  <div className="recommendations-section">
    <h3 className="section-label">RECOMMENDED NEXT STEPS</h3>
    <div className="recommendations-list">
      {recs.map((rec, i) => {
        const Icon = rec.icon
        return (
          <div
            key={i}
            className="recommendation-card"
            style={{ animationDelay: `${i * 0.1}s` }}
          >
            <div className="rec-header">
              <PriorityBadge priority={rec.priority} />
              <h4 className="rec-title">{rec.title}</h4>
            </div>
            <p className="rec-description">{rec.description}</p>
            <div className="rec-progress">
              <div className="progress-bar" style={{ width: `${30 + (i * 13) % 50}%` }} />
            </div>
          </div>
        )
      })}
    </div>
  </div>
)

// =====================================================
// Empty State
// =====================================================
const EmptyMain = () => (
  <div className="empty-main">
    <div className="empty-main-icon">
      <BarChart3 size={40} />
    </div>
    <h2>Upload a report to begin</h2>
    <p>
      Select a PDF annual report on the left,wait for the company details to be filled in automatically (or enter them yourself), and
      then click Run Analysis to generate your institutional-grade financial model.
    </p>
    <div className="placeholder-metrics">
      {['Revenue', 'EBITDA', 'FCF'].map((label) => (
        <div key={label} className="placeholder-card">
          <div className="skeleton placeholder-line wide" />
          <div className="skeleton placeholder-num" />
          <div className="skeleton placeholder-line narrow" />
        </div>
      ))}
    </div>
  </div>
)

// =====================================================
// Error Card
// =====================================================
const ErrorCard = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <div className="error-card">
    <div className="error-card-icon">
      <AlertTriangle size={22} />
    </div>
    <div style={{ flex: 1 }}>
      <h3>Analysis failed</h3>
      <p>{message}</p>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        style={{
          display: 'flex', alignItems: 'center', gap: '0.4rem',
          padding: '0.5rem 1rem', fontSize: '0.8125rem', fontWeight: 600,
          color: '#fff', background: 'rgba(59,130,246,0.85)',
          border: '1px solid rgba(59,130,246,0.5)', borderRadius: '8px',
          cursor: 'pointer', whiteSpace: 'nowrap', flexShrink: 0,
        }}
      >
        <RotateCcw size={14} />
        Try again
      </button>
    )}
  </div>
)

// =====================================================
// Chat Widget
// =====================================================
const ChatWidget = ({ jobId }: { jobId: string }) => {
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: 'assistant', content: 'Ask me anything about this analysis. I can explain ratios, valuation assumptions, or compare metrics across years.\n\nYou can also **upload a second annual report PDF** using the paperclip button to get an instant side-by-side comparison.' },
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [streamingContent, setStreamingContent] = useState<string | null>(null)
  const [chatUser, setChatUser] = useState<UserProfile | null>(null)
  const streamRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // File-compare state
  const [pendingFile, setPendingFile] = useState<File | null>(null)
  const [compareContext, setCompareContext] = useState<string | null>(null)
  const [compareCompany, setCompareCompany] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    fetchCurrentUser().then((u) => { if (u) setChatUser(u) })
    return () => { if (streamRef.current) clearInterval(streamRef.current) }
  }, [])

  const streamReply = (fullText: string) => {
    let idx = 0
    setStreamingContent('')
    streamRef.current = setInterval(() => {
      idx += 5
      setStreamingContent(fullText.slice(0, idx))
      if (idx >= fullText.length) {
        clearInterval(streamRef.current!)
        streamRef.current = null
        setMessages((prev) => [...prev, { role: 'assistant', content: fullText }])
        setStreamingContent(null)
      }
    }, 12)
  }

  const send = async () => {
    const text = input.trim()
    if (!text || sending) return
    setInput('')

    // Build display message — show file attachment badge if uploading
    const userContent = pendingFile
      ? `[Comparing with: ${pendingFile.name}]\n\n${text}`
      : text
    setMessages((prev) => [...prev, { role: 'user', content: userContent }])
    setSending(true)

    try {
      if (pendingFile || compareContext) {
        // Compare mode: use the file-compare endpoint
        const res = await compareWithFile(
          jobId,
          text,
          messages,
          pendingFile ?? undefined,
          compareContext ?? undefined,
          pendingFile?.name,
        )
        setPendingFile(null)
        setCompareContext(res.compare_context)
        setCompareCompany(res.upload_company_name)
        setSending(false)
        streamReply(res.reply)
      } else {
        // Normal single-company chat
        const res = await sendChat(jobId, text, messages)
        setSending(false)
        streamReply(res.reply)
      }
    } catch (err) {
      setSending(false)
      setPendingFile(null)
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error: ${err instanceof Error ? err.message : 'Failed to get response.'}` },
      ])
    }
  }

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
  }

  const clearCompareMode = () => {
    setCompareContext(null)
    setCompareCompany(null)
    setPendingFile(null)
    setMessages([{ role: 'assistant', content: 'Comparison cleared. Ask me anything about this analysis, or upload another PDF to compare.' }])
  }

  const AiAvatar = () => (
    <div className="chat-avatar-ai">
      <Image src="/logo_cropped.png" alt="FinAnalyse" width={22} height={22}
        style={{ objectFit: 'contain', display: 'block', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }} />
    </div>
  )

  return (
    <>
      {open && (
        <div className="chat-panel">
          <div className="chat-header">
            <div className="chat-header-info">
              <span className="chat-header-dot" />
              <div>
                <h4>{compareCompany ? `Comparing with ${compareCompany}` : 'Analysis Chat'}</h4>
                <p>{compareCompany ? 'Side-by-side PDF comparison' : 'Ask questions about this report'}</p>
              </div>
            </div>
            <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
              {compareCompany && (
                <button
                  onClick={clearCompareMode}
                  title="Exit comparison mode"
                  style={{ background: 'none', border: '1px solid rgba(239,68,68,0.4)', borderRadius: 6, padding: '3px 8px', cursor: 'pointer', color: '#ef4444', fontSize: '0.7rem', fontWeight: 700, fontFamily: 'Space Grotesk, sans-serif' }}
                >
                  Clear
                </button>
              )}
              <button className="chat-close" onClick={() => setOpen(false)}><X size={16} /></button>
            </div>
          </div>

          {/* Compare mode banner */}
          {compareCompany && (
            <div style={{ padding: '0.5rem 1rem', background: 'rgba(139,92,246,0.08)', borderBottom: '1px solid rgba(139,92,246,0.2)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <GitCompare size={13} style={{ color: '#8b5cf6', flexShrink: 0 }} />
              <span style={{ fontSize: '0.7rem', color: '#8b5cf6', fontFamily: 'Space Grotesk, sans-serif', fontWeight: 600 }}>
                Comparing extracted financials from <strong>{compareCompany}</strong>
              </span>
            </div>
          )}

          <div className="chat-messages">
            {messages.map((msg, i) => (
              <div key={i} className={`chat-message ${msg.role}`}>
                {msg.role === 'user' ? (
                  <div className="chat-avatar chat-avatar-user">
                    {chatUser?.picture ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={chatUser.picture} alt={chatUser.name} className="chat-avatar-img" referrerPolicy="no-referrer" />
                    ) : (
                      <span>{(chatUser?.name?.[0] || chatUser?.email?.[0] || 'U').toUpperCase()}</span>
                    )}
                  </div>
                ) : (
                  <AiAvatar />
                )}
                <div className="chat-bubble chat-bubble-md">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                </div>
              </div>
            ))}
            {sending && (
              <div className="chat-message assistant">
                <AiAvatar />
                <div className="chat-typing">
                  <span className="typing-dot" /><span className="typing-dot" /><span className="typing-dot" />
                </div>
              </div>
            )}
            {streamingContent !== null && (
              <div className="chat-message assistant">
                <AiAvatar />
                <div className="chat-bubble chat-bubble-md">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{streamingContent}</ReactMarkdown>
                  <span className="chat-cursor" />
                </div>
              </div>
            )}
          </div>

          {/* Pending file badge */}
          {pendingFile && (
            <div style={{ padding: '0.4rem 1rem', background: 'rgba(59,130,246,0.06)', borderTop: '1px solid rgba(59,130,246,0.15)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <FileText size={13} style={{ color: 'var(--accent-primary)', flexShrink: 0 }} />
              <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', fontFamily: 'JetBrains Mono, monospace', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {pendingFile.name}
              </span>
              <button onClick={() => setPendingFile(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: 0, display: 'flex' }}>
                <X size={13} />
              </button>
            </div>
          )}

          <div className="chat-input-area">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf"
              style={{ display: 'none' }}
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) {
                  setPendingFile(f)
                  setCompareContext(null)
                  setCompareCompany(null)
                  // Reset history so the new file's conversation starts clean
                  setMessages([{ role: 'assistant', content: `Ready to compare **${f.name}** with this analysis. What would you like to know?` }])
                }
                e.target.value = ''
              }}
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              title="Upload a second annual report PDF to compare"
              disabled={sending}
              style={{
                background: pendingFile || compareCompany ? 'rgba(139,92,246,0.15)' : 'none',
                border: 'none', cursor: 'pointer', padding: '0 0.3rem',
                color: pendingFile || compareCompany ? '#8b5cf6' : 'var(--text-muted)',
                display: 'flex', alignItems: 'center', flexShrink: 0,
                transition: 'color 0.15s',
              }}
            >
              <Paperclip size={16} />
            </button>
            <textarea
              className="chat-input"
              rows={1}
              placeholder={pendingFile ? `Ask about ${pendingFile.name}...` : compareCompany ? `Ask about ${compareCompany} vs this company...` : 'Ask about margins, DCF, ratios...'}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
            />
            <button className="chat-send" onClick={send} disabled={!input.trim() || sending}>
              {sending ? <Loader2 size={16} className="spin" /> : <Send size={16} />}
            </button>
          </div>

          <p className="chat-notice">
            {compareCompany
              ? `Comparing ${compareCompany} financials with this report. Follow-up questions use cached extraction.`
              : 'Grounded in this analysis only. Upload a PDF to compare two companies.'}
          </p>
        </div>
      )}

      <button className="chat-fab" onClick={() => setOpen((o) => !o)} title="Open Analysis Chat">
        {open ? <X size={22} /> : <MessageSquare size={22} />}
      </button>
    </>
  )
}

// =====================================================
// Sample Report Header (shown to logged-out users viewing a shared report)
// =====================================================
const SampleReportHeader = () => {
  const authUrl = getGoogleAuthUrl()
  return (
    <>
      <header className="header">
        <div className="header-left">
          <Link href="/" className="logo-container">
            <div className="logo-mark">
              <Image
                src="/logo_cropped.png"
                alt="FinAnalyse"
                width={40}
                height={40}
                className="logo-image"
                style={{ objectFit: 'contain', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }}
              />
            </div>
            <div className="logo-text">
              <span className="logo-title">FinAnalyse</span>
              <span className="logo-subtitle">FINANCIAL ADVISORY &amp; ANALYTICS</span>
            </div>
          </Link>

          <div className="header-divider" />

          <span style={{
            fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.1em',
            textTransform: 'uppercase', fontFamily: 'Space Grotesk, sans-serif',
            color: 'var(--accent-cyan)', background: 'rgba(6,182,212,0.1)',
            border: '1px solid rgba(6,182,212,0.25)', borderRadius: '6px',
            padding: '0.2rem 0.6rem',
          }}>
            Sample Report
          </span>
        </div>

        <div className="header-right header-auth">
          <ThemeToggle />
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <a href={authUrl} style={{
              padding: '0.4rem 0.875rem', fontSize: '0.8125rem', fontWeight: 600,
              color: 'var(--text-secondary)', background: 'transparent',
              border: '1px solid var(--border-default)', borderRadius: '8px',
              textDecoration: 'none', fontFamily: 'Space Grotesk, sans-serif',
            }}>
              Sign In
            </a>
            <a href={authUrl} className="btn-primary" style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}>
              Sign Up Free
            </a>
          </div>
        </div>
      </header>

      {/* Conversion banner */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '1rem',
        padding: '0.6rem 1.5rem',
        background: 'linear-gradient(90deg, rgba(59,130,246,0.08) 0%, rgba(6,182,212,0.08) 100%)',
        borderBottom: '1px solid rgba(59,130,246,0.15)',
        flexWrap: 'wrap',
      }}>
        <span style={{
          fontSize: '0.8125rem', color: 'var(--text-secondary)',
          fontFamily: 'DM Sans, sans-serif',
        }}>
          You are viewing a sample analysis.
          <strong style={{ color: 'var(--text-primary)', marginLeft: '0.3rem' }}>
            Sign up free to generate your own institutional-grade financial model from any annual report.
          </strong>
        </span>
        <a href={authUrl} style={{
          padding: '0.3rem 0.875rem', fontSize: '0.75rem', fontWeight: 700,
          color: '#fff', background: 'rgba(59,130,246,0.9)',
          border: '1px solid rgba(59,130,246,0.6)', borderRadius: '6px',
          textDecoration: 'none', fontFamily: 'Space Grotesk, sans-serif',
          whiteSpace: 'nowrap', flexShrink: 0,
        }}>
          Get Started Free
        </a>
      </div>
    </>
  )
}

// =====================================================
// App Header
// =====================================================
const AppHeader = () => {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [dropdownOpen, setDropdownOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)
  const authUrl = getGoogleAuthUrl()

  useEffect(() => {
    handleAuthCallback()
    const token = getToken()
    if (token) {
      fetchCurrentUser().then((u) => { if (u) setUser(u) })
    }
  }, [])

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const handleSignOut = () => {
    removeToken()
    setUser(null)
    setDropdownOpen(false)
  }

  const initial = user?.name?.[0] || user?.email?.[0] || '?'

  return (
    <header className="header">
      <div className="header-left">
        <Link href="/" className="logo-container">
          <div className="logo-mark">
            <Image
              src="/logo_cropped.png"
              alt="FinAnalyse"
              width={40}
              height={40}
              className="logo-image"
              style={{ objectFit: 'contain', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }}
            />
          </div>
          <div className="logo-text">
            <span className="logo-title">FinAnalyse</span>
            <span className="logo-subtitle">FINANCIAL ADVISORY &amp; ANALYTICS</span>
          </div>
        </Link>

        <div className="header-divider" />

        <nav className="nav-tabs">
          <Link href="/analyse" className="nav-tab active">
            <BarChart3 size={18} />
            <span>Analyse</span>
          </Link>
          <Link href="/reports" className="nav-tab">
            <FileText size={18} />
            <span>Reports</span>
          </Link>
        </nav>
      </div>

      <div className="header-right header-auth">
        <ThemeToggle />
        {user ? (
          <div className="user-avatar-wrap" ref={dropdownRef}>
            <button
              className="user-avatar-btn"
              onClick={() => setDropdownOpen((o) => !o)}
              title={user.name || user.email}
            >
              {user.picture ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={user.picture} alt={user.name} className="user-avatar-img" referrerPolicy="no-referrer" />
              ) : (
                <span className="user-avatar-initial">{initial.toUpperCase()}</span>
              )}
            </button>

            {dropdownOpen && (
              <div className="user-dropdown">
                <div className="user-dropdown-header">
                  {user.picture ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={user.picture} alt={user.name} className="user-dropdown-avatar" referrerPolicy="no-referrer" />
                  ) : (
                    <span className="user-dropdown-initial">{initial.toUpperCase()}</span>
                  )}
                  <div>
                    {user.name && <p className="user-dropdown-name">{user.name}</p>}
                    <p className="user-dropdown-email">{user.email}</p>
                  </div>
                </div>
                <div className="user-dropdown-divider" />
                <Link href="/analyse" className="user-dropdown-item" onClick={() => setDropdownOpen(false)}>
                  <BarChart3 size={15} /> New Analysis
                </Link>
                <Link href="/reports" className="user-dropdown-item" onClick={() => setDropdownOpen(false)}>
                  <FileText size={15} /> My Reports
                </Link>
                <div className="user-dropdown-divider" />
                <button className="user-dropdown-item danger" onClick={handleSignOut}>
                  Sign Out
                </button>
              </div>
            )}
          </div>
        ) : (
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <a href={authUrl} style={{
              padding: '0.4rem 0.875rem', fontSize: '0.8125rem', fontWeight: 600,
              color: 'var(--text-secondary)', background: 'transparent',
              border: '1px solid var(--border-default)', borderRadius: '8px',
              textDecoration: 'none', fontFamily: 'Space Grotesk, sans-serif',
            }}>
              Sign In
            </a>
            <a href={authUrl} className="btn-primary" style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}>
              Sign Up
            </a>
          </div>
        )}
      </div>
    </header>
  )
}

// =====================================================
// Red Flags Section
// =====================================================
const RedFlagsSection = ({ flags }: { flags: RedFlag[] }) => {
  if (!flags || flags.length === 0) return null
  return (
    <div style={{
      marginBottom: '1.5rem',
      border: '1px solid rgba(239,68,68,0.25)',
      borderRadius: '12px',
      overflow: 'hidden',
    }}>
      <div style={{
        display: 'flex', alignItems: 'center', gap: '0.5rem',
        padding: '0.6rem 1rem',
        background: 'rgba(239,68,68,0.08)',
        borderBottom: '1px solid rgba(239,68,68,0.15)',
      }}>
        <AlertTriangle size={14} style={{ color: '#ef4444', flexShrink: 0 }} />
        <span style={{
          fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.08em',
          color: '#ef4444', fontFamily: 'Space Grotesk, sans-serif',
          textTransform: 'uppercase',
        }}>
          Red Flags &amp; Alerts ({flags.length})
        </span>
      </div>
      <div style={{ padding: '0.5rem 0' }}>
        {flags.map((flag, i) => {
          const isHigh = flag.severity === 'high'
          return (
            <div key={i} style={{
              display: 'flex', alignItems: 'flex-start', gap: '0.75rem',
              padding: '0.5rem 1rem',
              background: i % 2 === 0 ? 'transparent' : 'rgba(0,0,0,0.04)',
            }}>
              <span style={{
                fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.04em',
                padding: '0.15rem 0.45rem', borderRadius: '4px',
                background: isHigh ? 'rgba(239,68,68,0.15)' : 'rgba(245,158,11,0.15)',
                color: isHigh ? '#ef4444' : '#f59e0b',
                fontFamily: 'JetBrains Mono, monospace',
                flexShrink: 0, marginTop: '1px',
              }}>
                {isHigh ? 'HIGH' : 'MED'}
              </span>
              <span style={{
                fontSize: '0.6375rem', fontWeight: 700, letterSpacing: '0.04em',
                color: 'var(--accent-cyan)', fontFamily: 'JetBrains Mono, monospace',
                flexShrink: 0, marginTop: '1px',
              }}>
                FY{flag.year}
              </span>
              <span style={{
                fontSize: '0.8125rem', color: 'var(--text-secondary)',
                fontFamily: 'DM Sans, sans-serif', lineHeight: 1.4,
              }}>
                {flag.description}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// =====================================================
// Compare Picker Modal
// =====================================================
const ComparePickerModal = ({
  currentJobId,
  onClose,
}: {
  currentJobId: string
  onClose: () => void
}) => {
  const router = useRouter()
  const [reports, setReports] = useState<HistoryEntry[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getHistory()
      .then((all) => {
        setReports(all.filter((r) => r.status === 'done' && r.job_id !== currentJobId))
      })
      .catch(() => setReports([]))
      .finally(() => setLoading(false))
  }, [currentJobId])

  const handleSelect = (targetJobId: string) => {
    router.push(`/compare?ids=${currentJobId},${targetJobId}`)
  }

  return (
    <div
      style={{
        position: 'fixed', inset: 0, zIndex: 9000,
        background: 'rgba(7,10,15,0.75)', backdropFilter: 'blur(4px)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        padding: '1rem',
      }}
      onClick={onClose}
    >
      <div
        style={{
          background: 'var(--preview-modal-bg)',
          border: '1px solid var(--border-default)',
          borderRadius: '16px',
          padding: '1.5rem',
          width: '100%', maxWidth: '480px',
          maxHeight: '70vh', display: 'flex', flexDirection: 'column',
          gap: '1rem',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <GitCompare size={16} style={{ color: 'var(--accent-primary)' }} />
            <span style={{
              fontSize: '0.875rem', fontWeight: 700, fontFamily: 'Space Grotesk, sans-serif',
              color: 'var(--text-primary)', letterSpacing: '0.02em',
            }}>
              Compare with another report
            </span>
          </div>
          <button onClick={onClose} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', display: 'flex', padding: '2px' }}>
            <X size={16} />
          </button>
        </div>

        <div style={{ overflow: 'auto', flex: 1 }}>
          {loading && (
            <div style={{ display: 'flex', justifyContent: 'center', padding: '2rem' }}>
              <Loader2 size={20} className="spin" style={{ color: 'var(--accent-primary)' }} />
            </div>
          )}
          {!loading && reports.length === 0 && (
            <div style={{
              textAlign: 'center', padding: '2rem 1rem',
              color: 'var(--text-muted)', fontSize: '0.875rem', fontFamily: 'DM Sans, sans-serif',
            }}>
              No other completed reports found. Analyse another company first.
            </div>
          )}
          {!loading && reports.map((r) => {
            const years = r.fiscal_years?.length
              ? r.fiscal_years.map((y: string | number) => `FY${y}`).join(', ')
              : null
            const date = r.created_at
              ? new Date(r.created_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
              : null
            return (
              <button
                key={r.job_id}
                onClick={() => handleSelect(r.job_id)}
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.875rem',
                  width: '100%', padding: '0.75rem 0.875rem',
                  marginBottom: '0.5rem',
                  background: 'var(--bg-secondary)', border: '1px solid var(--border-subtle)',
                  borderRadius: '10px', cursor: 'pointer', textAlign: 'left',
                  transition: 'border-color 0.15s, background 0.15s',
                }}
                onMouseEnter={(e) => {
                  (e.currentTarget as HTMLButtonElement).style.borderColor = 'var(--accent-primary)'
                  ;(e.currentTarget as HTMLButtonElement).style.background = 'var(--bg-elevated)'
                }}
                onMouseLeave={(e) => {
                  (e.currentTarget as HTMLButtonElement).style.borderColor = 'var(--border-subtle)'
                  ;(e.currentTarget as HTMLButtonElement).style.background = 'var(--bg-secondary)'
                }}
              >
                <div style={{
                  width: '32px', height: '32px', borderRadius: '8px', flexShrink: 0,
                  background: 'rgba(59,130,246,0.1)', border: '1px solid rgba(59,130,246,0.2)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}>
                  <BarChart3 size={15} style={{ color: 'var(--accent-primary)' }} />
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{
                    fontSize: '0.875rem', fontWeight: 600, fontFamily: 'Space Grotesk, sans-serif',
                    color: 'var(--text-primary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
                  }}>
                    {r.company_name || 'Unnamed Report'}
                  </div>
                  <div style={{ display: 'flex', gap: '0.4rem', marginTop: '0.2rem', flexWrap: 'wrap' }}>
                    {years && (
                      <span style={{
                        fontSize: '0.65rem', fontWeight: 600, fontFamily: 'JetBrains Mono, monospace',
                        color: 'var(--accent-blue)', background: 'rgba(59,130,246,0.1)',
                        borderRadius: '4px', padding: '0.1rem 0.4rem',
                      }}>
                        {years}
                      </span>
                    )}
                    {r.currency && (
                      <span style={{
                        fontSize: '0.65rem', fontWeight: 600, fontFamily: 'JetBrains Mono, monospace',
                        color: '#06b6d4', background: 'rgba(6,182,212,0.1)',
                        borderRadius: '4px', padding: '0.1rem 0.4rem',
                      }}>
                        {r.currency}
                      </span>
                    )}
                  </div>
                </div>
                {date && (
                  <span style={{
                    fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'DM Sans, sans-serif',
                    flexShrink: 0, whiteSpace: 'nowrap',
                  }}>
                    {date}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}

// =====================================================
// Results Banner (shown after analysis completes)
// =====================================================
const ResultsBanner = ({
  status,
  jobId,
  onNewAnalysis,
  isHistoryView,
}: {
  status: JobStatus
  jobId: string
  onNewAnalysis: (() => void) | null
  isHistoryView: boolean
}) => {
  const [copied, setCopied] = useState(false)
  const [showComparePicker, setShowComparePicker] = useState(false)

  const handleShare = () => {
    const url = typeof window !== 'undefined' ? window.location.href : ''
    navigator.clipboard.writeText(url).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }).catch(() => {/* ignore clipboard permission denial */})
  }

  const companyName = status.company_name || 'Analysis'
  const fiscalYears = status.fiscal_years?.length
    ? status.fiscal_years.map((y: string | number) => `FY${y}`).join(', ')
    : null
  const currency = status.currency || null
  const unit = status.unit || null
  const conf = status.metrics?.overall_confidence
  const confPct = conf != null ? Math.round(conf * 100) : null
  const confColor = confPct == null ? null : confPct >= 80 ? '#10b981' : confPct >= 60 ? '#f59e0b' : '#ef4444'
  const confBg   = confPct == null ? null : confPct >= 80 ? 'rgba(16,185,129,0.1)' : confPct >= 60 ? 'rgba(245,158,11,0.1)' : 'rgba(239,68,68,0.1)'
  const confBorder = confPct == null ? null : confPct >= 80 ? 'rgba(16,185,129,0.3)' : confPct >= 60 ? 'rgba(245,158,11,0.3)' : 'rgba(239,68,68,0.3)'

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '1rem 1.5rem',
      marginBottom: '1.5rem',
      background: 'rgba(59,130,246,0.07)',
      border: '1px solid rgba(59,130,246,0.2)',
      borderRadius: '12px',
      gap: '1rem',
      flexWrap: 'wrap',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem', flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div style={{
            width: '8px', height: '8px', borderRadius: '50%',
            background: '#10b981', boxShadow: '0 0 6px #10b981',
            flexShrink: 0,
          }} />
          <span style={{ fontSize: '1.0625rem', fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'Space Grotesk, sans-serif', letterSpacing: '-0.01em' }}>
            {companyName}
          </span>
        </div>
        <div style={{ width: '1px', height: '18px', background: 'rgba(255,255,255,0.12)', flexShrink: 0 }} />
        <div style={{ display: 'flex', gap: '0.625rem', flexWrap: 'wrap' }}>
          {fiscalYears && (
            <span style={{
              fontSize: '0.75rem', fontWeight: 600, letterSpacing: '0.04em',
              color: 'var(--accent-blue)', background: 'rgba(59,130,246,0.12)',
              border: '1px solid rgba(59,130,246,0.25)', borderRadius: '6px',
              padding: '0.25rem 0.625rem', fontFamily: 'JetBrains Mono, monospace',
            }}>
              {fiscalYears}
            </span>
          )}
          {currency && (
            <span style={{
              fontSize: '0.75rem', fontWeight: 600, letterSpacing: '0.04em',
              color: '#06b6d4', background: 'rgba(6,182,212,0.1)',
              border: '1px solid rgba(6,182,212,0.25)', borderRadius: '6px',
              padding: '0.25rem 0.625rem', fontFamily: 'JetBrains Mono, monospace',
            }}>
              {currency}
            </span>
          )}
          {unit && (
            <span style={{
              fontSize: '0.75rem', fontWeight: 600, letterSpacing: '0.04em',
              color: '#8b5cf6', background: 'rgba(139,92,246,0.1)',
              border: '1px solid rgba(139,92,246,0.25)', borderRadius: '6px',
              padding: '0.25rem 0.625rem', fontFamily: 'JetBrains Mono, monospace',
            }}>
              {unit}
            </span>
          )}
          {confPct != null && (
            <span title="Extraction confidence score — how reliably key figures were parsed from the PDF" style={{
              fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.04em',
              color: confColor!, background: confBg!,
              border: `1px solid ${confBorder!}`, borderRadius: '6px',
              padding: '0.25rem 0.625rem', fontFamily: 'JetBrains Mono, monospace',
              cursor: 'default',
            }}>
              {confPct}% confidence
            </span>
          )}
        </div>
      </div>
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
        <button
          onClick={handleShare}
          title="Copy shareable link"
          style={{
            display: 'flex', alignItems: 'center', gap: '0.4rem',
            padding: '0.5rem 0.875rem', fontSize: '0.8125rem', fontWeight: 600,
            color: copied ? '#10b981' : 'var(--text-secondary)',
            background: copied ? 'rgba(16,185,129,0.1)' : 'var(--glass-bg)',
            border: `1px solid ${copied ? 'rgba(16,185,129,0.4)' : 'var(--border-default)'}`,
            borderRadius: '8px', cursor: 'pointer', transition: 'all 0.15s ease',
            whiteSpace: 'nowrap', fontFamily: 'Space Grotesk, sans-serif',
          }}
        >
          {copied ? <Check size={14} /> : <Share2 size={14} />}
          {copied ? 'Copied!' : 'Share'}
        </button>
        {!isHistoryView && (
          <button
            onClick={() => setShowComparePicker(true)}
            title="Compare with another report"
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem',
              padding: '0.5rem 0.875rem', fontSize: '0.8125rem', fontWeight: 600,
              color: 'var(--accent-cyan)', background: 'rgba(6,182,212,0.08)',
              border: '1px solid rgba(6,182,212,0.3)', borderRadius: '8px',
              cursor: 'pointer', transition: 'all 0.15s ease',
              whiteSpace: 'nowrap', fontFamily: 'Space Grotesk, sans-serif',
            }}
          >
            <GitCompare size={14} />
            Compare
          </button>
        )}
        {onNewAnalysis && <button
          onClick={onNewAnalysis}
          style={{
            display: 'flex', alignItems: 'center', gap: '0.4rem',
            padding: '0.5rem 1.1rem', fontSize: '0.8125rem', fontWeight: 700,
            color: '#fff', background: 'rgba(59,130,246,0.85)',
            border: '1px solid rgba(59,130,246,0.6)', borderRadius: '8px',
            cursor: 'pointer', transition: 'all 0.15s ease', whiteSpace: 'nowrap',
            fontFamily: 'Space Grotesk, sans-serif',
            boxShadow: '0 0 12px rgba(59,130,246,0.3)',
          }}
          onMouseEnter={(e) => {
            (e.currentTarget as HTMLButtonElement).style.background = 'rgba(59,130,246,1)'
            ;(e.currentTarget as HTMLButtonElement).style.boxShadow = '0 0 18px rgba(59,130,246,0.5)'
          }}
          onMouseLeave={(e) => {
            (e.currentTarget as HTMLButtonElement).style.background = 'rgba(59,130,246,0.85)'
            ;(e.currentTarget as HTMLButtonElement).style.boxShadow = '0 0 12px rgba(59,130,246,0.3)'
          }}
        >
          <Activity size={14} />
          New Analysis
        </button>}
      </div>

      {showComparePicker && (
        <ComparePickerModal
          currentJobId={jobId}
          onClose={() => setShowComparePicker(false)}
        />
      )}
    </div>
  )
}

// =====================================================
// Main Analyse Page
// =====================================================
type PageState = 'idle' | 'running' | 'done' | 'error'

function AnalysePageInner() {
  const searchParams = useSearchParams()
  const requestedJobId = searchParams.get('job_id')
  const isHistoryView = Boolean(requestedJobId)
  const [files, setFiles] = useState<FileItem[]>([])
  const [config, setConfig] = useState<Config>({
    companyName: '',
    fiscalYears: '',
    currency: 'USD',
    units: 'Millions',
    ticker: '',
  })

  const [isDetecting, setIsDetecting] = useState(false)
  const detectedFilesRef = useRef<Set<string>>(new Set())
  const cancelDetectionRef = useRef(false)

  const handleCancelDetection = () => {
    cancelDetectionRef.current = true
    setIsDetecting(false)
  }

  const [pageState, setPageState] = useState<PageState>('idle')
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null)
  const [errorMsg, setErrorMsg] = useState('')
  const pollRef = useRef<NodeJS.Timeout | null>(null)
  const recommendations = buildRecommendations(jobStatus)

  // Restore a previous analysis when navigated from the Reports eye icon
  useEffect(() => {
    const fromJobId = requestedJobId
    if (!fromJobId) {
      // Navigated to /analyse with no job_id - reset to blank upload state
      if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
      setPageState('idle')
      setJobId(null)
      setJobStatus(null)
      setErrorMsg('')
      return
    }
    setPageState('running')

    // Use getJobDetail (history endpoint) first - it always reads from SQLite
    // and returns company_name/currency/unit reliably for completed jobs.
    // Fall back to pollStatus for jobs that are still running in-memory.
    getJobDetail(fromJobId)
      .then((status) => {
        setJobId(fromJobId)
        setJobStatus(status)
        if (status.status === 'done') {
          setPageState('done')
        } else if (status.status === 'error') {
          setErrorMsg(status.error || status.error_message || 'This analysis failed.')
          setPageState('error')
        } else {
          // Still running - switch to live polling
          pollRef.current = setInterval(async () => {
            try {
              const s = await pollStatus(fromJobId)
              setJobStatus(s)
              if (s.status === 'done') { stopPolling(); setPageState('done') }
              else if (s.status === 'error') {
                stopPolling()
                setErrorMsg(s.error || s.error_message || 'An unknown error occurred.')
                setPageState('error')
              }
            } catch { /* ignore transient poll errors */ }
          }, 2000)
        }
      })
      .catch(() => {
        // History lookup failed - show an error rather than silently going blank
        setErrorMsg('Could not load this analysis. It may have been deleted.')
        setPageState('error')
      })
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestedJobId])

  // Auto-detect company name + fiscal years when new PDFs are added
  useEffect(() => {
    const newPdfs = files.filter(
      (item) =>
        item.file.type === 'application/pdf' &&
        !detectedFilesRef.current.has(item.file.name + item.file.size)
    )
    if (newPdfs.length === 0) return

    newPdfs.forEach((item) =>
      detectedFilesRef.current.add(item.file.name + item.file.size)
    )

    cancelDetectionRef.current = false
    setIsDetecting(true)
    Promise.all(newPdfs.map((item) => autoDetect(item.file)))
      .then((results) => {
        // User clicked "Enter manually" while the request was in flight — discard results
        if (cancelDetectionRef.current) return

        const detectedCompany = results.find((r) => r.company_name)?.company_name || ''
        const detectedYears = results.flatMap((r) => r.fiscal_years)

        setConfig((prev) => {
          // Merge detected years with any already in the field
          const existingYears = prev.fiscalYears
            ? prev.fiscalYears.split(',').map((y) => parseInt(y.trim())).filter(Boolean)
            : []
          const merged = Array.from(new Set([...existingYears, ...detectedYears])).sort()
          // Use first non-default detected currency/unit (user can still override)
          const detectedCurrency = results.find((r) => r.currency && r.currency !== 'INR')?.currency
            || results.find((r) => r.currency)?.currency
          const detectedUnit = results.find((r) => r.unit && r.unit !== 'Crores')?.unit
            || results.find((r) => r.unit)?.unit
          return {
            ...prev,
            companyName: prev.companyName || detectedCompany,
            fiscalYears: merged.length ? merged.join(',') : prev.fiscalYears,
            currency: detectedCurrency || prev.currency,
            units: detectedUnit || prev.units,
          }
        })
      })
      .catch(() => {/* silent - user can fill manually */})
      .finally(() => { if (!cancelDetectionRef.current) setIsDetecting(false) })
  }, [files])

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }

  useEffect(() => () => stopPolling(), [])

  const runAnalysis = async () => {
    if (!files.length) return
    setPageState('running')
    setErrorMsg('')
    setJobStatus(null)

    try {
      const fd = new FormData()
      files.forEach((item) => fd.append('files', item.file))
      if (config.companyName) fd.append('company', config.companyName)
      if (config.ticker) fd.append('ticker', config.ticker)
      if (config.fiscalYears) fd.append('years', config.fiscalYears)
      fd.append('currency', config.currency)
      fd.append('unit', config.units)

      const { job_id } = await startAnalysis(fd)
      setJobId(job_id)

      pollRef.current = setInterval(async () => {
        try {
          const status = await pollStatus(job_id)
          setJobStatus(status)
          if (status.status === 'done') {
            stopPolling()
            setPageState('done')
          } else if (status.status === 'error') {
            stopPolling()
            setErrorMsg(status.error || status.error_message || 'An unknown error occurred.')
            setPageState('error')
          }
        } catch (err) {
          console.error('Polling error', err)
        }
      }, 2000)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to start analysis.')
      setPageState('error')
    }
  }

  const handleNewAnalysis = () => {
    stopPolling()
    setPageState('idle')
    setJobId(null)
    setJobStatus(null)
    setErrorMsg('')
    setFiles([])
    setConfig({ companyName: '', fiscalYears: '', currency: 'USD', units: 'Millions', ticker: '' })
    detectedFilesRef.current = new Set()
  }

  const showSidebar = !isHistoryView && pageState !== 'done'
  const isSampleView = isHistoryView && !getToken()

  return (
    <>
      {isSampleView ? <SampleReportHeader /> : <AppHeader />}

      <div className={`analyse-page${isHistoryView || pageState === 'done' ? ' report-view' : ''}`}>
        {showSidebar && (
          <aside className="sidebar">
            <FileUpload files={files} setFiles={setFiles} />
            <ConfigPanel
              config={config}
              setConfig={setConfig}
              onRun={runAnalysis}
              isRunning={pageState === 'running'}
              isDetecting={isDetecting}
              hasFiles={files.length > 0}
              onCancelDetection={handleCancelDetection}
            />
          </aside>
        )}

        {/* Main */}
        <main className="main-content">
          {pageState === 'idle' && <EmptyMain />}

          {pageState === 'running' && (
            <PipelineProgress status={jobStatus} />
          )}

          {pageState === 'done' && jobStatus && jobId && (
            <>
              <ResultsBanner
                status={jobStatus}
                jobId={jobId}
                onNewAnalysis={isHistoryView ? null : handleNewAnalysis}
                isHistoryView={isHistoryView}
              />
              {jobStatus.metrics && (
                <MetricsGrid metrics={jobStatus.metrics} unit={jobStatus.unit} currency={jobStatus.currency} />
              )}
              {jobStatus.metrics?.red_flags && jobStatus.metrics.red_flags.length > 0 && (
                <RedFlagsSection flags={jobStatus.metrics.red_flags} />
              )}
              <AnalysisHeader status={jobStatus} jobId={jobId} />
              <RecommendationsSection recs={recommendations} />
            </>
          )}

          {pageState === 'error' && <ErrorCard message={errorMsg} onRetry={!isHistoryView ? handleNewAnalysis : undefined} />}
        </main>
      </div>

      {/* Chat FAB - only when analysis is done */}
      {pageState === 'done' && jobId && <ChatWidget jobId={jobId} />}
    </>
  )
}

export default function AnalysePage() {
  return (
    <Suspense>
      <AnalysePageInner />
    </Suspense>
  )
}
