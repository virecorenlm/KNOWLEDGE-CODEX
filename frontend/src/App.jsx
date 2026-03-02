import { useState } from 'react'
import { useHealth } from './hooks/useCodex.js'
import QueryView   from './views/QueryView.jsx'
import MemoryView  from './views/MemoryView.jsx'
import IngestView  from './views/IngestView.jsx'
import GraphView   from './views/GraphView.jsx'

const VIEWS = [
  { id: 'query',  label: 'Query',  icon: '◈' },
  { id: 'graph',  label: 'Graph',  icon: '◎' },
  { id: 'memory', label: 'Memory', icon: '≡' },
  { id: 'ingest', label: 'Ingest', icon: '⬆' },
]

export default function App() {
  const [view, setView] = useState('query')
  const { health, memCount, refresh } = useHealth()

  const overall = health?.status || 'connecting'
  const services = health?.services || []

  return (
    <div className="app-shell">

      {/* ── Header ── */}
      <header className="header">
        <div className="header-logo">
          <div className="header-logo-mark" />
          Knowledge-Codex
        </div>

        <div className="header-sep" />

        <div className="header-status">
          {services.map(s => (
            <div key={s.name} className="status-chip" title={s.detail || s.name}>
              <span className={`status-dot ${s.status}`} />
              {s.name}
            </div>
          ))}
          {services.length === 0 && (
            <div className="status-chip">
              <span className="status-dot" />
              connecting…
            </div>
          )}
          <div className="memory-count">
            <span>{memCount.toLocaleString()}</span> memories
          </div>
        </div>
      </header>

      {/* ── Nav ── */}
      <nav className="nav">
        <div className="nav-section-label">Navigate</div>
        {VIEWS.map(v => (
          <div
            key={v.id}
            className={`nav-item ${view === v.id ? 'active' : ''}`}
            onClick={() => setView(v.id)}
          >
            <span className="nav-item-icon">{v.icon}</span>
            {v.label}
          </div>
        ))}

        <div className="nav-section-label" style={{ marginTop: 16 }}>Services</div>
        {services.map(s => (
          <div key={s.name} className="nav-item" style={{ cursor: 'default', fontSize: 11 }}>
            <span className={`status-dot ${s.status}`} style={{ flexShrink: 0 }} />
            <span style={{ flex: 1 }}>{s.name}</span>
          </div>
        ))}

        <div style={{ flex: 1 }} />

        <div style={{
          padding: '12px 8px',
          fontSize: 10,
          color: 'var(--text-dim)',
          fontFamily: 'var(--font-mono)',
          lineHeight: 1.8,
          borderTop: '1px solid var(--border)',
        }}>
          v0.1.0<br />
          <span
            style={{ cursor: 'pointer', color: 'var(--text-muted)' }}
            onClick={refresh}
          >
            ↺ refresh
          </span>
        </div>
      </nav>

      {/* ── Main ── */}
      <main className="main-area">
        {view === 'query'  && <QueryView />}
        {view === 'graph'  && <GraphView />}
        {view === 'memory' && <MemoryView />}
        {view === 'ingest' && <IngestView onIngested={() => setView('memory')} />}
      </main>

    </div>
  )
}
