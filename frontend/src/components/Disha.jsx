import { useCallback, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { Check, Copy, History as HistoryIcon, Loader2, Paperclip, Plus, RotateCcw, Square, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, streamAgent } from '../api'
import { useAuth } from '../auth'
import { rejectReason } from './FileDrop'
import { num, safeUrl } from '../format'
import { LanguageToggle } from './Header'
import { Bar } from './ScoreRing'
import { AutofillReview } from '../pages/Profile'

const sessionKey = (uid) => `cs_disha_${uid}`
const CHIPS = ['analyze', 'jobs', 'improve', 'roadmap', 'dashboard', 'cover']

// Two eyes that look toward the pointer, on one animation frame at a time. Touch screens and reduced motion get calm eyes.
function BotFace({ size = 64, track = true }) {
  const left = useRef(null)
  const right = useRef(null)
  const body = useRef(null)
  const reduce = useReducedMotion()
  useEffect(() => {
    if (!track || reduce || !window.matchMedia('(pointer: fine)').matches) return undefined
    let frame = 0
    let pointer = null
    const draw = () => {
      frame = 0
      const box = body.current?.getBoundingClientRect()
      if (!box || !pointer) return
      const dx = pointer.x - (box.left + box.width / 2)
      const dy = pointer.y - (box.top + box.height / 2)
      const far = Math.hypot(dx, dy) || 1
      const reach = Math.min(1, far / 200)
      const move = `translate(${(dx / far) * 3.2 * reach}px, ${(dy / far) * 3.2 * reach}px)`
      if (left.current) left.current.style.transform = move
      if (right.current) right.current.style.transform = move
      body.current.style.transform = `rotate(${Math.max(-6, Math.min(6, (dx / far) * 6 * reach))}deg)`
    }
    const onMove = (e) => {
      pointer = { x: e.clientX, y: e.clientY }
      if (!frame) frame = requestAnimationFrame(draw)
    }
    window.addEventListener('pointermove', onMove, { passive: true })
    return () => { window.removeEventListener('pointermove', onMove); if (frame) cancelAnimationFrame(frame) }
  }, [track, reduce])
  return (
    <svg ref={body} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="disha-body overflow-visible">
      <line x1="32" y1="10" x2="32" y2="4" className="stroke-accent" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="32" cy="3.5" r="2.8" className="fill-disha-gold" />
      <rect x="9" y="10" width="46" height="42" rx="17" className="fill-accent" />
      <rect x="15" y="17" width="34" height="23" rx="11" className="fill-surface" />
      <g className="disha-eyes">
        <circle cx="25" cy="28" r="5.2" className="fill-canvas stroke-line" strokeWidth="0.6" />
        <circle cx="39" cy="28" r="5.2" className="fill-canvas stroke-line" strokeWidth="0.6" />
        <circle ref={left} cx="25" cy="28" r="2.7" className="fill-fg" />
        <circle ref={right} cx="39" cy="28" r="2.7" className="fill-fg" />
      </g>
      <path d="M27 45.5q5 3 10 0" className="stroke-disha-gold" strokeWidth="2.2" strokeLinecap="round" fill="none" />
    </svg>
  )
}

function Burst({ reduce }) {
  if (reduce) return null
  return (
    <span aria-hidden="true" className="pointer-events-none absolute inset-0">
      <motion.span className="absolute inset-0 rounded-full border-2 border-accent" initial={{ scale: 0.6, opacity: 0.8 }} animate={{ scale: 2.4, opacity: 0 }} transition={{ duration: 0.5, ease: 'easeOut' }} />
      {Array.from({ length: 10 }, (_, i) => {
        const angle = (i / 10) * Math.PI * 2
        return (
          <motion.span key={i} className={`absolute left-1/2 top-1/2 -ml-1 -mt-1 size-2 rounded-full ${i % 2 ? 'bg-accent' : 'bg-disha-gold'}`}
            initial={{ x: 0, y: 0, opacity: 1, scale: 1 }} animate={{ x: Math.cos(angle) * 70, y: Math.sin(angle) * 70, opacity: 0, scale: 0.3 }}
            transition={{ duration: 0.55, ease: 'easeOut' }} />
        )
      })}
    </span>
  )
}

// Bold, headings and lists, safe while a sentence is still arriving. No HTML is ever injected.
function inline(text) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) => (part.startsWith('**') && part.endsWith('**') && part.length > 4 ? <strong key={i}>{part.slice(2, -2)}</strong> : part))
}

function Rich({ text, streaming }) {
  const lines = text.split('\n')
  return (
    <div className="space-y-1.5 [overflow-wrap:anywhere]">
      {lines.map((ln, i) => {
        const key = i
        if (!ln.trim()) return null
        const heading = ln.match(/^#{1,4}\s+(.*)/)
        if (heading) return <p key={key} className="pt-1 font-semibold text-fg">{inline(heading[1])}</p>
        const item = ln.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)/)
        if (item) return <p key={key} className="relative pl-4"><span aria-hidden="true" className="absolute left-0 top-[0.6em] size-1.5 rounded-full bg-accent" />{inline(item[1])}</p>
        return <p key={key}>{inline(ln)}</p>
      })}
      {streaming && <span aria-hidden="true" className="disha-caret inline-block h-4 w-0.5 translate-y-0.5 bg-accent" />}
    </div>
  )
}

function Steps({ steps, busy }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(true)
  useEffect(() => { if (!busy) setOpen(false) }, [busy])
  if (!steps.length) return null
  const list = (
    <ol className="mt-1 space-y-1">
      {steps.map((s) => (
        <li key={s.step} className="flex items-center gap-2 text-sm text-muted">
          {s.state === 'running' ? <Loader2 className="size-3.5 shrink-0 animate-spin text-accent" aria-hidden="true" />
            : s.state === 'failed' ? <X className="size-3.5 shrink-0 text-danger" aria-hidden="true" />
              : <Check className="size-3.5 shrink-0 text-accent" aria-hidden="true" />}
          <span className={s.state === 'running' ? 'font-semibold text-fg' : ''}>{s.label}</span>
          {s.state === 'failed' && <span className="text-danger">· {t('disha.step_failed')}</span>}
        </li>
      ))}
    </ol>
  )
  return (
    <div className="mb-2 rounded-lg border border-line bg-subtle px-3 py-2">
      <button type="button" className="text-xs font-semibold text-muted" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        {t('disha.steps', { n: steps.length })}
      </button>
      {open && list}
    </div>
  )
}

const box = 'mb-2 rounded-lg border border-line bg-surface p-3 text-sm [overflow-wrap:anywhere]'
const more = 'mt-2 inline-block py-1 text-sm font-semibold text-accent underline underline-offset-2'

function ProfileCard({ card }) {
  const { t } = useTranslation()
  const [profile, setProfile] = useState(null)
  const [state, setState] = useState('ask')
  const [undo, setUndo] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(false)
  useEffect(() => { api('/profile').then(setProfile).catch(() => setErr(true)) }, [])
  const apply = async (body) => {
    setBusy(true); setErr(false)
    try {
      const before = Object.fromEntries(Object.keys(body).map((k) => [k, profile?.[k] ?? null]))
      await api('/profile', { method: 'PUT', body })
      setUndo(before); setState('saved')
    } catch { setErr(true) } finally { setBusy(false) }
  }
  const revert = async () => {
    setBusy(true); setErr(false)
    try { await api('/profile', { method: 'PUT', body: undo }); setUndo(null); setState('undone') } catch { setErr(true) } finally { setBusy(false) }
  }
  if (!card.fields?.length) return <div className={box}>{t('disha.profile_none')}</div>
  if (state !== 'ask') {
    return (
      <div className={box}>
        <p className="font-semibold text-fg">{t(state === 'saved' ? 'disha.profile_saved' : 'disha.profile_undone')}</p>
        {err && <p className="text-danger">{t('common.error')}</p>}
        {undo && <button type="button" disabled={busy} className={`${more} inline-flex items-center gap-1`} onClick={revert}><RotateCcw className="size-3.5" aria-hidden="true" />{t('disha.undo')}</button>}
      </div>
    )
  }
  return (
    <div className={box}>
      <p className="mb-2 font-semibold text-fg">{t('disha.profile_title')}</p>
      {err && <p className="mb-2 text-danger">{t('common.error')}</p>}
      {profile ? <AutofillReview data={card} profile={profile} busy={busy} onApply={apply} onCancel={() => setState('undone')} /> : !err && <Loader2 className="size-4 animate-spin" aria-hidden="true" />}
    </div>
  )
}

function CardView({ card }) {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const [made, setMade] = useState(false)
  switch (card.kind) {
    case 'resume':
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{t('disha.resume_read', { n: card.skills?.length || 0 })}</p>
          <p className="mt-1 text-muted">{(card.skills || []).slice(0, 12).join(' · ')}</p>
          {(card.warnings || []).map((w) => <p key={w.code} className="mt-1 text-danger">{i18n.language === 'as' ? w.message_as : w.message_en}</p>)}
        </div>
      )
    case 'profile_proposal': return <ProfileCard card={card} />
    case 'quality':
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{t('quality.title')}: <span className="tabular-nums">{num(card.total)}</span>/100</p>
          <p className="mb-2 text-muted">{t('quality.data', { level: t(`quality.level_${card.data_quality}`) })}</p>
          <div className="space-y-2">{(card.metrics || []).map((m) => <Bar key={m.key} label={t(`quality.m_${m.key}`)} value={m.score} weight={m.weight} />)}</div>
        </div>
      )
    case 'roles':
      return (
        <div className={box}>
          <p className="mb-1 font-semibold text-fg">{t('disha.roles_title')}</p>
          <ol className="space-y-2">{(card.roles || []).map((r) => (
            <li key={r.id}><div className="flex justify-between gap-2"><span className="font-semibold">{r.title}</span><span className="shrink-0 tabular-nums text-accent">{t('jobs.fit', { n: Math.round(r.fit) })}</span></div>
              {r.missing_must_have?.length > 0 && <p className="text-muted">{t('disha.missing')}: {r.missing_must_have.slice(0, 3).map((m) => m.name_en || m).join(', ')}</p>}</li>
          ))}</ol>
          <Link to="/explore" className={more}>{t('disha.open_page')}</Link>
        </div>
      )
    case 'role_fit':
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{card.role}: <span className="tabular-nums">{num(card.total)}</span>/100</p>
          <ul className="mt-1 space-y-1 text-muted">{(card.top_fixes || []).map((f) => <li key={f.code + (f.title || '')}>{f.title} <span className="tabular-nums text-accent">+{num(f.gain)}</span></li>)}</ul>
          {card.score_id && <Link to={`/score/${card.score_id}`} className={more}>{t('disha.open_page')}</Link>}
        </div>
      )
    case 'skill_gap':
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{t('disha.gap_title', { role: card.role })}</p>
          {card.possessed?.length > 0 && <p className="mt-1"><span className="font-semibold">{t('disha.have')}:</span> {card.possessed.slice(0, 8).join(', ')}</p>}
          {card.missing?.length > 0 && <p className="mt-1"><span className="font-semibold">{t('disha.missing')}:</span> {card.missing.slice(0, 8).join(', ')}</p>}
          {card.weeks_to_ready != null && <p className="mt-1 text-muted">{t('disha.weeks', { n: card.weeks_to_ready, h: card.hours_per_week })}</p>}
          <Link to={`/gap/${card.role_id}`} className={more}>{t('disha.open_page')}</Link>
        </div>
      )
    case 'jobs':
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{t('disha.jobs_title', { n: card.total ?? 0 })} {card.cached && <span className="font-normal text-muted">· {t('disha.cached')}</span>}</p>
          {card.problem && <p className="mt-1 text-danger">{t('disha.jobs_problem')}</p>}
          <ul className="mt-1 space-y-1.5">{(card.jobs || []).slice(0, 5).map((j) => (
            <li key={j.id} className="flex justify-between gap-2"><Link to={`/jobs/${j.id}`} className="underline underline-offset-2">{j.title}{j.company ? ` · ${j.company}` : ''}</Link><span className="shrink-0 tabular-nums text-accent">{Math.round(j.fit)}%</span></li>
          ))}</ul>
          <Link to="/jobs" className={more}>{t('disha.open_page')}</Link>
        </div>
      )
    case 'market': return <div className={box}><p className="font-semibold text-fg">{t('disha.market_title')}</p><Link to="/jobs" className={more}>{t('disha.open_page')}</Link></div>
    case 'roadmap_preview': {
      const create = async () => {
        try { const r = await api('/roadmaps', { method: 'POST', body: { role_id: card.role_id } }); setMade(true); nav(`/roadmap/${r.id}`) } catch { setMade(false) }
      }
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{t('disha.preview_title', { role: card.role })}</p>
          <p className="text-muted">{t('disha.preview_note', { n: (card.phases || []).reduce((a, p) => a + p.weeks, 0), h: card.hours_per_week })}</p>
          <button type="button" className={more} disabled={made} onClick={create}>{t('disha.make_roadmap')}</button>
        </div>
      )
    }
    case 'roadmap': return <div className={box}><p className="font-semibold text-fg">{t('disha.roadmap_ready', { role: card.role, n: card.total_weeks ?? '' })}</p><Link to={`/roadmap/${card.id}`} className={more}>{t('disha.open_page')}</Link></div>
    case 'dashboard':
      return (
        <div className={box}>
          <p className="font-semibold text-fg">{t('disha.readiness', { n: num(card.score) })}</p>
          <ul className="mt-1 space-y-1 text-muted">{(card.next_actions || []).map((a) => <li key={a.code + a.title}><Link to={a.href || '/dashboard'} className="underline underline-offset-2">{a.title}</Link></li>)}</ul>
          <Link to="/dashboard" className={more}>{t('disha.open_page')}</Link>
        </div>
      )
    case 'draft': return <div className={box}><p className="font-semibold text-fg">{t('disha.draft_title')}</p><p className="mt-1 whitespace-pre-line">{card.body}</p></div>
    case 'navigate': return <div className={box}><Link to={card.href} className={more}>{t('disha.open_page')}</Link></div>
    case 'next_step': return <div className={box}><p>{t('disha.need_resume')}</p><Link to={card.href} className={more}>{t('disha.add_resume')}</Link></div>
    default: return null
  }
}

function Panel({ onClose }) {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const { pathname } = useLocation()
  const nav = useNavigate()
  const [sessionId, setSessionId] = useState(() => { try { return user ? localStorage.getItem(sessionKey(user.id)) : null } catch { return null } })
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [drag, setDrag] = useState(false)
  const [showHistory, setShowHistory] = useState(false)
  const [sessions, setSessions] = useState([])
  const end = useRef(null)
  const stop = useRef(null)
  const fileInput = useRef(null)
  const lastAsk = useRef(null)
  const reduce = useReducedMotion()
  const lang = i18n.language

  const load = useCallback(async (id) => {
    const s = await api(`/chat/sessions/${id}`)
    setMessages((s.messages || []).map((m) => ({ id: m.id, role: m.sender, text: m.content, cards: m.meta?.cards || [], steps: m.meta?.steps || [], source: m.source, lang: m.lang })))
  }, [])
  useEffect(() => { if (user && sessionId) load(sessionId).catch(() => setSessionId(null)) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { end.current?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'end' }) }, [messages, reduce])

  const run = async ({ text, file }) => {
    if (busy) return
    setBusy(true); setErr(null); setShowHistory(false)
    lastAsk.current = { text, file }
    const botId = `b${Date.now()}`
    setMessages((m) => [...m, { id: `u${Date.now()}`, role: 'user', text: file ? `📎 ${file.name}${text ? ` · ${text}` : ''}` : text, lang }, { id: botId, role: 'assistant', text: '', cards: [], steps: [], streaming: true, lang }])
    const patch = (fn) => setMessages((m) => m.map((x) => (x.id === botId ? fn(x) : x)))
    const controller = new AbortController()
    stop.current = controller
    let finished = false
    const onEvent = (ev) => {
      if (ev.type === 'session') {
        setSessionId(ev.id)
        try { localStorage.setItem(sessionKey(user.id), ev.id) } catch { /* ignore */ }
      } else if (ev.type === 'status') {
        patch((x) => ({ ...x, steps: x.steps.some((s) => s.step === ev.step) ? x.steps.map((s) => (s.step === ev.step ? ev : s)) : [...x.steps, ev] }))
      } else if (ev.type === 'card') {
        patch((x) => ({ ...x, cards: [...x.cards, ev.card] }))
        if (ev.card.kind === 'navigate') nav(ev.card.href)
      } else if (ev.type === 'token') patch((x) => ({ ...x, text: x.text + ev.text }))
      else if (ev.type === 'replace') patch((x) => ({ ...x, text: ev.text }))
      else if (ev.type === 'error') setErr(ev)
      else if (ev.type === 'done') {
        finished = true
        patch((x) => ({ ...x, text: ev.text || x.text, source: ev.source, streaming: false, lang: ev.lang || x.lang }))
      }
    }
    const attempt = () => {
      if (file) {
        const form = new FormData()
        form.append('file', file)
        form.append('content', text || '')
        form.append('lang', lang)
        if (sessionId) form.append('session_id', sessionId)
        return streamAgent('/counsellor/upload', { form }, onEvent, controller.signal)
      }
      return streamAgent('/counsellor/stream', { json: { content: text, lang, session_id: sessionId || undefined, page: pathname } }, onEvent, controller.signal)
    }
    try {
      await attempt()
      if (!finished) setErr({ code: 'cut_off' })
    } catch (ex) {
      if (ex.name !== 'AbortError') setErr(ex)
    } finally {
      patch((x) => ({ ...x, streaming: false }))
      setBusy(false)
      stop.current = null
    }
  }
  const send = (e) => {
    e?.preventDefault()
    const text = input.trim()
    if (!text) return
    setInput('')
    run({ text })
  }
  const takeFile = (f) => {
    if (!f) return
    const reason = rejectReason(f)
    if (reason) { setErr({ code: reason }); return }
    run({ text: input.trim(), file: f })
    setInput('')
  }
  const fresh = () => { setSessionId(null); setMessages([]); setErr(null); try { localStorage.removeItem(sessionKey(user.id)) } catch { /* ignore */ } }
  const openHistory = async () => {
    setShowHistory((v) => !v)
    try { setSessions(await api('/chat/sessions')) } catch { setSessions([]) }
  }
  const errText = err && (typeof err.text === 'function' ? err.text(lang) : err.message_en ? (lang === 'as' ? err.message_as : err.message_en) : t(`disha.err_${err.code}`, { defaultValue: t('common.error') }))

  return (
    <div className="flex h-full flex-col" onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
      onDrop={(e) => { e.preventDefault(); setDrag(false); takeFile(e.dataTransfer.files?.[0]) }}>
      <header className="flex items-center gap-2 border-b border-line px-3 py-2">
        <BotFace size={36} />
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold text-fg" id="disha-title">{t('disha.name')}</p>
          <p className="flex items-center gap-1.5 text-xs text-muted"><span aria-hidden="true" className={`size-2 rounded-full ${busy ? 'bg-disha-gold' : 'bg-accent'}`} />{t(busy ? 'disha.working' : 'disha.ready')}</p>
        </div>
        <LanguageToggle className="flex" />
        <button type="button" aria-label={t('disha.history')} className="disha-icon" onClick={openHistory}><HistoryIcon className="size-4" aria-hidden="true" /></button>
        <button type="button" aria-label={t('disha.new_chat')} className="disha-icon" onClick={fresh}><Plus className="size-4" aria-hidden="true" /></button>
        <button type="button" aria-label={t('disha.close')} className="disha-icon" onClick={onClose}><X className="size-4" aria-hidden="true" /></button>
      </header>
      {showHistory ? (
        <ul data-lenis-prevent className="min-h-0 flex-1 space-y-1 overflow-y-auto p-3">
          {sessions.map((s) => (
            <li key={s.id}><button type="button" className="w-full rounded-lg border border-line px-3 py-2 text-left text-sm hover:border-accent" onClick={() => { setSessionId(s.id); try { localStorage.setItem(sessionKey(user.id), s.id) } catch { /* ignore */ } load(s.id); setShowHistory(false) }}>{s.title || t('disha.untitled')}</button></li>
          ))}
          {!sessions.length && <li className="text-sm text-muted">{t('disha.no_history')}</li>}
        </ul>
      ) : (
        <div data-lenis-prevent role="log" aria-live="polite" aria-label={t('disha.name')} className={`min-h-0 flex-1 overflow-y-auto p-3 ${drag ? 'bg-tint' : ''}`}>
          {!messages.length && <p className="mb-3 text-fg">{t('disha.greeting')}</p>}
          <ol className="space-y-3">
            {messages.map((m) => (
              <li key={m.id} className={m.role === 'user' ? 'flex justify-end' : ''}>
                {m.role === 'user'
                  ? <p lang={m.lang} className="max-w-[85%] rounded-xl bg-accent px-3 py-2 text-on-accent [overflow-wrap:anywhere]">{m.text}</p>
                  : (
                    <div lang={m.lang}>
                      <Steps steps={m.steps || []} busy={!!m.streaming} />
                      {(m.cards || []).map((c, i) => <CardView key={`${c.kind}${i}`} card={c} />)}
                      {(m.text || m.streaming) && <div className="rounded-xl bg-tint px-3 py-2 text-on-tint"><Rich text={m.text} streaming={m.streaming} /></div>}
                      {!m.streaming && m.source === 'fallback' && <p className="mt-1 text-xs text-muted">{t('disha.offline')}</p>}
                      {!m.streaming && m.text && (
                        <button type="button" className="mt-1 inline-flex items-center gap-1 py-1 text-xs text-muted hover:text-fg" onClick={() => navigator.clipboard?.writeText(m.text)}><Copy className="size-3" aria-hidden="true" />{t('disha.copy')}</button>
                      )}
                    </div>
                  )}
              </li>
            ))}
          </ol>
          <div ref={end} />
        </div>
      )}
      {!busy && (
        <div className="flex gap-1.5 overflow-x-auto border-t border-line px-3 py-2">
          {CHIPS.map((k) => <button key={k} type="button" className="shrink-0 rounded-full border border-line px-3 py-1.5 text-xs font-semibold text-fg transition-colors hover:border-accent" onClick={() => run({ text: t(`disha.chip_${k}`) })}>{t(`disha.chip_${k}`)}</button>)}
        </div>
      )}
      {err && (
        <div role="alert" className="flex items-center justify-between gap-2 border-t border-line px-3 py-2 text-sm text-danger">
          <span>{errText}</span>
          {lastAsk.current && !busy && <button type="button" className="shrink-0 font-semibold underline" onClick={() => run(lastAsk.current)}>{t('common.retry')}</button>}
        </div>
      )}
      <form onSubmit={send} className="flex items-end gap-2 border-t border-line p-3">
        <input ref={fileInput} type="file" accept=".pdf,.docx" className="sr-only" tabIndex={-1} aria-hidden="true" onChange={(e) => { takeFile(e.target.files?.[0]); e.target.value = '' }} />
        <button type="button" aria-label={t('disha.attach')} disabled={busy} className="disha-icon" onClick={() => fileInput.current?.click()}><Paperclip className="size-4" aria-hidden="true" /></button>
        <label htmlFor="disha-input" className="sr-only">{t('disha.placeholder')}</label>
        <textarea id="disha-input" rows={1} value={input} maxLength={2000} placeholder={t('disha.placeholder')} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) send(e) }}
          className="max-h-28 min-h-[40px] flex-1 resize-none rounded-lg border border-text-subtle bg-subtle px-3 py-2 text-fg placeholder:text-muted" />
        {busy
          ? <button type="button" aria-label={t('disha.stop')} className="disha-icon !bg-accent !text-on-accent" onClick={() => stop.current?.abort()}><Square className="size-4" aria-hidden="true" /></button>
          : <button type="submit" disabled={!input.trim()} className="h-10 shrink-0 rounded-lg bg-accent px-3 text-sm font-semibold text-on-accent disabled:opacity-50">{t('chat.send')}</button>}
      </form>
    </div>
  )
}

function Teaser({ onClose }) {
  const { t } = useTranslation()
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-2 border-b border-line px-3 py-2">
        <BotFace size={36} /><p id="disha-title" className="flex-1 font-semibold text-fg">{t('disha.name')}</p>
        <button type="button" aria-label={t('disha.close')} className="disha-icon" onClick={onClose}><X className="size-4" aria-hidden="true" /></button>
      </header>
      <div className="flex-1 space-y-3 p-4">
        <p className="text-fg">{t('disha.teaser')}</p>
        <Link to="/language" onClick={onClose} className="inline-flex h-11 items-center rounded-lg bg-accent px-4 font-semibold text-on-accent">{t('landing.cta')}</Link>
      </div>
    </div>
  )
}

export default function Disha() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const [burst, setBurst] = useState(0)
  const [nudge, setNudge] = useState(false)
  const button = useRef(null)
  const panel = useRef(null)
  const reduce = useReducedMotion()
  const toggle = () => { if (!open) setBurst((n) => n + 1); setOpen((v) => !v) }
  const close = useCallback(() => { setOpen(false); setTimeout(() => button.current?.focus(), 0) }, [])

  // A small invitation, at most once per page per visit, and never again once dismissed.
  useEffect(() => {
    setNudge(false)
    if (open) return undefined
    let seen = {}
    try { seen = JSON.parse(sessionStorage.getItem('cs_disha_nudge') || '{}') } catch { /* ignore */ }
    if (seen.off || seen[pathname]) return undefined
    const id = setTimeout(() => {
      setNudge(true)
      try { sessionStorage.setItem('cs_disha_nudge', JSON.stringify({ ...seen, [pathname]: 1 })) } catch { /* ignore */ }
    }, 6000)
    return () => clearTimeout(id)
  }, [pathname, open])
  const dismiss = () => {
    setNudge(false)
    try { sessionStorage.setItem('cs_disha_nudge', JSON.stringify({ off: 1 })) } catch { /* ignore */ }
  }
  useEffect(() => {
    if (!open) return undefined
    panel.current?.querySelector('textarea, button')?.focus()
    const onKey = (e) => {
      if (e.key === 'Escape') { close(); return }
      if (e.key !== 'Tab' || !panel.current) return
      const items = [...panel.current.querySelectorAll('button:not([disabled]), a[href], textarea, input:not([tabindex="-1"])')]
      if (!items.length) return
      const first = items[0]
      const last = items[items.length - 1]
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, close])

  return (
    <>
      <AnimatePresence>
        {open && (
          <motion.aside ref={panel} role="dialog" aria-modal="false" aria-labelledby="disha-title"
            className="fixed inset-0 z-[70] flex flex-col bg-surface shadow-2xl sm:inset-y-3 sm:left-auto sm:right-3 sm:w-[460px] sm:rounded-2xl sm:border sm:border-line"
            style={{ transformOrigin: 'bottom right' }}
            initial={reduce ? { opacity: 1 } : { opacity: 0, scale: 0.6, y: 40 }} animate={{ opacity: 1, scale: 1, y: 0 }} exit={reduce ? { opacity: 0 } : { opacity: 0, scale: 0.7, y: 30 }}
            transition={reduce ? { duration: 0 } : { type: 'spring', duration: 0.42, bounce: 0.18 }}>
            {user && user.role === 'student' ? <Panel onClose={close} /> : <Teaser onClose={close} />}
          </motion.aside>
        )}
      </AnimatePresence>
      <div className="fixed bottom-[max(1rem,env(safe-area-inset-bottom))] right-4 z-[60] flex flex-col items-end gap-2 sm:right-5">
        <AnimatePresence>
          {nudge && !open && (
            <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="flex max-w-56 items-start gap-2 rounded-xl border border-line bg-surface px-3 py-2 text-sm text-fg shadow-card">
              <span>{t(user ? 'disha.nudge' : 'disha.nudge_guest')}</span>
              <button type="button" aria-label={t('disha.dismiss')} onClick={dismiss} className="shrink-0 text-muted hover:text-fg"><X className="size-3.5" aria-hidden="true" /></button>
            </motion.div>
          )}
        </AnimatePresence>
        <button ref={button} type="button" aria-label={t('disha.open', { name: t('disha.name') })} aria-expanded={open} onClick={toggle}
          className={`disha-bot relative rounded-full transition-opacity duration-200 focus-visible:outline-offset-4 ${open ? 'pointer-events-none opacity-0 sm:pointer-events-auto sm:opacity-100' : ''}`}>
          <span key={burst}>{burst > 0 && <Burst reduce={reduce} />}</span>
          <span className="disha-float"><BotFace size={64} track={!open} /></span>
        </button>
      </div>
    </>
  )
}
