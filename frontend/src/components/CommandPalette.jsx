import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Command } from 'lucide-react'

// Search over pages and actions, opened with the bar's Command button or Ctrl/⌘ K. A native dialog, so focus stays
// inside it and returns to where it was on close.
export default function CommandPalette({ open, onClose, items }) {
  const { t } = useTranslation()
  const ref = useRef(null)
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  useEffect(() => {
    const d = ref.current
    if (open && !d.open) { setQuery(''); setActive(0); d.showModal() }
    if (!open && d.open) d.close()
  }, [open])
  const shown = items.filter((x) => x.label.toLowerCase().includes(query.trim().toLowerCase()))
  const run = (item) => { onClose(); item.run() }
  const onKey = (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (shown.length) setActive((a) => (a + (e.key === 'ArrowDown' ? 1 : -1) + shown.length) % shown.length)
    } else if (e.key === 'Enter' && shown[active]) {
      e.preventDefault()
      run(shown[active])
    }
  }
  return (
    <dialog ref={ref} data-lenis-prevent aria-label={t('nav.search')} onCancel={(e) => { e.preventDefault(); onClose() }} onClick={(e) => { if (e.target === ref.current) onClose() }}
      className="pointer-events-auto !mx-auto !mt-[15vh] w-[calc(100%-2rem)] max-w-lg rounded-2xl border border-pill-line bg-pill p-0 text-on-pill shadow-nav backdrop:bg-canvas/70 open:page-enter">
      <div className="flex items-center gap-3 border-b border-on-pill/10 px-4 transition-colors focus-within:border-nav-accent/60">
        <Command className="size-5 shrink-0 text-nav-accent" aria-hidden="true" />
        <input autoFocus value={query} onChange={(e) => { setQuery(e.target.value); setActive(0) }} onKeyDown={onKey} placeholder={t('nav.search_placeholder')} aria-label={t('nav.search_placeholder')}
          role="combobox" aria-expanded="true" aria-controls="palette-list" aria-activedescendant={shown[active] ? `palette-${active}` : undefined}
          className="h-14 w-full bg-transparent text-on-pill outline-none focus:!shadow-none placeholder:text-on-pill-muted" />
      </div>
      <ul id="palette-list" role="listbox" aria-label={t('nav.search')} className="max-h-72 overflow-y-auto p-2">
        {shown.map((item, i) => (
          <li key={item.label} id={`palette-${i}`} role="option" aria-selected={i === active} onClick={() => run(item)} onPointerMove={() => setActive(i)}
            className={`cursor-pointer rounded-xl px-3 py-2.5 text-sm font-semibold transition-colors ${i === active ? 'bg-on-pill/10 text-on-pill' : 'text-on-pill-muted'}`}>
            {item.label}
          </li>
        ))}
        {!shown.length && <li className="px-3 py-2.5 text-sm text-on-pill-muted">{t('nav.no_results')}</li>}
      </ul>
    </dialog>
  )
}
