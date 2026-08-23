import React, { useState, useCallback, useEffect, useRef } from "react";
import { BrowserRouter, Routes, Route, NavLink, useLocation } from "react-router-dom";
import { 
  Upload, FileText, Download, AlertTriangle, TrendingUp, 
  DollarSign, PieChart, Search, ChevronDown, Check,
  X, BarChart3, FileSpreadsheet, Eye,
  Trash2, Info, Loader2, TrendingDown, Activity
} from "lucide-react";
import "./App.css";

// Animated Counter Component
const AnimatedCounter = ({ value, suffix = "", prefix = "", duration = 2000 }) => {
  const [count, setCount] = useState(0);
  const countRef = useRef(null);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting) {
          let start = 0;
          const end = parseFloat(value);
          const increment = end / (duration / 16);
          const timer = setInterval(() => {
            start += increment;
            if (start >= end) {
              setCount(end);
              clearInterval(timer);
            } else {
              setCount(start);
            }
          }, 16);
        }
      },
      { threshold: 0.5 }
    );

    if (countRef.current) observer.observe(countRef.current);
    return () => observer.disconnect();
  }, [value, duration]);

  return (
    <span ref={countRef} className="animated-counter">
      {prefix}{count.toFixed(value % 1 !== 0 ? 1 : 0)}{suffix}
    </span>
  );
};

// Dot Matrix Animation Component
const DotMatrix = ({ rows = 5, cols = 8, animated = true }) => {
  const colors = ['var(--accent-green)', 'var(--accent-orange)', 'var(--accent-purple)', 'var(--text-muted)'];
  
  return (
    <div className="dot-matrix">
      {[...Array(rows)].map((_, row) => (
        <div key={row} className="dot-row">
          {[...Array(cols)].map((_, col) => (
            <span 
              key={col} 
              className={`dot ${animated ? 'animated' : ''}`}
              style={{ 
                backgroundColor: colors[Math.floor(Math.random() * colors.length)],
                animationDelay: `${(row * cols + col) * 0.05}s`
              }}
            />
          ))}
        </div>
      ))}
    </div>
  );
};

// Mini Sparkline Chart
const Sparkline = ({ data, color = "var(--accent-green)", height = 40 }) => {
  const max = Math.max(...data);
  const min = Math.min(...data);
  const range = max - min || 1;
  
  const points = data.map((val, i) => {
    const x = (i / (data.length - 1)) * 100;
    const y = height - ((val - min) / range) * height;
    return `${x},${y}`;
  }).join(' ');

  return (
    <svg className="sparkline" viewBox={`0 0 100 ${height}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id={`gradient-${color.replace(/[^a-z]/gi, '')}`} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={color} stopOpacity="0.3" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polyline
        className="sparkline-fill"
        points={`0,${height} ${points} 100,${height}`}
        fill={`url(#gradient-${color.replace(/[^a-z]/gi, '')})`}
      />
      <polyline
        className="sparkline-line"
        points={points}
        fill="none"
        stroke={color}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
};

// Logo Component - Cropped PNG with CSS blend
const Logo = ({ size = 44 }) => (
  <div className="logo-mark" style={{ height: size }}>
    <img 
      src="/logo_cropped.png" 
      alt="FinAnalyse" 
      className="logo-image"
      style={{ height: size, width: 'auto', objectFit: 'contain' }} 
    />
  </div>
);

// Navigation Header - Professional
const Header = () => {
  return (
    <header className="header" data-testid="main-header">
      <div className="header-left">
        <div className="logo-container">
          <Logo size={46} />
          <div className="logo-text">
            <span className="logo-title">FinAnalyse</span>
            <span className="logo-subtitle">FINANCIAL ADVISORY & ANALYTICS</span>
          </div>
        </div>
        <div className="header-divider"></div>
        <nav className="nav-tabs">
          <NavLink 
            to="/" 
            className={({ isActive }) => `nav-tab ${isActive ? 'active' : ''}`}
            data-testid="nav-analyse"
          >
            <BarChart3 size={18} />
            <span>Analyse</span>
          </NavLink>
          <NavLink 
            to="/reports" 
            className={({ isActive }) => `nav-tab ${isActive ? 'active' : ''}`}
            data-testid="nav-reports"
          >
            <FileText size={18} />
            <span>Reports</span>
          </NavLink>
        </nav>
      </div>
      <div className="header-right">
        <div className="live-indicator" data-testid="live-indicator">
          <span className="live-dot"></span>
          <span>Live</span>
        </div>
      </div>
    </header>
  );
};

// Animated Metrics Card
const MetricsCard = ({ title, metrics, chart }) => (
  <div className="metrics-card animate-on-scroll">
    <div className="metrics-header">
      <span className="metrics-title">{title}</span>
      <span className="metrics-dots">•••</span>
    </div>
    <div className="metrics-body">
      {metrics.map((metric, i) => (
        <div key={i} className="metric-item">
          <span className={`metric-trend ${metric.trend}`}>
            {metric.trend === 'up' ? <TrendingUp size={14} /> : <TrendingDown size={14} />}
          </span>
          <span className="metric-value">
            <AnimatedCounter value={metric.value} suffix="%" />
          </span>
          <span className="metric-label">{metric.label}</span>
        </div>
      ))}
    </div>
    {chart && (
      <div className="metrics-chart">
        <Sparkline data={chart} color={metrics[0]?.trend === 'up' ? 'var(--accent-green)' : 'var(--accent-orange)'} />
      </div>
    )}
  </div>
);

// File Upload Component
const FileUpload = ({ files, setFiles }) => {
  const [isDragging, setIsDragging] = useState(false);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setIsDragging(false);
    const droppedFiles = Array.from(e.dataTransfer.files);
    const validFiles = droppedFiles.filter(f => 
      f.type === 'application/pdf' || f.type === 'application/json'
    );
    setFiles(prev => [...prev, ...validFiles.map(f => ({ file: f, progress: 100 }))]);
  }, [setFiles]);

  const handleFileSelect = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles(prev => [...prev, ...selectedFiles.map(f => ({ file: f, progress: 100 }))]);
  };

  const removeFile = (index) => {
    setFiles(prev => prev.filter((_, i) => i !== index));
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  return (
    <div className="upload-section" data-testid="upload-section">
      <h3 className="section-label">UPLOAD FILES</h3>
      
      <div 
        className={`upload-dropzone ${isDragging ? 'dragging' : ''}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => document.getElementById('file-input').click()}
        data-testid="upload-dropzone"
      >
        <input 
          id="file-input"
          type="file" 
          multiple 
          accept=".pdf,.json"
          onChange={handleFileSelect}
          style={{ display: 'none' }}
        />
        <div className="upload-icon-wrapper">
          <Upload className="upload-icon" />
          <div className="upload-pulse"></div>
        </div>
        <p className="upload-text">Click to upload or drag & drop</p>
        <p className="upload-hint">PDF · JSON · Up to 1 GB per file</p>
      </div>

      {files.length > 0 && (
        <div className="file-list" data-testid="file-list">
          {files.map((item, index) => (
            <div key={index} className="file-item" style={{ animationDelay: `${index * 0.1}s` }} data-testid={`file-item-${index}`}>
              <div className="file-icon pdf">
                <FileText size={18} />
              </div>
              <div className="file-info">
                <span className="file-name">{item.file.name}</span>
                <span className="file-size">{formatFileSize(item.file.size)}</span>
              </div>
              <button 
                className="file-remove"
                onClick={() => removeFile(index)}
                data-testid={`remove-file-${index}`}
              >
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
  );
};

// Configuration Panel
const ConfigPanel = ({ config, setConfig }) => {
  return (
    <div className="config-section" data-testid="config-section">
      <h3 className="section-label">CONFIGURATION</h3>
      
      <div className="config-field">
        <label>COMPANY NAME</label>
        <input 
          type="text"
          value={config.companyName}
          onChange={(e) => setConfig(prev => ({ ...prev, companyName: e.target.value }))}
          placeholder="Enter company name..."
          className="config-input"
          data-testid="company-name-input"
        />
      </div>

      <div className="config-field">
        <label>
          FISCAL YEARS
          <span className="label-hint">{config.fiscalYears || '2016-2025'}</span>
        </label>
        <input 
          type="text"
          value={config.fiscalYears}
          onChange={(e) => setConfig(prev => ({ ...prev, fiscalYears: e.target.value }))}
          placeholder="2022,2023,2024"
          className="config-input"
          data-testid="fiscal-years-input"
        />
      </div>

      <div className="config-row">
        <div className="config-field half">
          <label>CURRENCY</label>
          <select 
            value={config.currency}
            onChange={(e) => setConfig(prev => ({ ...prev, currency: e.target.value }))}
            className="config-select"
            data-testid="currency-select"
          >
            <option value="USD">USD — Dollar</option>
            <option value="INR">INR — Rupee</option>
            <option value="EUR">EUR — Euro</option>
            <option value="GBP">GBP — Pound</option>
          </select>
        </div>
        <div className="config-field half">
          <label>UNITS</label>
          <select 
            value={config.units}
            onChange={(e) => setConfig(prev => ({ ...prev, units: e.target.value }))}
            className="config-select"
            data-testid="units-select"
          >
            <option value="Millions">Millions</option>
            <option value="Crores">Crores</option>
            <option value="Billions">Billions</option>
          </select>
        </div>
      </div>

      <button className="run-analysis-btn" data-testid="run-analysis-btn">
        <Activity size={18} />
        <span>Run Analysis</span>
        <div className="btn-shine"></div>
      </button>
    </div>
  );
};

// Downloads Section with 3D Card Effect
const DownloadsSection = ({ analysisComplete }) => {
  if (!analysisComplete) return null;

  return (
    <div className="downloads-section animate-on-scroll" data-testid="downloads-section">
      <h3 className="section-label">DOWNLOADS</h3>
      <div className="download-cards">
        <div className="download-card card-3d" data-testid="download-report">
          <div className="card-inner">
            <div className="download-preview word">
              <FileText size={32} />
            </div>
            <div className="download-info">
              <span className="download-type">WORD REPORT</span>
              <span className="download-title">AI Analysis Report</span>
              <span className="download-desc">7-section investment commentary</span>
            </div>
            <button className="download-btn">
              <Download size={16} />
            </button>
          </div>
          <div className="card-glow"></div>
        </div>
        <div className="download-card card-3d" data-testid="download-excel">
          <div className="card-inner">
            <div className="download-preview excel">
              <FileSpreadsheet size={32} />
            </div>
            <div className="download-info">
              <span className="download-type">EXCEL MODEL</span>
              <span className="download-title">Financial Model</span>
              <span className="download-desc">IS · BS · CF · Ratios · DCF · DDM</span>
            </div>
            <button className="download-btn">
              <Download size={16} />
            </button>
          </div>
          <div className="card-glow"></div>
        </div>
      </div>
    </div>
  );
};

// Priority Badge Component
const PriorityBadge = ({ priority }) => {
  const config = {
    HIGH: { color: '#ef4444', bg: 'rgba(239, 68, 68, 0.15)', border: 'rgba(239, 68, 68, 0.3)' },
    MEDIUM: { color: '#f97316', bg: 'rgba(249, 115, 22, 0.15)', border: 'rgba(249, 115, 22, 0.3)' },
    LOW: { color: '#71717a', bg: 'rgba(113, 113, 122, 0.15)', border: 'rgba(113, 113, 122, 0.3)' }
  };
  
  const style = config[priority] || config.MEDIUM;
  
  return (
    <span 
      className="priority-badge"
      style={{ color: style.color, backgroundColor: style.bg, borderColor: style.border }}
      data-testid={`priority-${priority.toLowerCase()}`}
    >
      {priority}
    </span>
  );
};

// Recommendations Section
const RecommendationsSection = ({ analysisComplete }) => {
  if (!analysisComplete) return null;

  const recommendations = [
    {
      priority: 'HIGH',
      title: 'Investigate 2025 EBIT Collapse Before Adding Exposure',
      description: 'The $962M year-on-year EBIT decline (from $4.27B in 2024 to $3.31B in 2025) is irreconcilable with the 60.1% gross margin and $3.63B FCF.',
      icon: AlertTriangle
    },
    {
      priority: 'HIGH',
      title: 'Stress-Test Refinancing Risk on $7.99B Debt Stack',
      description: 'With net debt of $6.7B, total equity of only $365M (D/E of 21.9x), and interest expense elevated at $267M in 2025.',
      icon: TrendingUp
    },
    {
      priority: 'MEDIUM',
      title: 'Quantify Emerging Market FX Drag on Reported Revenue',
      description: 'Revenue grew only 1.4% in 2025 ($20.10B to $20.38B) versus 3.3% in 2024, with significant exposure to Argentina, Brazil, and Nigeria.',
      icon: DollarSign
    },
    {
      priority: 'MEDIUM',
      title: 'Monitor Working Capital Deterioration as Liquidity Signal',
      description: 'Working capital swung from +$538M in 2023 to -$1.14B in 2025, a $1.68B deterioration in two years.',
      icon: PieChart
    }
  ];

  return (
    <div className="recommendations-section animate-on-scroll" data-testid="recommendations-section">
      <h3 className="section-label">RECOMMENDED NEXT STEPS</h3>
      <div className="recommendations-list">
        {recommendations.map((rec, index) => (
          <div 
            key={index} 
            className="recommendation-card"
            style={{ animationDelay: `${index * 0.1}s` }}
            data-testid={`recommendation-${index}`}
          >
            <div className="rec-header">
              <PriorityBadge priority={rec.priority} />
              <h4 className="rec-title">{rec.title}</h4>
            </div>
            <p className="rec-description">{rec.description}</p>
            <div className="rec-progress">
              <div className="progress-bar" style={{ width: `${Math.random() * 40 + 20}%` }}></div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

// Analysis Complete Header with animated metrics
const AnalysisHeader = ({ companyName, analysisComplete }) => {
  if (!analysisComplete) return null;

  return (
    <div className="analysis-header animate-on-scroll" data-testid="analysis-header">
      <div className="analysis-status">
        <div className="status-icon success">
          <Check size={28} />
          <div className="status-pulse"></div>
        </div>
        <div className="status-text">
          <h2>{companyName} — Analysis Complete</h2>
          <p>Investment-grade analysis ready</p>
        </div>
      </div>
      
      {/* Quick Stats Row */}
      <div className="quick-stats">
        <div className="stat-item">
          <span className="stat-value"><AnimatedCounter value={60.1} suffix="%" /></span>
          <span className="stat-label">Gross Margin</span>
          <Sparkline data={[55, 57, 58, 56, 59, 60.1]} color="var(--accent-green)" height={30} />
        </div>
        <div className="stat-item">
          <span className="stat-value"><AnimatedCounter value={3.63} prefix="$" suffix="B" /></span>
          <span className="stat-label">Free Cash Flow</span>
          <Sparkline data={[2.8, 3.1, 2.9, 3.4, 3.2, 3.63]} color="var(--accent-green)" height={30} />
        </div>
        <div className="stat-item negative">
          <span className="stat-value"><AnimatedCounter value={21.9} suffix="x" /></span>
          <span className="stat-label">Debt/Equity</span>
          <Sparkline data={[12, 14, 16, 18, 20, 21.9]} color="var(--accent-orange)" height={30} />
        </div>
        <div className="stat-item">
          <span className="stat-value"><AnimatedCounter value={20.38} prefix="$" suffix="B" /></span>
          <span className="stat-label">Revenue</span>
          <Sparkline data={[18.5, 19.2, 19.8, 20.1, 20.1, 20.38]} color="var(--accent-purple)" height={30} />
        </div>
      </div>
    </div>
  );
};

// Timeline Bar Component
const TimelineBar = ({ items }) => (
  <div className="timeline-container">
    <h4 className="timeline-title">ANALYSIS TIMELINE</h4>
    <div className="timeline-bars">
      {items.map((item, i) => (
        <div key={i} className="timeline-item" style={{ animationDelay: `${i * 0.15}s` }}>
          <span className="timeline-label">{item.label}</span>
          <div className="timeline-bar-wrapper">
            <div 
              className="timeline-bar" 
              style={{ 
                width: `${item.value}%`,
                backgroundColor: item.color 
              }}
            >
              <span className="timeline-value">{item.value}</span>
            </div>
          </div>
        </div>
      ))}
    </div>
  </div>
);

// Main Analyse Page
const AnalysePage = () => {
  const [files, setFiles] = useState([]);
  const [config, setConfig] = useState({
    companyName: 'Colgate-Palmolive Company',
    fiscalYears: '2022,2023,2024',
    currency: 'USD',
    units: 'Millions'
  });
  const [analysisComplete] = useState(true);

  const timelineItems = [
    { label: 'Data Extraction', value: 95, color: 'var(--accent-green)' },
    { label: 'Financial Modeling', value: 88, color: 'var(--accent-green)' },
    { label: 'Risk Analysis', value: 72, color: 'var(--accent-orange)' },
    { label: 'AI Recommendations', value: 100, color: 'var(--accent-purple)' },
  ];

  return (
    <div className="analyse-page" data-testid="analyse-page">
      <aside className="sidebar">
        <FileUpload files={files} setFiles={setFiles} />
        <ConfigPanel config={config} setConfig={setConfig} />
        
        {/* Mini Metrics Preview */}
        <div className="sidebar-metrics">
          <h3 className="section-label">QUICK METRICS</h3>
          <DotMatrix rows={4} cols={6} />
        </div>
      </aside>
      <main className="main-content">
        <AnalysisHeader 
          companyName={config.companyName} 
          analysisComplete={analysisComplete} 
        />
        <DownloadsSection analysisComplete={analysisComplete} />
        
        {/* Metrics Dashboard Row */}
        {analysisComplete && (
          <div className="metrics-row">
            <MetricsCard 
              title="PROFITABILITY" 
              metrics={[
                { value: 60.1, label: 'Gross Margin', trend: 'up' },
                { value: 16.2, label: 'Net Margin', trend: 'down' }
              ]}
              chart={[55, 57, 58, 56, 59, 60.1]}
            />
            <MetricsCard 
              title="LIQUIDITY" 
              metrics={[
                { value: 2.8, label: 'Current Ratio', trend: 'up' },
                { value: 1.4, label: 'Quick Ratio', trend: 'up' }
              ]}
              chart={[2.2, 2.4, 2.5, 2.6, 2.7, 2.8]}
            />
            <TimelineBar items={timelineItems} />
          </div>
        )}
        
        <RecommendationsSection analysisComplete={analysisComplete} />
      </main>
    </div>
  );
};

// Status Badge for Reports Table
const StatusBadge = ({ status }) => {
  const config = {
    completed: { color: '#10b981', bg: 'rgba(16, 185, 129, 0.15)', border: 'rgba(16, 185, 129, 0.3)', icon: Check },
    processing: { color: '#3B82F6', bg: 'rgba(59, 130, 246, 0.15)', border: 'rgba(59, 130, 246, 0.3)', icon: Loader2 },
    failed: { color: '#ef4444', bg: 'rgba(239, 68, 68, 0.15)', border: 'rgba(239, 68, 68, 0.3)', icon: X }
  };
  
  const style = config[status] || config.completed;
  const Icon = style.icon;
  
  return (
    <span 
      className="status-badge"
      style={{ color: style.color, backgroundColor: style.bg, borderColor: style.border }}
      data-testid={`status-${status}`}
    >
      <Icon size={12} className={status === 'processing' ? 'spin' : ''} />
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
};

// Financial Reports Page
const ReportsPage = () => {
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [yearFilter, setYearFilter] = useState('');

  const reports = [
    { id: 1, company: 'Colgate-Palmolive Company', status: 'completed', fiscalYears: [2021, 2022, 2023, 2024, 2025], currency: 'USD', units: 'Millions', date: '9 Apr 2026' },
    { id: 2, company: 'Procter & Gamble', status: 'processing', fiscalYears: [2022, 2023, 2024], currency: 'USD', units: 'Billions', date: '8 Apr 2026' },
    { id: 3, company: 'Unilever PLC', status: 'completed', fiscalYears: [2020, 2021, 2022, 2023], currency: 'EUR', units: 'Millions', date: '5 Apr 2026' }
  ];

  const filteredReports = reports.filter(report => {
    if (searchQuery && !report.company.toLowerCase().includes(searchQuery.toLowerCase())) return false;
    if (statusFilter !== 'all' && report.status !== statusFilter) return false;
    if (yearFilter && !report.fiscalYears.some(y => y.toString().includes(yearFilter))) return false;
    return true;
  });

  const clearFilters = () => {
    setSearchQuery('');
    setStatusFilter('all');
    setYearFilter('');
  };

  return (
    <div className="reports-page" data-testid="reports-page">
      <div className="reports-header">
        <h1>Financial Reports</h1>
        <span className="report-count">{filteredReports.length} report{filteredReports.length !== 1 ? 's' : ''}</span>
      </div>

      <div className="filters-bar" data-testid="filters-bar">
        <span className="filter-label">FILTER</span>
        <div className="filter-input-wrapper">
          <Search size={16} />
          <input 
            type="text"
            placeholder="Search company..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="filter-input"
            data-testid="search-input"
          />
        </div>
        <select 
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="filter-select"
          data-testid="status-filter"
        >
          <option value="all">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="failed">Failed</option>
        </select>
        <input 
          type="text"
          placeholder="Year e.g. 20..."
          value={yearFilter}
          onChange={(e) => setYearFilter(e.target.value)}
          className="filter-input small"
          data-testid="year-filter"
        />
        <button className="filter-btn apply" data-testid="apply-filters">Apply</button>
        <button className="filter-btn clear" onClick={clearFilters} data-testid="clear-filters">Clear</button>
      </div>

      <div className="reports-table-wrapper">
        <table className="reports-table" data-testid="reports-table">
          <thead>
            <tr>
              <th>COMPANY</th>
              <th>STATUS</th>
              <th>FISCAL YEARS</th>
              <th>CURRENCY · UNITS</th>
              <th>DATE</th>
              <th>ACTIONS</th>
            </tr>
          </thead>
          <tbody>
            {filteredReports.map((report, index) => (
              <tr 
                key={report.id} 
                style={{ animationDelay: `${index * 0.1}s` }}
                data-testid={`report-row-${report.id}`}
              >
                <td className="company-cell">{report.company}</td>
                <td><StatusBadge status={report.status} /></td>
                <td>
                  <div className="year-pills">
                    {report.fiscalYears.map(year => (
                      <span key={year} className="year-pill">{year}</span>
                    ))}
                  </div>
                </td>
                <td className="currency-cell">{report.currency} · {report.units}</td>
                <td className="date-cell">{report.date}</td>
                <td>
                  <div className="action-buttons">
                    <button className="action-btn primary" disabled={report.status !== 'completed'} data-testid={`download-report-${report.id}`}>
                      <Download size={14} /> Report
                    </button>
                    <button className="action-btn secondary" disabled={report.status !== 'completed'} data-testid={`download-excel-${report.id}`}>
                      <Download size={14} /> Excel
                    </button>
                    <button className="action-btn icon" data-testid={`view-${report.id}`}><Eye size={16} /></button>
                    <button className="action-btn icon danger" data-testid={`delete-${report.id}`}><Trash2 size={16} /></button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filteredReports.length === 0 && (
          <div className="empty-state" data-testid="empty-state">
            <FileText size={48} />
            <h3>No reports found</h3>
            <p>Try adjusting your filters or create a new analysis</p>
          </div>
        )}
      </div>

      <div className="table-footer">
        <span>Showing {filteredReports.length} of {reports.length} reports</span>
      </div>
    </div>
  );
};

// Background Design Component
const BackgroundDesign = () => (
  <div className="background-design" aria-hidden="true">
    <div className="gradient-orb orb-1"></div>
    <div className="gradient-orb orb-2"></div>
    <div className="gradient-orb orb-3"></div>
    <div className="grid-pattern"></div>
    
    {/* Animated particles */}
    <div className="particles">
      {[...Array(20)].map((_, i) => (
        <div 
          key={i} 
          className="particle"
          style={{
            left: `${Math.random() * 100}%`,
            top: `${Math.random() * 100}%`,
            animationDelay: `${Math.random() * 5}s`,
            animationDuration: `${10 + Math.random() * 20}s`
          }}
        />
      ))}
    </div>
    
    {/* Floating geometric shapes */}
    <div className="floating-shapes">
      <div className="geo-shape shape-1"></div>
      <div className="geo-shape shape-2"></div>
      <div className="geo-shape shape-3"></div>
    </div>
  </div>
);

// Main App
function App() {
  return (
    <div className="app" data-testid="app">
      <BackgroundDesign />
      <BrowserRouter>
        <Header />
        <Routes>
          <Route path="/" element={<AnalysePage />} />
          <Route path="/reports" element={<ReportsPage />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
