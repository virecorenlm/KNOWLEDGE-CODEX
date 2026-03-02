import { useRef } from 'react'
import { useQuery } from '../hooks/useCodex.js'
import { formatDistanceToNow } from 'date-fns'

export default function QueryView() {
  const { query, setQuery, results, surface, loading, error, run } = useQuery()
  const inputRef = useRef(null)

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      run(query)
    }
  }

  const typeIcon = {
    pdf: '📄', md: '📝', txt: '📃', docx: '📋',
    terminal: '⌨️', conversation: '💬', manual: '✏️',
  }

  return (
    <div className="view-query">
      <div className="query-bar">
        <div className="query-input-wrap">
          <span className="query-prompt">›</span>
          <input
            ref={inputRef}
            className="query-input"
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={handleKey}
            placeholder="What were you thinking about..."
            autoFocus
          />
        </div>
        <button
          className="btn primary"
          onClick={() => run(query)}
          disabled={loading || !query.trim()}
        >
          {loading
            ? <><span className="loading-dots"><span/><span/><span/></span> searching</>
            : '↵ search'
          }
        </button>
      </div>

      <div className="results-area">
        {/* Surface events — shown FIRST, above results */}
        {surface.length > 0 && surface.map((ev, i) => (
          <div key={i} className="surface-banner">
            <div className="surface-icon">⚡</div>
            <div className="surface-body">
              <div className="surface-label">Connection Surfaced</div>
              <div className="surface-message">{ev.message}</div>
              {ev.content && (
                <div className="surface-snippet">
                  {ev.content.slice(0, 120)}{ev.content.length > 120 ? '…' : ''}
                </div>
              )}
            </div>
          </div>
        ))}

        {/* Error */}
        {error && (
          <div className="ingest-result error">
            ✗ {error}
          </div>
        )}

        {/* Results */}
        {results !== null && (
          <>
            {results.length === 0 ? (
              <div className="empty-state">
                <div className="empty-state-icon">◎</div>
                <div className="empty-state-text">No memories matched</div>
                <div className="empty-state-sub">Try broader terms, or ingest more content first</div>
              </div>
            ) : (
              <>
                <div className="results-meta">
                  {results.length} result{results.length !== 1 ? 's' : ''}
                  {surface.length > 0 && ` · ${surface.length} connection${surface.length !== 1 ? 's' : ''} surfaced`}
                </div>
                {results.map((r, i) => (
                  <div
                    key={r.qdrant_id}
                    className="result-card"
                    style={{ animationDelay: `${i * 40}ms` }}
                  >
                    <div className="result-card-header">
                      <span className="result-score">
                        {(r.score * 100).toFixed(0)}%
                      </span>
                      <span className="result-source" title={r.source}>
                        {typeIcon[r.source_type] || '📄'}&nbsp;
                        {r.source.split('/').pop() || r.source}
                      </span>
                      <span className="result-type">{r.source_type}</span>
                    </div>
                    <div className="result-body">
                      {r.summary && (
                        <div className="result-summary">{r.summary}</div>
                      )}
                      <div className="result-content">{r.content}</div>
                      {r.tags?.length > 0 && (
                        <div className="result-tags">
                          {r.tags.slice(0, 6).map(t => (
                            <span key={t} className="tag">{t}</span>
                          ))}
                        </div>
                      )}
                      {r.ingested_at && (
                        <div className="result-time">
                          ingested {formatDistanceToNow(new Date(r.ingested_at), { addSuffix: true })}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </>
            )}
          </>
        )}

        {/* Initial empty state */}
        {results === null && !loading && (
          <div className="empty-state" style={{ marginTop: 40 }}>
            <div className="empty-state-icon">◈</div>
            <div className="empty-state-text">Query your memory</div>
            <div className="empty-state-sub">
              Ask anything. The Codex will search everything you've ingested
              and surface forgotten connections.
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
