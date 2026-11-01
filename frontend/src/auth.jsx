import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, tokens } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const { i18n } = useTranslation()
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)

  const adopt = useCallback((u) => {
    setUser(u)
    if (u?.preferred_lang && u.preferred_lang !== i18n.language) i18n.changeLanguage(u.preferred_lang)
  }, [i18n])

  useEffect(() => {
    if (!tokens.access) { setReady(true); return }
    api('/me').then(adopt).catch(() => tokens.clear()).finally(() => setReady(true))
  }, [adopt])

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

  const value = useMemo(() => ({ user, ready, login, register, logout, setLang, refreshMe, setUser }),
    [user, ready, login, register, logout, setLang, refreshMe])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
