import { useState } from 'react'
import { useIngest } from '../hooks/useCodex.js'

export default function IngestView({ onIngested }) {
  const { text, setText, source, setSource, type, setType, loading, result, submit } = useIngest()
  const [dragOver, setDragOver] = useState(false)

  async function handleDrop(e) {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = ev => {
      setText(ev.target.result)
      setSource(file.name)
      const ext = file.name.split('.').pop().toLowerCase()
      setType(['pdf','docx','md','txt','jsonl'].includes(ext) ? ext : 'txt')
    }
    reader.readAsText(file)
  }

  async function handleIngest() {
    await submit()
    if (onIngested) onIngested()
  }

  return (
    <div className="view-ingest">

      {/* Drop zone */}
      <div>
        <div className="ingest-section-title">Drop a file</div>
        <div
          className={`drop-zone ${dragOver ? 'drag-over' : ''}`}
          onDragOver={e => { e.preventDefault(); setDragOver(true) }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          onClick={() => document.getElementById('file-input').click()}
        >
          <div className="drop-zone-icon">⬇</div>
          <div className="drop-zone-label">Drop file or click to browse</div>
          <div className="drop-zone-sub">TXT · MD · PDF · DOCX · JSONL</div>
          <input
            id="file-input"
            type="file"
            accept=".txt,.md,.pdf,.docx,.jsonl"
            style={{ display: 'none' }}
            onChange={e => {
              const file = e.target.files[0]
              if (!file) return
              const reader = new FileReader()
              reader.onload = ev => {
                setText(ev.target.result)
                setSource(file.name)
                const ext = file.name.split('.').pop().toLowerCase()
                setType(['pdf','docx','md','txt','jsonl'].includes(ext) ? ext : 'txt')
              }
              reader.readAsText(file)
            }}
          />
        </div>
      </div>

      {/* Manual text */}
      <div>
        <div className="ingest-section-title">Or paste text directly</div>
        <textarea
          className="ingest-text-area"
          value={text}
          onChange={e => setText(e.target.value)}
          placeholder="Paste notes, thoughts, logs, anything..."
        />
      </div>

      {/* Metadata fields */}
      <div>
        <div className="ingest-section-title">Metadata</div>
        <div className="ingest-fields">
          <div className="field-group">
            <label className="field-label">Source label</label>
            <input
              className="field-input"
              value={source}
              onChange={e => setSource(e.target.value)}
              placeholder="e.g. meeting-notes, terminal"
            />
          </div>
          <div className="field-group">
            <label className="field-label">Type</label>
            <select
              className="field-input filter-select"
              value={type}
              onChange={e => setType(e.target.value)}
            >
              {['txt','md','pdf','docx','jsonl','terminal','conversation'].map(t => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Submit */}
      <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
        <button
          className="btn primary"
          onClick={handleIngest}
          disabled={loading || !text.trim()}
          style={{ padding: '10px 24px' }}
        >
          {loading
            ? <><span className="loading-dots"><span/><span/><span/></span> ingesting…</>
            : '⬆ ingest into codex'
          }
        </button>
        {text && (
          <span style={{ fontSize: 11, color: 'var(--text-dim)' }}>
            ~{text.split(/\s+/).length} words
          </span>
        )}
      </div>

      {result && (
        <div className={`ingest-result ${result.ok ? 'success' : 'error'}`}>
          {result.ok ? '✓ ' : '✗ '}{result.msg}
        </div>
      )}

      {/* Info */}
      <div style={{
        padding: '14px 16px',
        background: 'var(--surface)',
        border: '1px solid var(--border)',
        borderRadius: 6,
        fontSize: 11,
        color: 'var(--text-dim)',
        lineHeight: 1.8,
      }}>
        <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-display)', fontSize: 10, letterSpacing: '0.1em', textTransform: 'uppercase' }}>
          Auto-ingest
        </span><br/>
        Files dropped into <span style={{ color: 'var(--accent)' }}>input_data/</span> are
        automatically picked up by the ingest engine — no manual action needed.
        This form is for quick one-off ingestion.
      </div>
    </div>
  )
}
