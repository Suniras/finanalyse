'use client'

import { useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import Image from 'next/image'
import { useRouter } from 'next/navigation'
import {
  Search,
  FileText,
  Trash2,
  Eye,
  Check,
  Loader2,
  X,
  BarChart3,
  RefreshCw,
  GitCompareArrows,
} from 'lucide-react'
import { getHistory, deleteJob, getGoogleAuthUrl, fetchCurrentUser, type HistoryEntry, type UserProfile } from '@/lib/api'
import { handleAuthCallback, getToken, removeToken } from '@/lib/auth'
import PreviewModal, { type PreviewType } from '@/components/PreviewModal'
import ThemeToggle from '@/components/ThemeToggle'

// =====================================================
// Status Badge
// =====================================================
const StatusBadge = ({ status }: { status: string }) => {
  type Cfg = { color: string; bg: string; border: string; Icon: React.ElementType; spin?: boolean }
  const map: Record<string, Cfg> = {
    done: {
      color: '#10b981',
      bg: 'rgba(16,185,129,0.15)',
      border: 'rgba(16,185,129,0.3)',
      Icon: Check,
    },
    running: {
      color: '#3B82F6',
      bg: 'rgba(59,130,246,0.15)',
      border: 'rgba(59,130,246,0.3)',
      Icon: Loader2,
      spin: true,
    },
    queued: {
      color: '#3B82F6',
      bg: 'rgba(59,130,246,0.15)',
      border: 'rgba(59,130,246,0.3)',
      Icon: Loader2,
      spin: true,
    },
    error: {
      color: '#ef4444',
      bg: 'rgba(239,68,68,0.15)',
      border: 'rgba(239,68,68,0.3)',
      Icon: X,
    },
  }
  const cfg = map[status] ?? map.done
  const Icon = cfg.Icon

  const label =
    status === 'done'
      ? 'Completed'
      : status === 'error'
      ? 'Failed'
      : status === 'queued'
      ? 'Queued'
      : 'Processing'

  return (
    <span
      className="status-badge"
      style={{ color: cfg.color, backgroundColor: cfg.bg, borderColor: cfg.border }}
    >
      <Icon size={12} className={cfg.spin ? 'spin' : ''} />
      {label}
    </span>
  )
}

// =====================================================
// App Header (shared)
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
// Format date
// =====================================================
function fmtDate(dateStr?: string): string {
  if (!dateStr) return '-'
  try {
    return new Date(dateStr).toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    })
  } catch {
    return dateStr
  }
}

// =====================================================
// Reports Page
// =====================================================
export default function ReportsPage() {
  const [reports, setReports] = useState<HistoryEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [yearFilter, setYearFilter] = useState('')
  const [deleting, setDeleting] = useState<string | null>(null)
  const [preview, setPreview] = useState<{ jobId: string; type: PreviewType; company: string } | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const router = useRouter()

  const fetchReports = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await getHistory()
      setReports(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load reports')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchReports()
  }, [])

  const handleDelete = async (jobId: string) => {
    if (!confirm('Delete this report? This cannot be undone.')) return
    setDeleting(jobId)
    try {
      await deleteJob(jobId)
      setReports((prev) => prev.filter((r) => r.job_id !== jobId))
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to delete')
    } finally {
      setDeleting(null)
    }
  }

  const clearFilters = () => {
    setSearchQuery('')
    setStatusFilter('all')
    setYearFilter('')
  }

  const toggleSelect = (jobId: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(jobId)) {
        next.delete(jobId)
      } else if (next.size < 2) {
        next.add(jobId)
      }
      return next
    })
  }

  const [compareHint, setCompareHint] = useState('')
  const compareHintTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const handleCompare = () => {
    const ids = Array.from(selectedIds)
    if (ids.length === 2) {
      router.push(`/compare?ids=${ids[0]},${ids[1]}`)
      return
    }
    const msg = ids.length === 0
      ? 'Select 2 completed reports to compare.'
      : 'Select 1 more completed report to compare.'
    setCompareHint(msg)
    if (compareHintTimer.current) clearTimeout(compareHintTimer.current)
    compareHintTimer.current = setTimeout(() => setCompareHint(''), 3000)
  }

  const filtered = reports.filter((r) => {
    if (
      searchQuery &&
      !(r.company_name || '').toLowerCase().includes(searchQuery.toLowerCase())
    ) return false
    if (statusFilter !== 'all' && r.status !== statusFilter) return false
    if (
      yearFilter &&
      !(r.fiscal_years || []).some((y) => String(y).includes(yearFilter))
    ) return false
    return true
  })

  return (
    <>
      <AppHeader />

      {/* Background */}
      <div
        style={{
          position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
          pointerEvents: 'none', zIndex: 0,
        }}
        aria-hidden="true"
      >
        <div className="gradient-orb orb-1" />
        <div className="gradient-orb orb-2" />
        <div className="gradient-orb orb-3" />
        <div className="grid-pattern" />
      </div>

      <div className="reports-page">
        <div className="reports-header">
          <h1>Financial Reports</h1>
          <span className="report-count">
            {filtered.length} report{filtered.length !== 1 ? 's' : ''}
          </span>
          <button
            className="btn-secondary"
            style={{ marginLeft: 'auto', padding: '0.4rem 0.875rem', fontSize: '0.8125rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}
            onClick={fetchReports}
            disabled={loading}
          >
            <RefreshCw size={14} className={loading ? 'spin' : ''} />
            Refresh
          </button>
          <div style={{ position: 'relative' }}>
            <button
              className="btn-primary"
              onClick={handleCompare}
              style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}
            >
              <GitCompareArrows size={14} />
              Compare
              {selectedIds.size < 2 && (
                <span style={{
                  background: 'rgba(255,255,255,0.15)',
                  borderRadius: 10,
                  padding: '0 5px',
                  fontSize: '0.7rem',
                  fontFamily: "'JetBrains Mono', monospace",
                  lineHeight: '1.4',
                }}>
                  {selectedIds.size}/2
                </span>
              )}
            </button>
            {compareHint && (
              <div style={{
                position: 'absolute',
                top: 'calc(100% + 8px)',
                right: 0,
                background: '#1e2535',
                border: '1px solid rgba(59,130,246,0.35)',
                borderRadius: 8,
                padding: '0.5rem 0.875rem',
                fontSize: '0.8125rem',
                color: 'var(--text-secondary)',
                whiteSpace: 'nowrap',
                zIndex: 50,
                boxShadow: '0 4px 20px rgba(0,0,0,0.4)',
              }}>
                <span style={{ color: 'var(--accent-primary)', marginRight: '0.4rem' }}>
                  <GitCompareArrows size={12} style={{ display: 'inline', verticalAlign: 'middle' }} />
                </span>
                {compareHint}
              </div>
            )}
          </div>
          <Link
            href="/analyse"
            className="btn-primary"
            style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}
          >
            New Analysis
          </Link>
        </div>

        {/* Filters */}
        <div className="filters-bar">
          <span className="filter-label">FILTER</span>

          <div className="filter-input-wrapper">
            <Search size={16} />
            <input
              type="text"
              placeholder="Search company..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="filter-input"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="filter-select"
          >
            <option value="all">All Statuses</option>
            <option value="done">Completed</option>
            <option value="running">Processing</option>
            <option value="queued">Queued</option>
            <option value="error">Failed</option>
          </select>

          <div className="filter-input-wrapper">
            <input
              type="text"
              placeholder="Year e.g. 2024"
              value={yearFilter}
              onChange={(e) => setYearFilter(e.target.value)}
              className="filter-input small"
            />
          </div>

          <button className="filter-btn clear" onClick={clearFilters}>
            Clear
          </button>
        </div>

        {/* Error state */}
        {error && (
          <div
            style={{
              padding: '1rem 1.25rem',
              background: 'rgba(239,68,68,0.06)',
              border: '1px solid rgba(239,68,68,0.2)',
              borderRadius: '8px',
              color: 'var(--accent-red)',
              fontSize: '0.875rem',
              marginBottom: '1rem',
            }}
          >
            {error}
          </div>
        )}

        {/* Loading skeleton */}
        {loading && !error && (
          <div className="reports-table-wrapper">
            <div style={{ padding: '2rem', display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
              {[1, 2, 3].map((i) => (
                <div key={i} className="skeleton" style={{ height: 52, borderRadius: 8 }} />
              ))}
            </div>
          </div>
        )}

        {/* Table */}
        {!loading && (
          <div className="reports-table-wrapper">
            <table className="reports-table">
              <thead>
                <tr>
                  <th style={{ width: 40 }}></th>
                  <th>COMPANY</th>
                  <th>STATUS</th>
                  <th>FISCAL YEARS</th>
                  <th>CURRENCY - UNITS</th>
                  <th>DATE</th>
                  <th>ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((report, idx) => (
                  <tr key={report.job_id} style={{ animationDelay: `${idx * 0.05}s` }}>
                    <td style={{ textAlign: 'center' }}>
                      {report.status === 'done' && (
                        <input
                          type="checkbox"
                          checked={selectedIds.has(report.job_id)}
                          onChange={() => toggleSelect(report.job_id)}
                          disabled={!selectedIds.has(report.job_id) && selectedIds.size === 2}
                          style={{ accentColor: 'var(--accent-primary)', width: 16, height: 16, cursor: 'pointer' }}
                        />
                      )}
                    </td>
                    <td className="company-cell">
                      {report.company_name || 'Unknown Company'}
                    </td>
                    <td>
                      <StatusBadge status={report.status} />
                    </td>
                    <td>
                      <div className="year-pills">
                        {(report.fiscal_years || []).length > 0 ? (
                          (report.fiscal_years || []).map((y) => (
                            <span key={y} className="year-pill">{y}</span>
                          ))
                        ) : (
                          <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>-</span>
                        )}
                      </div>
                    </td>
                    <td className="currency-cell">
                      {report.currency ?? '-'} {report.unit ? `- ${report.unit}` : ''}
                    </td>
                    <td className="date-cell">
                      {fmtDate(report.created_at)}
                    </td>
                    <td>
                      <div className="action-buttons">
                        <button
                          className="action-btn primary"
                          style={report.status !== 'done' ? { pointerEvents: 'none', opacity: 0.4 } : {}}
                          title="Preview Word Report"
                          onClick={() => setPreview({ jobId: report.job_id, type: 'word', company: report.company_name || 'Report' })}
                          disabled={report.status !== 'done'}
                        >
                          <Eye size={14} /> Report
                        </button>
                        <button
                          className="action-btn secondary"
                          style={report.status !== 'done' ? { pointerEvents: 'none', opacity: 0.4 } : {}}
                          title="Preview Excel Model"
                          onClick={() => setPreview({ jobId: report.job_id, type: 'excel', company: report.company_name || 'Report' })}
                          disabled={report.status !== 'done'}
                        >
                          <Eye size={14} /> Excel
                        </button>
                        <Link
                          href={`/analyse?job_id=${report.job_id}`}
                          className="action-btn icon"
                          title="View Analysis"
                        >
                          <Eye size={16} />
                        </Link>
                        <button
                          className="action-btn icon danger"
                          onClick={() => handleDelete(report.job_id)}
                          disabled={deleting === report.job_id}
                          title="Delete"
                        >
                          {deleting === report.job_id ? (
                            <Loader2 size={14} className="spin" />
                          ) : (
                            <Trash2 size={16} />
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {filtered.length === 0 && !loading && (
              <div className="empty-state">
                <FileText size={48} />
                <h3>No reports found</h3>
                <p>
                  {reports.length === 0
                    ? 'Upload an annual report PDF to get started.'
                    : 'Try adjusting your filters or clear them to see all reports.'}
                </p>
                {reports.length === 0 && (
                  <Link href="/analyse" className="btn-primary" style={{ marginTop: '0.5rem' }}>
                    New Analysis
                  </Link>
                )}
              </div>
            )}
          </div>
        )}

        <div className="table-footer">
          Showing {filtered.length} of {reports.length} reports
        </div>
      </div>

      {preview && (
        <PreviewModal
          type={preview.type}
          jobId={preview.jobId}
          companyName={preview.company}
          onClose={() => setPreview(null)}
        />
      )}
    </>
  )
}
