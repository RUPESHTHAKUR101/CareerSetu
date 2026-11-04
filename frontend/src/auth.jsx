import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, tokens } from './api'
import { googleIdToken } from './firebase'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const { i18n } = useTranslation()
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  const [serverDown, setServerDown] = useState(false)

  const adopt = useCallback((u) => {
    setUser(u)
    if (u?.preferred_lang && u.preferred_lang !== i18n.language) i18n.changeLanguage(u.preferred_lang)
  }, [i18n])

  // Only the server saying the session is over logs anyone out. A blip is retried, then shown as "can't reach the server".
  const loadMe = useCallback(async () => {
    setServerDown(false)
    if (!tokens.access) { setReady(true); return }
    setReady(false) // while retrying, a page must wait rather than decide nobody is logged in
    for (let attempt = 0; attempt < 3; attempt += 1) {
      try {
        adopt(await api('/me'))
        setReady(true)
        return
      } catch (ex) {
        if (ex.status === 401) { tokens.clear(); setReady(true); return }
        if (attempt < 2) await new Promise((done) => { setTimeout(done, 800 * (attempt + 1)) })
      }
    }
    setServerDown(true)
    setReady(true)
  }, [adopt])

  useEffect(() => { loadMe() }, [loadMe])

  // The session ended underneath us (or in another tab): show that, rather than buttons that silently fail.
  useEffect(() => {
    const signedOut = () => setUser(null)
    const otherTab = (e) => { if (e.key === 'cs_access' && !e.newValue) setUser(null) }
    window.addEventListener('cs:signed-out', signedOut)
    window.addEventListener('storage', otherTab)
    return () => { window.removeEventListener('cs:signed-out', signedOut); window.removeEventListener('storage', otherTab) }
  }, [])

  const login = useCallback(async (email, password) => {
    const t = await api('/auth/login', { method: 'POST', body: { email, password } })
    tokens.save(t)
    adopt(t.user)
    return t.user
  }, [adopt])

  const register = useCallback(async (body) => {
    const t = await api('/auth/register', { method: 'POST', body })
    tokens.save(t)
    adopt(t.user)
    // Development servers (EMAIL_DEV_ECHO=true) return the code, so the flow can be tried without email delivery.
    try { if (t.verification?.dev_code) sessionStorage.setItem('cs_dev_code', t.verification.dev_code) } catch { /* ignore */ }
    return t.user
  }, [adopt])

  // "Start demo": the server creates a private, temporary, already-verified student.
  const demo = useCallback(async (body) => {
    const t = await api('/auth/demo', { method: 'POST', body })
    tokens.save(t)
    adopt(t.user)
    return t.user
  }, [adopt])

  // "Continue with Google". Null when the student closed the Google window.
  const google = useCallback(async (body) => {
    const idToken = await googleIdToken()
    if (!idToken) return null
    const t = await api('/auth/firebase', { method: 'POST', body: { ...body, id_token: idToken } })
    tokens.save(t)
    adopt(t.user)
    return t.user
  }, [adopt])

  const logout = useCallback(async () => {
    const refresh = tokens.refresh
    tokens.clear()
    setUser(null)
    if (refresh) api('/auth/logout', { method: 'POST', body: { refresh_token: refresh } }).catch(() => {})
  }, [])

  // Switch UI strings immediately; save preferred_lang so AI output follows it too. No logout needed.
  const setLang = useCallback(async (lang) => {
    await i18n.changeLanguage(lang)
    if (tokens.access) {
      try {
        setUser(await api('/me', { method: 'PATCH', body: { preferred_lang: lang } }))
      } catch { /* offline: UI already switched */ }
    }
  }, [i18n])

  const refreshMe = useCallback(async () => setUser(await api('/me')), [])

  const value = useMemo(() => ({ user, ready, serverDown, retryMe: loadMe, login, register, demo, google, logout, setLang, refreshMe, setUser }),
    [user, ready, serverDown, loadMe, login, register, demo, google, logout, setLang, refreshMe])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
