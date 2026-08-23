'use client'

import { useState, useEffect, useRef, Suspense } from 'react'
import { useSearchParams } from 'next/navigation'
import Link from 'next/link'
import Image from 'next/image'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  GitCompareArrows,
  TrendingUp,
  TrendingDown,
  MessageSquare,
  Send,
  X,
  Loader2,
  AlertTriangle,
  BarChart3,
  FileText,
  DollarSign,
  Percent,
  Activity,
  Wallet,
} from 'lucide-react'
import {
  getJobDetail,
  compareChat,
  fetchCurrentUser,
  getGoogleAuthUrl,
  type JobStatus,
  type ChatMessage,
  type UserProfile,
  type RedFlag,
} from '@/lib/api'
import { handleAuthCallback, getToken, removeToken } from '@/lib/auth'
import ThemeToggle from '@/components/ThemeToggle'

// =====================================================
// Helpers
// =====================================================

function latestValue(arr: (number | null)[] | undefined): number | null {
  if (!arr || arr.length === 0) return null
  for (let i = arr.length - 1; i >= 0; i--) {
    if (arr[i] !== null) return arr[i]
  }
  return null
}

function fmtRevenue(val: number | null): string {
  if (val === null || val === undefined) return 'N/A'
  const abs = Math.abs(val)
  if (abs >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`
  if (abs >= 1_000) return `${(val / 1_000).toFixed(1)}K`
  return val.toFixed(0)
}

function fmtPct(val: number | null): string {
  if (val === null || val === undefined) return 'N/A'
  return `${val.toFixed(1)}%`
}

function fmtRatio(val: number | null): string {
  if (val === null || val === undefined) return 'N/A'
  return `${val.toFixed(2)}x`
}

// =====================================================
// MetricCompareCard
// =====================================================
interface MetricCompareCardProps {
  label: string
  icon: React.ReactNode
  valueA: number | null
  valueB: number | null
  nameA: string
  nameB: string
  fmt: (v: number | null) => string
  subA?: string
  subB?: string
  higherIsBetter?: boolean
}

const MetricCompareCard = ({
  label, icon, valueA, valueB, nameA, nameB, fmt, subA, subB, higherIsBetter = true,
}: MetricCompareCardProps) => {
  const winner: 'A' | 'B' | null =
    valueA !== null && valueB !== null
      ? (higherIsBetter ? (valueA >= valueB ? 'A' : 'B') : (valueA <= valueB ? 'A' : 'B'))
      : null

  const winStyle = {
    background: 'rgba(59,130,246,0.1)',
    border: '1px solid rgba(59,130,246,0.3)',
  }
  const neutralStyle = {
    background: 'rgba(255,255,255,0.03)',
    border: '1px solid var(--border-subtle)',
  }

  return (
    <div className="card" style={{ padding: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.875rem' }}>
        <span style={{ color: 'var(--accent-primary)' }}>{icon}</span>
        <span style={{
          fontFamily: "'Space Grotesk', sans-serif",
          fontSize: '0.7rem',
          fontWeight: 600,
          letterSpacing: '0.08em',
          color: 'var(--text-muted)',
          textTransform: 'uppercase' as const,
        }}>
          {label}
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
        <div style={{ padding: '0.875rem', borderRadius: 8, ...(winner === 'A' ? winStyle : neutralStyle) }}>
          <div style={{
            fontSize: '0.68rem',
            color: 'var(--text-muted)',
            marginBottom: '0.35rem',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap' as const,
          }}>{nameA}</div>
          <div style={{
            fontFamily: "'Space Grotesk', sans-serif",
            fontWeight: 700,
            fontSize: '1.25rem',
            color: winner === 'A' ? 'var(--accent-primary-bright)' : 'var(--text-primary)',
          }}>
            {fmt(valueA)}
          </div>
          {subA && (
            <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>{subA}</div>
          )}
          {winner === 'A' && (
            <TrendingUp size={12} style={{ color: 'var(--accent-primary)', marginTop: '0.3rem' }} />
          )}
          {winner === 'B' && valueA !== null && (
            <TrendingDown size={12} style={{ color: 'var(--text-muted)', marginTop: '0.3rem' }} />
          )}
        </div>

        <div style={{ padding: '0.875rem', borderRadius: 8, ...(winner === 'B' ? winStyle : neutralStyle) }}>
          <div style={{
            fontSize: '0.68rem',
            color: 'var(--text-muted)',
            marginBottom: '0.35rem',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap' as const,
          }}>{nameB}</div>
          <div style={{
            fontFamily: "'Space Grotesk', sans-serif",
            fontWeight: 700,
            fontSize: '1.25rem',
            color: winner === 'B' ? 'var(--accent-primary-bright)' : 'var(--text-primary)',
          }}>
            {fmt(valueB)}
          </div>
          {subB && (
            <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', marginTop: '0.15rem' }}>{subB}</div>
          )}
          {winner === 'B' && (
            <TrendingUp size={12} style={{ color: 'var(--accent-primary)', marginTop: '0.3rem' }} />
          )}
          {winner === 'A' && valueB !== null && (
            <TrendingDown size={12} style={{ color: 'var(--text-muted)', marginTop: '0.3rem' }} />
          )}
        </div>
      </div>
    </div>
  )
}

// =====================================================
// CompanyRedFlags
// =====================================================
const CompanyRedFlags = ({ flags, name }: { flags: RedFlag[]; name: string }) => {
  if (!flags || flags.length === 0) return (
    <div style={{
      padding: '0.625rem 0.875rem',
      background: 'rgba(16,185,129,0.06)',
      border: '1px solid rgba(16,185,129,0.2)',
      borderRadius: 8,
      fontSize: '0.75rem',
      color: '#10b981',
      fontFamily: "'JetBrains Mono', monospace",
    }}>
      No anomalies detected for {name}
    </div>
  )
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
      {flags.map((flag, i) => {
        const isHigh = flag.severity === 'high'
        return (
          <div key={i} style={{
            display: 'flex', alignItems: 'flex-start', gap: '0.5rem',
            padding: '0.5rem 0.75rem',
            background: isHigh ? 'rgba(239,68,68,0.06)' : 'rgba(245,158,11,0.06)',
            border: `1px solid ${isHigh ? 'rgba(239,68,68,0.2)' : 'rgba(245,158,11,0.2)'}`,
            borderRadius: 8,
          }}>
            <span style={{
              fontSize: '0.6rem', fontWeight: 700, letterSpacing: '0.04em',
              padding: '0.1rem 0.35rem', borderRadius: 3,
              background: isHigh ? 'rgba(239,68,68,0.15)' : 'rgba(245,158,11,0.15)',
              color: isHigh ? '#ef4444' : '#f59e0b',
              fontFamily: "'JetBrains Mono', monospace",
              flexShrink: 0, marginTop: '1px',
            }}>
              {isHigh ? 'HIGH' : 'MED'}
            </span>
            <span style={{
              fontSize: '0.6375rem', fontWeight: 700,
              color: 'var(--accent-cyan)',
              fontFamily: "'JetBrains Mono', monospace",
              flexShrink: 0, marginTop: '1px',
            }}>
              FY{flag.year}
            </span>
            <span style={{ fontSize: '0.775rem', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
              {flag.description}
            </span>
          </div>
        )
      })}
    </div>
  )
}

// =====================================================
// AISummaryCard
// =====================================================
interface AISummaryCardProps {
  loading: boolean
  streamingContent: string | null
  finalContent: string
  error: string
  companyA: string
  companyB: string
}

const AISummaryCard = ({ loading, streamingContent, finalContent, error, companyA, companyB }: AISummaryCardProps) => (
  <div className="card" style={{ padding: '1.5rem', marginBottom: '2rem' }}>
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: '0.625rem',
      marginBottom: '1rem',
      flexWrap: 'wrap' as const,
    }}>
      <div className="chat-avatar-ai" style={{ flexShrink: 0 }}>
        <Image src="/logo_cropped.png" alt="FinAnalyse" width={22} height={22} style={{ objectFit: 'contain', display: 'block', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }} />
      </div>
      <span style={{
        fontFamily: "'Space Grotesk', sans-serif",
        fontWeight: 600,
        fontSize: '0.875rem',
        color: 'var(--text-primary)',
      }}>
        AI Comparison Summary
      </span>
      <span style={{
        fontSize: '0.7rem',
        color: 'var(--text-muted)',
        marginLeft: 'auto',
        fontFamily: "'JetBrains Mono', monospace",
      }}>
        {companyA} vs {companyB}
      </span>
    </div>

    {loading && (
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', color: 'var(--text-muted)', fontSize: '0.875rem', padding: '0.5rem 0' }}>
        <Loader2 size={14} className="spin" />
        Generating AI summary...
      </div>
    )}

    {error && !loading && (
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#ef4444', fontSize: '0.875rem' }}>
        <AlertTriangle size={14} />
        {error}
      </div>
    )}

    {streamingContent !== null && (
      <div className="chat-bubble-md" style={{ color: 'var(--text-secondary)', lineHeight: 1.7 }}>
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{streamingContent}</ReactMarkdown>
        <span className="chat-cursor" />
      </div>
    )}

    {finalContent && streamingContent === null && (
      <div className="chat-bubble-md" style={{ color: 'var(--text-secondary)', lineHeight: 1.7 }}>
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{finalContent}</ReactMarkdown>
      </div>
    )}
  </div>
)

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
              style={{ height: 40, width: 'auto', objectFit: 'contain', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }}
            />
          </div>
          <div className="logo-text">
            <span className="logo-title">FinAnalyse</span>
            <span className="logo-subtitle">FINANCIAL ADVISORY &amp; ANALYTICS</span>
          </div>
        </Link>

        <div className="header-divider" />

        <nav className="nav-tabs">
          <Link href="/analyse" className="nav-tab">
            <BarChart3 size={18} />
            <span>Analyse</span>
          </Link>
          <Link href="/reports" className="nav-tab active">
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
          <a href={authUrl} className="btn-primary" style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}>
            Sign In
          </a>
        )}
      </div>
    </header>
  )
}

// =====================================================
// Compare Page Inner
// =====================================================
function ComparePageInner() {
  const searchParams = useSearchParams()
  const rawIds = searchParams.get('ids') ?? ''
  const jobIds = rawIds.split(',').filter(Boolean).slice(0, 2)

  const [jobA, setJobA] = useState<JobStatus | null>(null)
  const [jobB, setJobB] = useState<JobStatus | null>(null)
  const [loadError, setLoadError] = useState('')
  const [loadingJobs, setLoadingJobs] = useState(true)

  const [summaryText, setSummaryText] = useState('')
  const [summaryStreaming, setSummaryStreaming] = useState<string | null>(null)
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [summaryError, setSummaryError] = useState('')
  const summaryStreamRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const [chatOpen, setChatOpen] = useState(false)
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([])
  const [chatInput, setChatInput] = useState('')
  const [chatSending, setChatSending] = useState(false)
  const [chatStreaming, setChatStreaming] = useState<string | null>(null)
  const chatStreamRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const [currentUser, setCurrentUser] = useState<UserProfile | null>(null)

  // Auth + cleanup
  useEffect(() => {
    handleAuthCallback()
    const token = getToken()
    if (token) fetchCurrentUser().then((u) => { if (u) setCurrentUser(u) })
    return () => {
      if (summaryStreamRef.current) clearInterval(summaryStreamRef.current)
      if (chatStreamRef.current) clearInterval(chatStreamRef.current)
    }
  }, [])

  // Load both jobs
  useEffect(() => {
    if (jobIds.length !== 2) {
      setLoadError('Two report IDs are required. Return to Reports and select exactly 2 completed reports.')
      setLoadingJobs(false)
      return
    }
    setLoadingJobs(true)
    setLoadError('')
    Promise.all([getJobDetail(jobIds[0]), getJobDetail(jobIds[1])])
      .then(([a, b]) => {
        if (a.status !== 'done' || b.status !== 'done') {
          setLoadError('Both reports must be in Completed status to compare.')
          return
        }
        setJobA(a)
        setJobB(b)
      })
      .catch((err) => setLoadError(err instanceof Error ? err.message : 'Failed to load report details.'))
      .finally(() => setLoadingJobs(false))
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rawIds])

  // Auto-summary fires once when both jobs load
  useEffect(() => {
    if (!jobA || !jobB || jobIds.length !== 2) return

    setChatMessages([{
      role: 'assistant',
      content: `I can compare ${jobA.company_name || 'Company A'} and ${jobB.company_name || 'Company B'} across revenue, margins, FCF, valuation, and more. What would you like to know?`,
    }])

    setSummaryLoading(true)
    setSummaryError('')
    setSummaryText('')
    setSummaryStreaming(null)

    compareChat(
      jobIds as [string, string],
      'What are the key differences between these two companies? Cover revenue growth, profitability, cash flow generation, balance sheet strength, and key risks.',
      []
    )
      .then((res) => {
        setSummaryLoading(false)
        const full = res.reply
        let idx = 0
        setSummaryStreaming('')
        summaryStreamRef.current = setInterval(() => {
          idx += 5
          setSummaryStreaming(full.slice(0, idx))
          if (idx >= full.length) {
            clearInterval(summaryStreamRef.current!)
            summaryStreamRef.current = null
            setSummaryText(full)
            setSummaryStreaming(null)
          }
        }, 12)
      })
      .catch((err) => {
        setSummaryLoading(false)
        setSummaryError(err instanceof Error ? err.message : 'Failed to generate summary.')
      })
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobA, jobB])

  const sendChatMessage = async () => {
    const text = chatInput.trim()
    if (!text || chatSending || jobIds.length !== 2) return
    setChatInput('')
    const userMsg: ChatMessage = { role: 'user', content: text }
    const history = chatMessages
    setChatMessages((prev) => [...prev, userMsg])
    setChatSending(true)
    try {
      const res = await compareChat(jobIds as [string, string], text, [...history, userMsg])
      setChatSending(false)
      const full = res.reply
      let idx = 0
      setChatStreaming('')
      chatStreamRef.current = setInterval(() => {
        idx += 5
        setChatStreaming(full.slice(0, idx))
        if (idx >= full.length) {
          clearInterval(chatStreamRef.current!)
          chatStreamRef.current = null
          setChatMessages((prev) => [...prev, { role: 'assistant', content: full }])
          setChatStreaming(null)
        }
      }, 12)
    } catch (err) {
      setChatSending(false)
      setChatMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error: ${err instanceof Error ? err.message : 'Failed to get response.'}` },
      ])
    }
  }

  const onChatKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendChatMessage()
    }
  }

  const nameA = jobA?.company_name || 'Company A'
  const nameB = jobB?.company_name || 'Company B'

  const metricsA = jobA?.metrics
  const metricsB = jobB?.metrics

  const chatUserInitial = (currentUser?.name?.[0] || currentUser?.email?.[0] || 'U').toUpperCase()

  return (
    <>
      <AppHeader />

      {/* Background */}
      <div
        style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, pointerEvents: 'none', zIndex: 0 }}
        aria-hidden="true"
      >
        <div className="gradient-orb orb-1" />
        <div className="gradient-orb orb-2" />
        <div className="gradient-orb orb-3" />
        <div className="grid-pattern" />
      </div>

      <main style={{
        position: 'relative',
        zIndex: 1,
        padding: '7rem 2rem 6rem',
        maxWidth: 1200,
        margin: '0 auto',
      }}>
        {/* Page title */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '2rem', flexWrap: 'wrap' as const }}>
          <GitCompareArrows size={24} style={{ color: 'var(--accent-primary)', flexShrink: 0 }} />
          <h1 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: '1.5rem', color: 'var(--text-primary)', margin: 0 }}>
            Compare Reports
          </h1>
          <Link
            href="/reports"
            className="btn-secondary"
            style={{ marginLeft: 'auto', padding: '0.4rem 0.875rem', fontSize: '0.8125rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}
          >
            Back to Reports
          </Link>
        </div>

        {/* Error */}
        {loadError && (
          <div style={{
            padding: '1rem 1.25rem',
            background: 'rgba(239,68,68,0.06)',
            border: '1px solid rgba(239,68,68,0.2)',
            borderRadius: 8,
            color: 'var(--accent-red)',
            fontSize: '0.875rem',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.625rem',
          }}>
            <AlertTriangle size={16} />
            {loadError}
            <Link href="/reports" style={{ marginLeft: 'auto', color: 'var(--accent-primary)', textDecoration: 'underline', fontSize: '0.8125rem' }}>
              Back to Reports
            </Link>
          </div>
        )}

        {/* Loading skeleton */}
        {loadingJobs && !loadError && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="skeleton" style={{ height: 80, borderRadius: 12 }} />
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="skeleton" style={{ height: 130, borderRadius: 12 }} />
              ))}
            </div>
            <div className="skeleton" style={{ height: 200, borderRadius: 12 }} />
          </div>
        )}

        {/* Main content */}
        {!loadingJobs && !loadError && jobA && jobB && (
          <>
            {/* Company header strip */}
            <div className="card" style={{
              display: 'grid',
              gridTemplateColumns: '1fr auto 1fr',
              alignItems: 'center',
              gap: '1.5rem',
              padding: '1.25rem 1.5rem',
              marginBottom: '1.5rem',
            }}>
              <div>
                <div style={{
                  fontSize: '0.68rem',
                  color: 'var(--text-muted)',
                  fontFamily: "'Space Grotesk', sans-serif",
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase' as const,
                  marginBottom: '0.25rem',
                }}>
                  Company A
                </div>
                <div style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: '1.1rem', color: 'var(--text-primary)' }}>
                  {nameA}
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                  {(jobA.fiscal_years ?? []).join(', ')}{jobA.currency ? ` - ${jobA.currency}` : ''}{jobA.unit ? ` ${jobA.unit}` : ''}
                </div>
              </div>

              <div style={{
                width: 36,
                height: 36,
                borderRadius: '50%',
                background: 'rgba(59,130,246,0.15)',
                border: '1px solid rgba(59,130,246,0.3)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}>
                <GitCompareArrows size={16} style={{ color: 'var(--accent-primary)' }} />
              </div>

              <div style={{ textAlign: 'right' as const }}>
                <div style={{
                  fontSize: '0.68rem',
                  color: 'var(--text-muted)',
                  fontFamily: "'Space Grotesk', sans-serif",
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase' as const,
                  marginBottom: '0.25rem',
                }}>
                  Company B
                </div>
                <div style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: '1.1rem', color: 'var(--text-primary)' }}>
                  {nameB}
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                  {(jobB.fiscal_years ?? []).join(', ')}{jobB.currency ? ` - ${jobB.currency}` : ''}{jobB.unit ? ` ${jobB.unit}` : ''}
                </div>
              </div>
            </div>

            {/* Key metrics */}
            <section style={{ marginBottom: '1.5rem' }}>
              <div style={{
                fontFamily: "'Space Grotesk', sans-serif",
                fontSize: '0.7rem',
                fontWeight: 600,
                letterSpacing: '0.1em',
                color: 'var(--text-muted)',
                textTransform: 'uppercase' as const,
                marginBottom: '0.875rem',
              }}>
                Key Metrics (Latest Year)
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
                <MetricCompareCard
                  label="Revenue"
                  icon={<DollarSign size={14} />}
                  valueA={latestValue(metricsA?.revenue)}
                  valueB={latestValue(metricsB?.revenue)}
                  nameA={nameA}
                  nameB={nameB}
                  fmt={fmtRevenue}
                  subA={jobA.unit || undefined}
                  subB={jobB.unit || undefined}
                  higherIsBetter
                />
                <MetricCompareCard
                  label="Margin %"
                  icon={<Percent size={14} />}
                  valueA={latestValue(metricsA?.gross_margin_pct)}
                  valueB={latestValue(metricsB?.gross_margin_pct)}
                  nameA={nameA}
                  nameB={nameB}
                  fmt={fmtPct}
                  higherIsBetter
                />
                <MetricCompareCard
                  label="Free Cash Flow"
                  icon={<Wallet size={14} />}
                  valueA={latestValue(metricsA?.fcf)}
                  valueB={latestValue(metricsB?.fcf)}
                  nameA={nameA}
                  nameB={nameB}
                  fmt={fmtRevenue}
                  subA={jobA.unit || undefined}
                  subB={jobB.unit || undefined}
                  higherIsBetter
                />
                <MetricCompareCard
                  label="Debt / Equity"
                  icon={<Activity size={14} />}
                  valueA={latestValue(metricsA?.debt_equity)}
                  valueB={latestValue(metricsB?.debt_equity)}
                  nameA={nameA}
                  nameB={nameB}
                  fmt={fmtRatio}
                  higherIsBetter={false}
                />
              </div>
            </section>

            {/* Red Flags per company */}
            {(metricsA?.red_flags !== undefined || metricsB?.red_flags !== undefined) && (
              <section style={{ marginBottom: '1.5rem' }}>
                <div style={{
                  fontFamily: "'Space Grotesk', sans-serif",
                  fontSize: '0.7rem', fontWeight: 600, letterSpacing: '0.1em',
                  color: 'var(--text-muted)', textTransform: 'uppercase' as const,
                  marginBottom: '0.875rem', display: 'flex', alignItems: 'center', gap: '0.4rem',
                }}>
                  <AlertTriangle size={12} style={{ color: '#ef4444' }} />
                  Red Flags &amp; Alerts
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                  <div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginBottom: '0.5rem', fontFamily: "'Space Grotesk', sans-serif" }}>{nameA}</div>
                    <CompanyRedFlags flags={metricsA?.red_flags || []} name={nameA} />
                  </div>
                  <div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginBottom: '0.5rem', fontFamily: "'Space Grotesk', sans-serif" }}>{nameB}</div>
                    <CompanyRedFlags flags={metricsB?.red_flags || []} name={nameB} />
                  </div>
                </div>
              </section>
            )}

            {/* AI summary */}
            <AISummaryCard
              loading={summaryLoading}
              streamingContent={summaryStreaming}
              finalContent={summaryText}
              error={summaryError}
              companyA={nameA}
              companyB={nameB}
            />
          </>
        )}
      </main>

      {/* Compare chat panel */}
      {!loadingJobs && !loadError && jobA && jobB && (
        <>
          {chatOpen && (
            <div className="chat-panel">
              <div className="chat-header">
                <div className="chat-header-info">
                  <span className="chat-header-dot" />
                  <div>
                    <h4>Compare Chat</h4>
                    <p>Ask about {nameA} vs {nameB}</p>
                  </div>
                </div>
                <button className="chat-close" onClick={() => setChatOpen(false)}>
                  <X size={16} />
                </button>
              </div>

              <div className="chat-messages">
                {chatMessages.map((msg, i) => (
                  <div key={i} className={`chat-message ${msg.role}`}>
                    {msg.role === 'user' ? (
                      <div className="chat-avatar chat-avatar-user">
                        {currentUser?.picture ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img src={currentUser.picture} alt={currentUser.name} className="chat-avatar-img" referrerPolicy="no-referrer" />
                        ) : (
                          <span>{chatUserInitial}</span>
                        )}
                      </div>
                    ) : (
                      <div className="chat-avatar-ai">
                        <Image src="/logo_cropped.png" alt="FinAnalyse" width={22} height={22} style={{ objectFit: 'contain', display: 'block', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }} />
                      </div>
                    )}
                    <div className="chat-bubble chat-bubble-md">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                    </div>
                  </div>
                ))}

                {chatSending && (
                  <div className="chat-message assistant">
                    <div className="chat-avatar-ai">
                      <Image src="/logo_cropped.png" alt="FinAnalyse" width={22} height={22} style={{ objectFit: 'contain', display: 'block', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }} />
                    </div>
                    <div className="chat-typing">
                      <span className="typing-dot" />
                      <span className="typing-dot" />
                      <span className="typing-dot" />
                    </div>
                  </div>
                )}

                {chatStreaming !== null && (
                  <div className="chat-message assistant">
                    <div className="chat-avatar-ai">
                      <Image src="/logo_cropped.png" alt="FinAnalyse" width={22} height={22} style={{ objectFit: 'contain', display: 'block', filter: 'invert(1) sepia(1) saturate(3) hue-rotate(190deg) brightness(1.2)' }} />
                    </div>
                    <div className="chat-bubble chat-bubble-md">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{chatStreaming}</ReactMarkdown>
                      <span className="chat-cursor" />
                    </div>
                  </div>
                )}
              </div>

              <div className="chat-input-area">
                <textarea
                  className="chat-input"
                  rows={1}
                  placeholder="Compare margins, DCF assumptions, risks..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyDown={onChatKeyDown}
                />
                <button
                  className="chat-send"
                  onClick={sendChatMessage}
                  disabled={!chatInput.trim() || chatSending}
                >
                  {chatSending ? <Loader2 size={16} className="spin" /> : <Send size={16} />}
                </button>
              </div>

              <p className="chat-notice">Grounded in both analyses - no external data.</p>
            </div>
          )}

          <button
            className="chat-fab"
            onClick={() => setChatOpen((o) => !o)}
            title="Open Compare Chat"
          >
            {chatOpen ? <X size={22} /> : <GitCompareArrows size={22} />}
          </button>
        </>
      )}
    </>
  )
}

// =====================================================
// Default export with Suspense boundary
// =====================================================
export default function ComparePage() {
  return (
    <Suspense>
      <ComparePageInner />
    </Suspense>
  )
}
