import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, streamChat } from '../api'
import { useAuth } from '../auth'
import AssameseInput from '../components/AssameseInput'
import { Badge, Button, Card, ErrorBox, Loading, PageTitle } from '../components/ui'

const key = (uid) => `cs_chat_${uid}`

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
    try {
      await streamChat(session.id, q, lang, (ev) => {
        if (ev.type === 'delta') patch((x) => ({ ...x, content: x.content + ev.text }))
        else if (ev.type === 'replace') patch((x) => ({ ...x, content: ev.text }))
        else if (ev.type === 'done') {
          patch((x) => ({ ...x, content: ev.text, streaming: false, drift_flag: ev.drift_flag, meta: { used: ev.used, source: ev.source } }))
          if (ev.converted_question) setMessages((m) => m.map((x) => (x.id === userMsg.id ? { ...x, converted: ev.converted_question } : x)))
        }
      })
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
      <Card className="flex min-h-[50vh] flex-col">
        <ol className="flex-1 space-y-4" aria-live="polite">
          {messages.map((m) => (
            <li key={m.id} className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div lang={m.lang} className={`max-w-[85%] rounded-2xl px-4 py-3 leading-relaxed ${m.sender === 'user' ? 'bg-brand-700 text-white' : 'bg-slate-100 text-slate-900'}`}>
                <p className="sr-only">{m.sender === 'user' ? t('chat.you') : t('chat.bot')}:</p>
                <p className="whitespace-pre-line">{m.content || (m.streaming ? t('chat.thinking') : '')}</p>
                {(m.converted || m.meta?.original) && (
                  <p className="mt-1 text-xs opacity-80">{t('chat.converted', { text: m.converted || m.content })}</p>
                )}
                {m.sender === 'assistant' && !m.streaming && m.meta?.used?.length > 0 && !/(Used:|ব্যৱহৃত তথ্য:)/.test(m.content) && (
                  <p className="mt-2 text-xs text-slate-600">{t('chat.used')}: {m.meta.used.join(', ')}</p>
                )}
                {m.drift_flag && <p className="mt-1"><Badge tone="amber">{t('chat.drift')}</Badge></p>}
              </div>
            </li>
          ))}
        </ol>
        <div ref={end} />
        {!messages.length && (
          <div className="mb-3 flex flex-wrap gap-2">
            {['suggest1', 'suggest2', 'suggest3'].map((k) => (
              <button key={k} type="button" onClick={() => send(t(`chat.${k}`))}
                className="rounded-full bg-brand-50 px-3 py-1.5 text-left text-brand-900 ring-1 ring-brand-200 hover:bg-brand-100">
                {t(`chat.${k}`)}
              </button>
            ))}
          </div>
        )}
        <ErrorBox error={err} />
        <form className="mt-3 space-y-2" onSubmit={(e) => { e.preventDefault(); send() }}>
          <label htmlFor="chat-input" className="sr-only">{t('chat.placeholder')}</label>
          <AssameseInput id="chat-input" value={input} onChange={setInput} placeholder={t('chat.placeholder')} onEnter={() => send()} />
          <Button type="submit" busy={busy} disabled={!input.trim()} className="w-full sm:w-auto">{t('chat.send')}</Button>
        </form>
      </Card>
    </div>
  )
}
