import { useState, useEffect, useCallback, useRef } from 'react'
import { api } from '../api.js'

export function useHealth() {
  const [health, setHealth] = useState(null)
  const [memCount, setMemCount] = useState(0)

  const refresh = useCallback(async () => {
    try {
      const [h, c] = await Promise.all([api.health(), api.memoryCount()])
      setHealth(h)
      setMemCount(c.count || 0)
    } catch {
      setHealth({ status: 'down', services: [] })
    }
  }, [])

  useEffect(() => {
    refresh()
    const id = setInterval(refresh, 8000)
    return () => clearInterval(id)
  }, [refresh])

  return { health, memCount, refresh }
}

export function useQuery() {
  const [query, setQuery]     = useState('')
  const [results, setResults] = useState(null)
  const [surface, setSurface] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState(null)

  const run = useCallback(async (q, opts = {}) => {
    if (!q.trim()) return
    setLoading(true)
    setError(null)
    try {
      const data = await api.query({
        query: q,
        top_k: opts.topK || 8,
        source_type: opts.sourceType || null,
        min_score: opts.minScore || 0.0,
      })
      setResults(data.results || [])
      setSurface(data.surface_events || [])
    } catch (e) {
      setError(e.message)
      setResults([])
      setSurface([])
    } finally {
      setLoading(false)
    }
  }, [])

  return { query, setQuery, results, surface, loading, error, run }
}

export function useMemory() {
  const [items, setItems]           = useState([])
  const [loading, setLoading]       = useState(false)
  const [sourceType, setSourceType] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.memory({ limit: 100, ...(sourceType ? { source_type: sourceType } : {}) })
      setItems(data)
    } catch {
      setItems([])
    } finally {
      setLoading(false)
    }
  }, [sourceType])

  useEffect(() => { load() }, [load])

  const remove = useCallback(async (id) => {
    await api.deleteMemory(id)
    setItems(prev => prev.filter(i => String(i.id) !== String(id)))
  }, [])

  return { items, loading, sourceType, setSourceType, reload: load, remove }
}

export function useIngest() {
  const [text, setText]       = useState('')
  const [source, setSource]   = useState('manual')
  const [type, setType]       = useState('txt')
  const [loading, setLoading] = useState(false)
  const [result, setResult]   = useState(null)

  const submit = useCallback(async () => {
    if (!text.trim()) return
    setLoading(true)
    setResult(null)
    try {
      const data = await api.ingest({ text, source, source_type: type })
      setResult({ ok: true, msg: data.message })
      setText('')
    } catch (e) {
      setResult({ ok: false, msg: e.message })
    } finally {
      setLoading(false)
    }
  }, [text, source, type])

  return { text, setText, source, setSource, type, setType, loading, result, submit }
}
