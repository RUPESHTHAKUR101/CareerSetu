import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { useLoad } from '../hooks'
import { Badge, Button, Card, ErrorBox, Loading, PageTitle } from '../components/ui'

export function Jobs() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [assam, setAssam] = useState(false)
  const { data, error, loading, reload } = useLoad(() => api(`/jobs/recommended?lang=${lang}&assam_only=${assam}`), [lang, assam])
  return (
    <div>
      <PageTitle title={t('jobs.title')} subtitle={t('jobs.subtitle')} />
      <label className="mb-4 inline-flex items-center gap-2">
        <input type="checkbox" className="h-5 w-5 accent-brand-700" checked={assam} onChange={(e) => setAssam(e.target.checked)} />
        {t('jobs.filter_assam')}
      </label>
      {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : !data.jobs.length ? <p>{t('jobs.none')}</p> : (
        <ul className="grid gap-4 md:grid-cols-2">
          {data.jobs.map((j) => (
            <li key={j.id}>
              <Card className="flex h-full flex-col">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-semibold text-slate-900">{j.title}</h2>
                    <p className="text-slate-600">{j.company} · {j.location}</p>
                  </div>
                  <Badge tone={j.fit >= 70 ? 'green' : j.fit >= 45 ? 'amber' : 'slate'}>{t('jobs.fit', { n: Math.round(j.fit) })}</Badge>
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {j.is_demo && <Badge tone="blue">{t('jobs.demo')}</Badge>}
                  {j.is_assam && <Badge>{t('jobs.assam')}</Badge>}
                </div>
                {j.reason && <p lang={lang} className="mt-3 whitespace-pre-line leading-relaxed text-slate-800">{j.reason}</p>}
                <p className="mt-2 text-sm font-medium text-brand-800">{t(`jobs.${j.next_action}`)}</p>
                <div className="mt-auto pt-3">
                  <Link to={`/jobs/${j.id}`} className="font-semibold text-brand-800 underline">{t('jobs.view')}</Link>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function JobDetail() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data: j, error, loading, reload } = useLoad(() => api(`/jobs/${id}`), [id])
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [copied, setCopied] = useState(false)
  const [saved, setSaved] = useState(false)
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const write = async () => {
    setBusy(true); setErr(null)
    try { setDraft(await api('/drafts', { method: 'POST', body: { job_id: j.id, lang, draft_type: 'cover_letter' } })) }
    catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const save = async () => {
    try { await api('/applications', { method: 'POST', body: { job_id: j.id, stage: 'saved' } }); setSaved(true) } catch (ex) { setErr(ex) }
  }
  return (
    <div className="space-y-5">
      <PageTitle title={j.title} subtitle={`${j.company} · ${j.location}`} />
      <div className="flex flex-wrap gap-2">{j.is_demo && <Badge tone="blue">{t('jobs.demo')}</Badge>}<Badge tone="green">{t('jobs.fit', { n: Math.round(j.fit) })}</Badge></div>
      <div className="grid gap-5 md:grid-cols-2">
        <Card><h2 className="mb-2 font-semibold">{t('job.matched')}</h2>
          <ul className="flex flex-wrap gap-2">{j.matched_skills.map((s) => <li key={s}><Badge tone="green">{s}</Badge></li>)}</ul></Card>
        <Card><h2 className="mb-2 font-semibold">{t('job.missing')}</h2>
          <ul className="flex flex-wrap gap-2">{j.missing_skills.map((s) => <li key={s}><Badge tone="amber">{s}</Badge></li>)}</ul></Card>
      </div>
      <Card>
        <h2 className="mb-2 font-semibold">{t('job.description')}</h2>
        <p className="whitespace-pre-line text-slate-800" lang="en">{j.description}</p>
        <a href={j.original_url} target="_blank" rel="noreferrer" className="mt-3 inline-block font-semibold text-brand-800 underline">{t('job.original')}</a>
      </Card>
      <ErrorBox error={err} />
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} onClick={write}>{t('job.draft')}</Button>
        <Button variant="secondary" onClick={save} disabled={saved}>{saved ? t('job.saved') : t('job.save')}</Button>
      </div>
      {busy && <p role="status" className="text-brand-800">{t('job.drafting')}</p>}
      {draft && (
        <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
          <Card>
            <div className="mb-2 flex items-center justify-between">
              <h2 className="font-semibold">{t('job.draft_title')}</h2>
              <Button variant="ghost" onClick={() => { navigator.clipboard?.writeText(draft.body); setCopied(true) }}>{copied ? t('job.copied') : t('job.copy')}</Button>
            </div>
            <p className="mb-2 text-sm text-slate-600">{t('job.review_note')}</p>
            <p lang={draft.lang} className="whitespace-pre-line leading-relaxed">{draft.body}</p>
          </Card>
          <Card as="aside">
            <h2 className="mb-2 font-semibold">{t('job.claims')}</h2>
            <ol className="space-y-3">
              {draft.claims.map((c, i) => (
                <li key={i} className={`rounded-xl p-3 ${c.unsupported ? 'bg-red-50' : 'bg-brand-50'}`}>
                  <p lang={draft.lang} className="font-medium">{c.claim}</p>
                  <p className="mt-1 text-sm text-slate-700">{c.unsupported ? t('job.unsupported') : t('job.claim_line', { line: c.resume_line })}</p>
                </li>
              ))}
            </ol>
          </Card>
        </div>
      )}
    </div>
  )
}
