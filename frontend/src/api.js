// Thin API client: JSON in/out, bearer tokens with one silent refresh, bilingual errors, SSE chat streaming.
const BASE = import.meta.env.VITE_API_URL || '/api/v1'
const ACCESS = 'cs_access'
const REFRESH = 'cs_refresh'

export class ApiError extends Error {
  constructor(status, body) {
    const e = body?.error || {}
    super(e.message_en || `HTTP ${status}`)
    this.status = status
    this.code = e.code || 'internal'
    this.message_en = e.message_en || 'Something went wrong. Please try again.'
    this.message_as = e.message_as || 'কিবা এটা ভুল হ\'ল। পুনৰ চেষ্টা কৰক।'
  }
  text(lang) {
    return lang === 'as' ? this.message_as : this.message_en
  }
}

const get = (k) => {
  try {
    return localStorage.getItem(k)
  } catch {
    return null
  }
}
const set = (k, v) => {
  try {
    if (v) localStorage.setItem(k, v)
    else localStorage.removeItem(k)
  } catch {
    /* ignore */
  }
}

export const tokens = {
  get access() { return get(ACCESS) },
  get refresh() { return get(REFRESH) },
  save(t) { set(ACCESS, t.access_token); set(REFRESH, t.refresh_token) },
  clear() {
    set(ACCESS, null); set(REFRESH, null)
    window.dispatchEvent(new Event('cs:signed-out'))
  },
}

const unreachable = () => new ApiError(0, { error: { code: 'network', message_en: 'Cannot reach the server. Check your connection.',
  message_as: 'চাৰ্ভাৰৰ সৈতে সংযোগ কৰিব পৰা নাই। আপোনাৰ ইণ্টাৰনেট পৰীক্ষা কৰক।' } })

// True when the session was renewed, false when it has truly ended. A server error or lost connection throws instead:
// that says nothing about the session, so the student stays logged in and can try again.
let refreshing = null
async function refreshTokens() {
  if (!tokens.refresh) return false
  refreshing ||= fetch(`${BASE}/auth/refresh`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: tokens.refresh }),
  }).then(async (r) => {
    if (r.status >= 500) throw unreachable()
    if (!r.ok) { tokens.clear(); return false }
    tokens.save(await r.json())
    return true
  }).catch((err) => { throw err instanceof ApiError ? err : unreachable() }).finally(() => { refreshing = null })
  return refreshing
}

export async function api(path, { method = 'GET', body, form, retry = true, signal } = {}) {
  const headers = {}
  if (tokens.access) headers.Authorization = `Bearer ${tokens.access}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  let res
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body: payload, signal })
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw unreachable()
  }
  if (res.status === 401 && retry && tokens.refresh && !path.startsWith('/auth/')) {
    if (await refreshTokens()) return api(path, { method, body, form, retry: false, signal })
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data
}

// One counsellor turn: steps, cards and the answer arrive as server-sent events.
export async function streamAgent(path, { json, form }, onEvent, signal) {
  const send = () => fetch(`${BASE}${path}`, {
    method: 'POST', signal,
    headers: { Authorization: `Bearer ${tokens.access}`, ...(json ? { 'Content-Type': 'application/json' } : {}) },
    body: json ? JSON.stringify(json) : form,
  })
  let res = await send()
  if (res.status === 401 && (await refreshTokens())) res = await send()
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const line = buffer.slice(0, idx).split('\n').find((l) => l.startsWith('data: '))
      buffer = buffer.slice(idx + 2)
      if (line) onEvent(JSON.parse(line.slice(6)))
    }
  }
}

// POST a chat message and read the server-sent events. onEvent receives {type: 'delta'|'replace'|'done', ...}.
export async function streamChat(sessionId, content, lang, onEvent) {
  const send = () => fetch(`${BASE}/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tokens.access}` },
    body: JSON.stringify({ content, lang }),
  })
  let res = await send()
  if (res.status === 401 && (await refreshTokens())) res = await send()
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const chunk = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)
      const line = chunk.split('\n').find((l) => l.startsWith('data: '))
      if (line) onEvent(JSON.parse(line.slice(6)))
    }
  }
}
