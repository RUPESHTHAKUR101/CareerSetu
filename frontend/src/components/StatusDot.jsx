// AI status dot for the officer/admin view only (never on student pages): active model, last call live/cache/fallback,
// quota hints and demo-cache mode, from GET /health.
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from '../api'
import { cx } from './ui'

export function StatusDot() {
  const { t } = useTranslation()
  const [h, setH] = useState(null)
  const [open, setOpen] = useState(false)
  useEffect(() => {
    let alive = true
    const load = () => api('/health').then((d) => alive && setH(d)).catch(() => alive && setH({ ok: false }))
    load()
    const id = setInterval(load, 30000)
    return () => { alive = false; clearInterval(id) }
  }, [])
  if (!h) return null
  const llm = h.llm || {}
  const last = llm.last_call?.source
  const skipped = Object.keys(llm.quota?.skipped_models || {})
  const tone = !h.ok ? 'bg-gamosa-500' : h.llm_provider === 'mock' && llm.demo_cache?.mode !== 'replay' ? 'bg-muga-500'
    : last === 'fallback' || skipped.length ? 'bg-muga-500' : 'bg-tea-500'
  const label = t('status.title')
  return (
    <div className="relative">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label={label}
        className="flex h-11 items-center gap-2 rounded-ctl px-2 text-xs font-medium text-muted hover:bg-ink-50">
        <span className={cx('h-2.5 w-2.5 rounded-full ring-4 ring-white', tone)} aria-hidden="true" />
        <span className="hidden sm:inline">{t('status.ai')}</span>
      </button>
      {open && (
        <div className="absolute right-0 top-12 z-40 w-72 rounded-card border border-line bg-surface p-3 text-sm shadow-pop" role="dialog" aria-label={label}>
          <p className="mb-2 font-semibold">{label}</p>
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
            <dt className="text-muted">{t('status.provider')}</dt><dd>{h.llm_provider}</dd>
            <dt className="text-muted">{t('status.model')}</dt><dd className="break-all">{llm.active_model?.smart || '–'}</dd>
            <dt className="text-muted">{t('status.last')}</dt><dd>{last ? t(`status.src_${last}`) : '–'}</dd>
            <dt className="text-muted">{t('status.cache')}</dt><dd>{llm.demo_cache?.mode}{llm.demo_cache?.entries != null ? ` (${llm.demo_cache.entries})` : ''}</dd>
            {skipped.length > 0 && (<><dt className="text-muted">{t('status.quota')}</dt><dd className="break-all">{skipped.join(', ')}</dd></>)}
          </dl>
        </div>
      )}
    </div>
  )
}
