import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api, streamChat } from '../api'
import { useAuth } from '../auth'
import AssameseInput from '../components/AssameseInput'
import { Badge, Button, Card, chipClass, ErrorBox, linkClass, Loading, PageTitle } from '../components/ui'

const key = (uid) => `cs_chat_${uid}`
const motion = () => (window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth')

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
  const end = useRef(null)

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
  // Once only: React's development mode runs effects twice, which would otherwise open two empty conversations.
  const started = useRef(false)
  useEffect(() => { if (!started.current) { started.current = true; start() } }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { end.current?.scrollIntoView({ behavior: motion(), block: 'end' }) }, [messages])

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
          patch((x) => ({ ...x, content: ev.text, streaming: false, drift_flag: ev.drift_flag, meta: { used: ev.used, source: ev.source } }))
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
    } finally { setBusy(false) }
  }

  if (loading) return <Loading />
  return (
    <div className="mx-auto flex max-w-3xl flex-col">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <PageTitle title={t('chat.title')} subtitle={t('chat.subtitle')} />
        <Button variant="secondary" onClick={() => start(true)}>{t('chat.new')}</Button>
      </div>
      {/* The conversation scrolls inside the card, so the question box stays on screen. */}
      <Card className="flex h-[calc(100dvh-20.5rem)] min-h-[30rem] flex-col !bg-subtle">
        <div data-lenis-prevent className="min-h-0 flex-1 overflow-y-auto" tabIndex={0} role="region" aria-label={t('chat.title')}>
          <ol className="space-y-4" aria-live="polite">
            {messages.map((m) => (
              <li key={m.id} className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div lang={m.lang} className={`max-w-[85%] rounded-xl px-4 py-3 ${m.sender === 'user' ? 'bg-accent text-on-accent' : 'bg-tint text-on-tint'}`}>
                  <p className="sr-only">{m.sender === 'user' ? t('chat.you') : t('chat.bot')}:</p>
                  <p className={`whitespace-pre-line ${m.streaming && !m.content ? 'animate-pulse text-muted' : ''}`}>{m.content || (m.streaming ? t('chat.thinking') : '')}</p>
                  {(m.converted || m.meta?.original) && (
                    <p className="mt-1 text-sm">{t('chat.converted', { text: m.converted || m.content })}</p>
                  )}
                  {m.sender === 'assistant' && !m.streaming && m.meta?.used?.length > 0 && !/(Used:|ব্যৱহৃত তথ্য:)/.test(m.content) && (
                    <p className="mt-2 text-sm text-muted">{t('chat.used')}: {m.meta.used.join(', ')}</p>
                  )}
                  {m.drift_flag && <p className="mt-1"><Badge tone="amber">{t('chat.drift')}</Badge></p>}
                </div>
              </li>
            ))}
          </ol>
          <div ref={end} />
        </div>
        {!messages.length && session && (
          <div className="mb-3 flex flex-wrap gap-2">
            {['suggest1', 'suggest2', 'suggest3'].map((k) => (
              <button key={k} type="button" onClick={() => send(t(`chat.${k}`))} className={`${chipClass} text-left`}>
                {t(`chat.${k}`)}
              </button>
            ))}
          </div>
        )}
        <ErrorBox error={err} onRetry={session ? undefined : () => start()} />
        {err?.code === 'consent_required' && <p className="mt-2"><Link to="/history" className={linkClass}>{t('chat.consent_link')}</Link></p>}
        <form className="mt-3 border-t border-line pt-3" onSubmit={(e) => { e.preventDefault(); send() }}>
          <label htmlFor="chat-input" className="sr-only">{t('chat.placeholder')}</label>
          <AssameseInput id="chat-input" value={input} onChange={setInput} placeholder={t('chat.placeholder')} onEnter={() => send()}
            action={<Button type="submit" busy={busy} disabled={!input.trim() || !session} className="w-full sm:w-auto">{t('chat.send')}</Button>} />
        </form>
      </Card>
    </div>
  )
}
