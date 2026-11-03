import { useCallback, useEffect, useState } from 'react'

// Light/dark theme. Until the student chooses, the OS setting applies (and is followed live); after that their choice
// is remembered. The inline script in index.html applies the same rule before the first paint.
const KEY = 'cs_theme'
const dark = () => window.matchMedia('(prefers-color-scheme: dark)')

function storedTheme() {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'light' || v === 'dark' ? v : null
  } catch {
    return null
  }
}

const readTheme = () => storedTheme() || (dark().matches ? 'dark' : 'light')

export function useTheme() {
  const [theme, setTheme] = useState(readTheme)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  useEffect(() => {
    const sync = () => setTheme(readTheme())
    const media = dark()
    media.addEventListener('change', sync)
    window.addEventListener('storage', sync) // the choice was changed in another tab
    return () => {
      media.removeEventListener('change', sync)
      window.removeEventListener('storage', sync)
    }
  }, [])

  const toggle = useCallback(() => {
    setTheme((current) => {
      const next = current === 'dark' ? 'light' : 'dark'
      try {
        localStorage.setItem(KEY, next)
      } catch {
        /* private mode: the choice still applies for this visit */
      }
      return next
    })
  }, [])

  return { theme, toggle }
}
