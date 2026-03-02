const BASE = ''  // proxied by Vite dev server to http://backend:8100

async function request(method, path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  health: ()                    => request('GET',  '/health'),
  query:  (body)                => request('POST', '/api/query', body),
  ingest: (body)                => request('POST', '/api/ingest', body),
  memory: (params = {})         => {
    const qs = new URLSearchParams(params).toString()
    return request('GET', `/api/memory${qs ? `?${qs}` : ''}`)
  },
  memoryCount: ()               => request('GET', '/api/memory/count/total'),
  deleteMemory: (id)            => request('DELETE', `/api/memory/${id}`),
}
