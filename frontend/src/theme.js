import { useCallback, useEffect, useSyncExternalStore } from 'react'

// Light/dark theme. Until the student chooses, the OS setting applies (and is followed live); after that their choice
// is remembered. The inline script in index.html applies the same rule before the first paint. It is one shared value,
// so everything that reads it (the toggle, the logo, the search list) changes together.
const KEY = 'cs_theme'
const dark = () => window.matchMedia('(prefers-color-scheme: dark)')
const listeners = new Set()
let unsaved = null // private mode: the choice still applies for this visit

function storedTheme() {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'light' || v === 'dark' ? v : null
  } catch {
    return null
  }
}

const readTheme = () => storedTheme() || unsaved || (dark().matches ? 'dark' : 'light')
const changed = () => listeners.forEach((listener) => listener())

function subscribe(listener) {
  if (!listeners.size) {
    dark().addEventListener('change', changed)
    window.addEventListener('storage', changed) // the choice was changed in another tab
  }
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
    if (!listeners.size) {
      dark().removeEventListener('change', changed)
      window.removeEventListener('storage', changed)
    }
  }
}

export function useTheme() {
  const theme = useSyncExternalStore(subscribe, readTheme)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  const toggle = useCallback(() => {
    const next = readTheme() === 'dark' ? 'light' : 'dark'
    try {
      localStorage.setItem(KEY, next)
    } catch {
      unsaved = next
    }
    changed()
  }, [])

  return { theme, toggle }
}
