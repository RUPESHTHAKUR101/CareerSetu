import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Lightbulb, Mic, RotateCcw, Star } from 'lucide-react'
import { api } from '../api'
import AssameseInput from '../components/AssameseInput'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Page, PageTitle, Progress, SourceTag, WorkingPanel, cx,
} from '../components/ui'

export function Interview() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [set, setSet] = useState(null)
  const [i, setI] = useState(0)
  const [answer, setAnswer] = useState('')
  const [results, setResults] = useState({})
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const start = async () => {
    setBusy(true); setErr(null); setResults({}); setI(0); setAnswer('')
    try { setSet(await api('/interview/questions', { method: 'POST', body: { lang } })) } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const submit = async () => {
    const q = set.questions[i]
    setBusy(true); setErr(null)
    try {
      const fb = await api('/interview/feedback', { method: 'POST', body: { role_id: set.role_id, question: q.question, tip: q.tip, answer, lang } })
      setResults((r) => ({ ...r, [i]: { answer, ...fb } }))
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const next = () => { setI((x) => x + 1); setAnswer('') }
  if (!set) {
    return (
      <Page className="mx-auto max-w-3xl">
        <PageTitle eyebrow={t('interview.eyebrow')} title={t('interview.title')} subtitle={t('interview.subtitle')} />
        <ErrorBox error={err} />
        {err?.code === 'validation_error' ? <EmptyState title={t('interview.need_role')} action={<Button as={Link} to="/role">{t('role.title')}</Button>} /> : (
          <Card>
            <ul className="mb-5 space-y-2 text-sm text-muted">
              {['how_1', 'how_2', 'how_3'].map((k) => <li key={k} className="flex gap-2"><Star className="mt-0.5 h-4 w-4 shrink-0 text-muga-600" aria-hidden="true" />{t(`interview.${k}`)}</li>)}
            </ul>
            {busy ? <WorkingPanel steps={[t('interview.preparing')]} /> : <Button icon={Mic} size="lg" onClick={start}>{t('interview.start')}</Button>}
          </Card>
        )}
      </Page>
    )
  }
  const q = set.questions[i]
  const res = results[i]
  const doneAll = i >= set.questions.length
  const avg = Object.values(results).length ? Object.values(results).reduce((a, r) => a + r.rating, 0) / Object.values(results).length : 0
  return (
    <Page className="mx-auto max-w-3xl space-y-5">
      <PageTitle eyebrow={set.role} title={t('interview.title')} actions={<><SourceTag source={set.source} />
        <Button variant="secondary" icon={RotateCcw} onClick={start}>{t('interview.restart')}</Button></>} />
      <Progress value={(100 * Math.min(i, set.questions.length)) / set.questions.length} tone="muga"
        label={t('interview.progress', { i: Math.min(i + 1, set.questions.length), n: set.questions.length })} />
      {doneAll ? (
        <Card title={t('interview.summary')}>
          <p className="font-display text-4xl font-semibold tnum">{avg.toFixed(1)}<span className="text-base text-muted"> / 5</span></p>
          <ol className="mt-4 space-y-3">
            {set.questions.map((qq, k) => (
              <li key={k} className="rounded-ctl border border-line p-3" lang={lang}>
                <p className="font-medium">{qq.question}</p>
                {results[k] && <p className="mt-1 text-sm text-muted">{results[k].feedback}</p>}
              </li>
            ))}
          </ol>
        </Card>
      ) : (
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wider text-muga-700">{t('interview.question', { n: i + 1 })}</p>
          <h2 className="mt-1 text-xl font-semibold" lang={lang}>{q.question}</h2>
          {q.tip && <p className="mt-2 flex gap-2 text-sm text-muted" lang={lang}><Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-muga-600" aria-hidden="true" />{q.tip}</p>}
          {!res ? (
            <div className="mt-4 space-y-3">
              <Field id="iv-answer" label={t('interview.your_answer')}>
                <AssameseInput id="iv-answer" multiline rows={5} value={answer} onChange={setAnswer} />
              </Field>
              <ErrorBox error={err} />
              <div className="flex gap-2">
                <Button busy={busy} disabled={!answer.trim()} onClick={submit}>{t('interview.get_feedback')}</Button>
                <Button variant="ghost" onClick={next}>{t('interview.skip')}</Button>
              </div>
            </div>
          ) : (
            <div className="mt-4 space-y-3" lang={lang}>
              {res.converted_answer && <p className="text-xs text-muted" lang="as">{t('chat.converted', { text: res.converted_answer })}</p>}
              <div className="flex items-center gap-2"><span className="sr-only">{t('interview.rating')}</span>
                {[1, 2, 3, 4, 5].map((n) => <Star key={n} className={cx('h-5 w-5', n <= res.rating ? 'fill-muga-500 text-muga-500' : 'text-line')} aria-hidden="true" />)}
                <Badge tone="muga">{res.rating}/5</Badge><SourceTag source={res.source} /></div>
              <p>{res.feedback}</p>
              {res.better_answer && <div className="rounded-ctl bg-tea-100/50 p-3"><p className="text-sm font-semibold">{t('interview.better')}</p><p className="mt-1">{res.better_answer}</p></div>}
              <Button onClick={next}>{i + 1 < set.questions.length ? t('interview.next') : t('interview.finish')}</Button>
            </div>
          )}
        </Card>
      )}
    </Page>
  )
}
