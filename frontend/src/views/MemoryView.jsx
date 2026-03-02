import { useMemory } from '../hooks/useCodex.js'
import { formatDistanceToNow } from 'date-fns'

const TYPE_ICON = {
  pdf: '📄', md: '📝', txt: '📃', docx: '📋',
  terminal: '⌨️', conversation: '💬', manual: '✏️', jsonl: '⚙️',
}

const SOURCE_TYPES = ['', 'pdf', 'md', 'txt', 'docx', 'terminal', 'conversation', 'manual']

export default function MemoryView() {
  const { items, loading, sourceType, setSourceType, reload, remove } = useMemory()

  return (
    <div className="view-memory">
      <div className="memory-toolbar">
        <select
          className="filter-select"
          value={sourceType}
          onChange={e => setSourceType(e.target.value)}
        >
          <option value="">all types</option>
          {SOURCE_TYPES.filter(Boolean).map(t => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <button className="btn" onClick={reload} disabled={loading}>
          {loading ? <span className="loading-dots"><span/><span/><span/></span> : '↺'} refresh
        </button>
        <span style={{ flex: 1 }} />
        <span style={{ fontSize: 11, color: 'var(--text-dim)' }}>
          {items.length} item{items.length !== 1 ? 's' : ''}
        </span>
      </div>

      <div className="memory-list">
        {loading && items.length === 0 && (
          <div className="empty-state">
            <div className="loading-dots"><span/><span/><span/></div>
          </div>
        )}

        {!loading && items.length === 0 && (
          <div className="empty-state">
            <div className="empty-state-icon">◎</div>
            <div className="empty-state-text">No memories yet</div>
            <div className="empty-state-sub">Drop files into input_data/ or use the Ingest tab to add content</div>
          </div>
        )}

        {items.map(item => (
          <div key={item.id} className="memory-item">
            <div className="memory-item-type">
              {TYPE_ICON[item.source_type] || '📄'}
            </div>
            <div className="memory-item-body">
              <div className="memory-item-source" title={item.source}>
                {item.source.split('/').pop() || item.source}
              </div>
              <div className="memory-item-preview">
                {item.content?.slice(0, 100) || item.summary || '—'}
              </div>
              {item.tags?.length > 0 && (
                <div className="result-tags" style={{ marginTop: 5 }}>
                  {item.tags.slice(0, 4).map(t => (
                    <span key={t} className="tag">{t}</span>
                  ))}
                </div>
              )}
            </div>
            <div className="memory-item-meta">
              <div className="memory-item-time">
                {item.ingested_at
                  ? formatDistanceToNow(new Date(item.ingested_at), { addSuffix: true })
                  : '—'}
              </div>
              <button
                onClick={() => remove(item.id)}
                style={{
                  marginTop: 6,
                  background: 'none',
                  border: '1px solid transparent',
                  color: 'var(--text-dim)',
                  cursor: 'pointer',
                  fontSize: 11,
                  fontFamily: 'var(--font-mono)',
                  padding: '2px 6px',
                  borderRadius: 3,
                  transition: 'all 120ms ease',
                }}
                onMouseEnter={e => {
                  e.target.style.color = 'var(--danger)'
                  e.target.style.borderColor = 'rgba(255,59,92,0.3)'
                }}
                onMouseLeave={e => {
                  e.target.style.color = 'var(--text-dim)'
                  e.target.style.borderColor = 'transparent'
                }}
              >
                del
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
