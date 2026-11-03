import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Bot, Check, Copy, Mic, MessageSquarePlus, MessagesSquare, Sparkles } from 'lucide-react'
import { api, streamChat } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import { Avatar, Badge, Button, ErrorBox, IconButton, PageSkeleton, PageTitle, SourceTag, cx } from '../components/ui'

const key = (uid) => `cs_chat_${uid}`

function Typing() {
  return (
    <span className="inline-flex items-center gap-1 py-1" aria-hidden="true">
      {[0, 1, 2].map((i) => <span key={i} className="h-2 w-2 animate-blink rounded-full bg-ink-500" style={{ animationDelay: `${i * 0.18}s` }} />)}
    </span>
  )
}

function CopyBtn({ text }) {
  const { t } = useTranslation()
  const [ok, setOk] = useState(false)
  return (
    <IconButton icon={ok ? Check : Copy} label={ok ? t('job.copied') : t('job.copy')} className="h-8 w-8"
      onClick={() => { navigator.clipboard?.writeText(text); setOk(true); setTimeout(() => setOk(false), 1500) }} />
  )
}

export default function Chat() {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const lang = i18n.language
  const [session, setSession] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(true)
  const sessions = useLoad(() => api('/chat/sessions'), [session?.id])
  const end = useRef(null)

  const open = async (id) => {
    setLoading(true); setErr(null)
    try {
      const s = await api(`/chat/sessions/${id}`)
      try { localStorage.setItem(key(user.id), s.id) } catch { /* ignore */ }
      setSession(s); setMessages(s.messages || [])
    } catch (ex) { setErr(ex) } finally { setLoading(false) }
  }
  const start = async (fresh = false) => {
    setLoading(true); setErr(null)
    try {
      let s = null
      const saved = !fresh && (() => { try { return localStorage.getItem(key(user.id)) } catch { return null } })()
      if (saved) s = await api(`/chat/sessions/${saved}`).catch(() => null)
      if (!s) s = await api('/chat/sessions', { method: 'POST', body: { lang } })
      try { localStorage.setItem(key(user.id), s.id) } catch { /* ignore */ }
      setSession(s); setMessages(s.messages || [])
    } catch (ex) { setErr(ex) } finally { setLoading(false) }
  }
  useEffect(() => { start() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages])

  const send = async (text) => {
    const q = (text ?? input).trim()
    if (!q || busy || !session) return
    setInput(''); setBusy(true); setErr(null)
    const userMsg = { id: `u${Date.now()}`, sender: 'user', content: q, lang }
    const botId = `b${Date.now()}`
    setMessages((m) => [...m, userMsg, { id: botId, sender: 'assistant', content: '', lang, streaming: true }])
    const patch = (fn) => setMessages((m) => m.map((x) => (x.id === botId ? fn(x) : x)))
    let finished = false
    try {
      await streamChat(session.id, q, lang, (ev) => {
        if (ev.type === 'delta') patch((x) => ({ ...x, content: x.content + ev.text }))
        else if (ev.type === 'replace') patch((x) => ({ ...x, content: ev.text }))
        else if (ev.type === 'done') {
          finished = true
          patch((x) => ({ ...x, content: ev.text, streaming: false, drift_flag: ev.drift_flag, source: ev.source, meta: { used: ev.used } }))
          if (ev.converted_question) setMessages((m) => m.map((x) => (x.id === userMsg.id ? { ...x, converted: ev.converted_question } : x)))
        }
      })
      // The stream closed without its last event: keep what arrived, drop an empty reply, and say so.
      if (!finished) {
        setErr({})
        setMessages((m) => m.filter((x) => x.id !== botId || x.content).map((x) => (x.id === botId ? { ...x, streaming: false } : x)))
      }
    } catch (ex) {
      setErr(ex)
      setMessages((m) => m.filter((x) => x.id !== botId))
    } finally { setBusy(false); sessions.reload() }
  }

  const suggestions = ['suggest1', 'suggest2', 'suggest3', 'suggest4']
  const when = (iso) => new Date(iso).toLocaleDateString(lang === 'as' ? 'as-IN' : 'en-IN', { day: 'numeric', month: 'short' })
  if (loading && !session) return <PageSkeleton rows={2} />
  return (
    <div>
      <PageTitle title={t('chat.title')} subtitle={t('chat.subtitle')}
        actions={<>
          <Button as={Link} to="/interview" variant="secondary" icon={Mic}>{t('chat.mock')}</Button>
          <Button variant="secondary" icon={MessageSquarePlus} onClick={() => start(true)}>{t('chat.new')}</Button>
        </>} />
      <div className="grid gap-5 lg:grid-cols-[260px_1fr]">
        <aside className="hidden lg:block" aria-label={t('chat.sessions')}>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">{t('chat.sessions')}</p>
          <ul className="space-y-1">
            {(sessions.data || []).map((s) => (
              <li key={s.id}>
                <button type="button" onClick={() => open(s.id)} aria-current={session?.id === s.id || undefined}
                  className={cx('flex w-full flex-col rounded-ctl px-3 py-2 text-left text-sm', session?.id === s.id ? 'bg-surface shadow-card ring-1 ring-line' : 'hover:bg-ink-50')}>
                  <span className="line-clamp-2 font-medium" lang={s.lang}>{s.title || t('chat.untitled')}</span>
                  <span className="mt-0.5 text-xs text-muted">{t(`lang.${s.lang}`)} · {when(s.created_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <section className="flex min-h-[60vh] flex-col rounded-card border border-line bg-surface shadow-card" aria-label={t('chat.title')}>
          <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-2.5 text-xs text-muted">
            <Sparkles className="h-4 w-4 text-muga-600" aria-hidden="true" />{t('chat.grounded')}
            {['ctx_profile', 'ctx_score', 'ctx_roadmap'].map((k) => <Badge key={k} tone="slate" className="!text-xs">{t(`chat.${k}`)}</Badge>)}
          </div>
          <ol className="flex-1 space-y-5 overflow-y-auto px-4 py-5" aria-live="polite">
            {!messages.length && (
              <li className="flex flex-col items-center py-8 text-center">
                <span className="flex h-12 w-12 items-center justify-center rounded-full bg-ink-900 text-muga-300"><Bot className="h-6 w-6" aria-hidden="true" /></span>
                <p className="mt-3 font-semibold">{t('chat.hello')}</p>
                <p className="mt-1 max-w-md text-sm text-muted">{t('chat.rules')}</p>
              </li>
            )}
            {messages.map((m) => {
              const mine = m.sender === 'user'
              return (
                <li key={m.id} className={cx('flex gap-3', mine && 'flex-row-reverse')}>
                  {mine ? <Avatar name={user.full_name} size={32} /> :
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-ink-900 text-muga-300" aria-hidden="true"><Bot className="h-4 w-4" /></span>}
                  <div className={cx('min-w-0 max-w-[85%]', mine && 'text-right')}>
                    <div lang={m.lang} className={cx('inline-block rounded-card px-4 py-2.5 text-left leading-relaxed',
                      mine ? 'rounded-tr-md bg-ink-800 text-white' : 'rounded-tl-md bg-ink-50 text-body')}>
                      <p className="sr-only">{mine ? t('chat.you') : t('chat.bot')}:</p>
                      {m.streaming && !m.content ? <Typing /> : <p className="whitespace-pre-line">{m.content}</p>}
                    </div>
                    {(m.converted || m.meta?.original) && (
                      <p className="mt-1 text-xs text-muted" lang="as">{t('chat.converted', { text: m.converted || m.content })}</p>
                    )}
                    {!mine && !m.streaming && (
                      <div className="mt-1 flex flex-wrap items-center gap-2">
                        <CopyBtn text={m.content} />
                        <SourceTag source={m.source || m.meta?.source} />
                        {m.meta?.used?.length > 0 && !/(Used:|ব্যৱহৃত তথ্য:)/.test(m.content) && (
                          <span className="text-xs text-muted">{t('chat.used')}: {m.meta.used.map((u) => t(`chat.ctx_${u}`, { defaultValue: u })).join(', ')}</span>
                        )}
                        {m.drift_flag && <Badge tone="muga">{t('chat.drift')}</Badge>}
                      </div>
                    )}
                  </div>
                </li>
              )
            })}
            <li ref={end} aria-hidden="true" />
          </ol>
          <div className="space-y-2 border-t border-line p-3 sm:p-4">
            <ul className="flex flex-wrap gap-2" aria-label={t('chat.suggestions')}>
              {suggestions.map((k) => (
                <li key={k}>
                  <button type="button" onClick={() => send(t(`chat.${k}`))} disabled={busy}
                    className="min-h-[36px] rounded-full border border-line bg-surface px-3 py-1 text-left text-sm text-ink-800 hover:border-muga-500 hover:bg-muga-100/40 disabled:opacity-50">
                    {t(`chat.${k}`)}
                  </button>
                </li>
              ))}
            </ul>
            <ErrorBox error={err} />
            <form className="flex flex-col gap-2 sm:flex-row sm:items-start" onSubmit={(e) => { e.preventDefault(); send() }}>
              <label htmlFor="chat-input" className="sr-only">{t('chat.placeholder')}</label>
              <div className="min-w-0 flex-1"><AssameseInput id="chat-input" value={input} onChange={setInput} placeholder={t('chat.placeholder')} onEnter={() => send()} /></div>
              <Button type="submit" busy={busy} disabled={!input.trim()} className="sm:mt-0">{t('chat.send')}</Button>
            </form>
          </div>
        </section>
      </div>
      {sessions.data?.length > 1 && (
        <details className="mt-4 lg:hidden">
          <summary className="flex min-h-[44px] cursor-pointer items-center gap-2 font-semibold"><MessagesSquare className="h-4 w-4" aria-hidden="true" />{t('chat.sessions')}</summary>
          <ul className="mt-2 space-y-1">{sessions.data.map((s) => (
            <li key={s.id}><button type="button" onClick={() => open(s.id)} className="w-full rounded-ctl px-3 py-2 text-left text-sm hover:bg-ink-50" lang={s.lang}>
              {s.title || t('chat.untitled')} <span className="text-xs text-muted">· {when(s.created_at)}</span></button></li>))}</ul>
        </details>
      )}
    </div>
  )
}

