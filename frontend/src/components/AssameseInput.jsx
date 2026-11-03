import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from '../api'
import { chipClass, inputClass } from './ui'

// A text box that accepts any Unicode keyboard, plus a built-in "Type in English letters" mode:
// when the student presses space after a Latin word, /transliterate returns up to 4 Assamese suggestions shown as chips.
// `action` sits at the end of the controls row (the chat's Send button).
export default function AssameseInput({ id, value, onChange, multiline = false, rows = 4, placeholder, describedBy,
  translitDefault, onEnter, action, ...rest }) {
  const { t, i18n } = useTranslation()
  const [translit, setTranslit] = useState(translitDefault ?? i18n.language === 'as')
  const [chips, setChips] = useState(null) // {word, start, end, candidates}
  const ref = useRef(null)

  const lookup = async (text, caret) => {
    const before = text.slice(0, caret)
    const m = before.match(/([A-Za-z']+)\s$/)
    if (!m) { setChips(null); return }
    const word = m[1]
    const start = before.length - m[0].length
    try {
      const res = await api('/transliterate', { method: 'POST', body: { text: word, lang: 'as', topk: 4 } })
      if (res.candidates?.length) setChips({ word, start, end: start + word.length, candidates: res.candidates })
    } catch { setChips(null) }
  }

  const choose = (candidate) => {
    if (!chips) return
    const next = value.slice(0, chips.start) + candidate + value.slice(chips.end)
    onChange(next)
    api('/transliterate/accept', { method: 'POST', body: { roman: chips.word, assamese: candidate } }).catch(() => {})
    setChips(null)
    requestAnimationFrame(() => {
      const el = ref.current
      if (el) { const pos = chips.start + candidate.length + 1; el.focus(); el.setSelectionRange(pos, pos) }
    })
  }

  const handle = (e) => {
    const next = e.target.value
    const caret = e.target.selectionStart ?? next.length
    const grew = next.length > (value || '').length
    onChange(next)
    // Mobile keyboards do not always report the typed character, so look at what is before the caret.
    if (translit && grew && next.slice(0, caret).endsWith(' ')) lookup(next, caret)
  }

  const Tag = multiline ? 'textarea' : 'input'
  return (
    <div className="space-y-2">
      <Tag
        id={id}
        ref={ref}
        value={value}
        onChange={handle}
        rows={multiline ? rows : undefined}
        placeholder={placeholder}
        aria-describedby={[describedBy, translit ? `${id}-tl-hint` : null].filter(Boolean).join(' ') || undefined}
        className={inputClass}
        onKeyDown={(e) => {
          if (!multiline && e.key === 'Enter' && onEnter) { e.preventDefault(); onEnter() }
          if (e.key === 'Escape') setChips(null)
        }}
        {...rest}
      />
      {chips && (
        <div role="group" aria-label={t('translit.suggestions', { word: chips.word })} className="flex flex-wrap items-center gap-2">
          {chips.candidates.map((c) => (
            <button key={c} type="button" lang="as" onClick={() => choose(c)} className={`${chipClass} font-as`}>
              {c}
            </button>
          ))}
          <button type="button" onClick={() => setChips(null)} className="rounded-full px-3 py-1.5 text-sm text-muted transition-colors hover:bg-subtle hover:text-fg">
            {t('translit.keep', { word: chips.word })}
          </button>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 basis-56">
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-fg">
            <input type="checkbox" className="h-4 w-4 shrink-0 accent-accent" checked={translit}
              onChange={(e) => { setTranslit(e.target.checked); setChips(null) }} />
            {t('translit.toggle')}
          </label>
          {translit && <p id={`${id}-tl-hint`} className="text-sm text-muted">{t('translit.hint')}</p>}
        </div>
        {action}
      </div>
    </div>
  )
}
