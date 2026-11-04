import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router-dom'
import { safeUrl } from '../format'
import { api } from '../api'
import { useLoad } from '../hooks'
import { Badge, BusyNote, Button, ButtonLink, Card, checkboxClass, Empty, ErrorBox, Field, inputClass, linkClass, Loading, Notice, PageTitle } from '../components/ui'

// Some postings have no location (officer-posted ones may leave it blank).
const where = (j) => [j.company, j.location].filter(Boolean).join(' · ')

const SORTS = ['best', 'fit', 'recent']
const group = (fit) => (fit >= 70 ? 'best' : fit >= 45 ? 'good' : 'stretch')

// Live postings come from FreeHire only. On the first visit the profile's searches run (the server keeps each one for 20
// minutes); "Fetch live jobs" runs them again now.
function LiveFetch({ onDone }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [last, setLast] = useState(null)
  const [err, setErr] = useState(null)
  const started = useRef(false)
  const run = async (force) => {
    setBusy(true); setErr(null)
    try { setLast(await api('/jobs/discover', { method: 'POST', body: { force } })); onDone() }
    catch (ex) { if (!(ex.code === 'no_target_role' && !force)) setErr(ex) } finally { setBusy(false) }
  }
  useEffect(() => { if (!started.current) { started.current = true; run(false) } }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">{t('live.title')}</h2>
          <p className="text-sm text-muted">{t('live.source_note')}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button busy={busy} onClick={() => run(true)}>{t('live.refresh')}</Button>
          <ButtonLink to="/profile" variant="secondary">{t('jobs.edit_prefs')}</ButtonLink>
        </div>
      </div>
      {busy && <BusyNote>{t('live.working')}</BusyNote>}
      {last?.queries?.length > 0 && (
        <p className="text-sm text-muted">{t('live.queries', { q: last.queries.join(' · ') })}
          {last.errors?.length > 0 && <span className="text-danger"> · {t('live.partial_fail', { n: last.errors.length })}</span>}</p>
      )}
      <ErrorBox error={err} />
    </Card>
  )
}

export function Jobs() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [assam, setAssam] = useState(false)
  const [kind, setKind] = useState('')
  const [sort, setSort] = useState('fit')
  const [qInput, setQInput] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  useEffect(() => { const id = setTimeout(() => { setQ(qInput.trim()); setPage(1) }, 350); return () => clearTimeout(id) }, [qInput])
  const qs = `lang=${lang}&assam_only=${assam}&sort=${sort}&limit=${20 * page}${q ? `&q=${encodeURIComponent(q)}` : ''}${kind ? `&kind=${kind}` : ''}`
  // The list first (fast); the AI's one-line reasons follow in a second request.
  const { data, error, loading, reload } = useLoad(() => api(`/jobs/recommended?${qs}&reasons=false`), [qs])
  const [why, setWhy] = useState({ qs: null, by: {} })
  useEffect(() => {
    if (!data?.jobs?.length) return undefined
    let alive = true
    api(`/jobs/recommended?${qs}`).then((r) => { if (alive) setWhy({ qs, by: Object.fromEntries(r.jobs.map((x) => [x.id, x.reason])) }) }).catch(() => {})
    return () => { alive = false }
  }, [data, qs])
  const reset = () => { setQInput(''); setQ(''); setKind(''); setAssam(false); setSort('fit'); setPage(1) }
  return (
    <div className="space-y-5">
      <PageTitle title={t('jobs.title')} subtitle={t('jobs.subtitle')} />
      <LiveFetch onDone={reload} />
      <Card className="grid gap-4 md:grid-cols-[1fr_auto_auto] md:items-end">
        <Field id="job-q" label={t('jobs.search')}>
          <input id="job-q" type="search" className={inputClass} value={qInput} onChange={(e) => setQInput(e.target.value)} placeholder={t('jobs.search_ph')} />
        </Field>
        <Field id="job-kind" label={t('live.type')}>
          <select id="job-kind" className={inputClass} value={kind} onChange={(e) => { setKind(e.target.value); setPage(1) }}>
            <option value="">{t('live.type_all')}</option>
            <option value="internship">{t('live.type_internship')}</option>
            <option value="full_time">{t('live.type_full_time')}</option>
          </select>
        </Field>
        <Field id="job-sort" label={t('jobs.sort')}>
          <select id="job-sort" className={inputClass} value={sort} onChange={(e) => { setSort(e.target.value); setPage(1) }}>
            {SORTS.map((v) => <option key={v} value={v}>{t(`jobs.sort_${v}`)}</option>)}
          </select>
        </Field>
        <label className="inline-flex cursor-pointer items-center gap-2 md:col-span-3">
          <input type="checkbox" className={checkboxClass} checked={assam} onChange={(e) => { setAssam(e.target.checked); setPage(1) }} />
          {t('jobs.filter_assam')}
        </label>
      </Card>
      {loading && !data ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : !data.jobs.length ? (
        data.empty_reason === 'no_jobs_fetched'
          ? <Empty><p className="font-semibold text-fg">{t('jobs.none_fetched')}</p><p className="mt-1">{t('jobs.none_fetched_body')}</p></Empty>
          : <Empty><p className="font-semibold text-fg">{t('jobs.none')}</p><p className="mt-1">{t('jobs.none_body')}</p>
              <Button variant="secondary" className="mt-3" onClick={reset}>{t('jobs.clear')}</Button></Empty>
      ) : (<>
        <p className="text-sm text-muted">{t('jobs.count_of', { count: data.jobs.length, total: data.total })}</p>
        <ul className="grid gap-4 md:grid-cols-2">
          {data.jobs.map((j, i) => (
            <li key={j.id} className="contents">
              {sort !== 'recent' && (i === 0 || group(data.jobs[i - 1].fit) !== group(j.fit)) && (
                <h2 className="pt-2 text-lg font-semibold text-fg md:col-span-2">{t(`jobs.group_${group(j.fit)}`)}</h2>
              )}
              <div>
              <Card className="flex h-full flex-col">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h2 className="text-xl font-semibold text-fg">{j.title}</h2>
                    <p className="text-muted">{where(j)}</p>
                  </div>
                  <span className="shrink-0"><Badge tone={j.fit >= 70 ? 'red' : 'slate'}>{t('jobs.fit', { n: Math.round(j.fit) })}</Badge></span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {j.is_assam && <Badge>{t('jobs.assam')}</Badge>}
                  {j.employment_type && <Badge>{t(`live.type_${j.employment_type}`, { defaultValue: j.employment_type })}</Badge>}
                  {j.matched_skills.slice(0, 3).map((s) => <Badge key={s}>✓ {s}</Badge>)}
                  {(j.transferable || []).slice(0, 1).map((x) => <Badge key={x.skill}>{t('jobs.transfer', { via: x.via, skill: x.skill })}</Badge>)}
                  {j.missing_skills.slice(0, 2).map((s) => <Badge key={s} tone="red">{s}</Badge>)}
                </div>
                {j.skills_estimated && <p className="mt-2 text-xs text-muted">{t('jobs.estimated')}</p>}
                <ul className="mt-3 grid grid-cols-5 gap-1 text-center text-xs text-muted" aria-label={t('jobs.factors')}>
                  {j.factors.map((f) => <li key={f.key} className="rounded-md bg-subtle px-1 py-1"><span className="block truncate">{t(`jobs.f_${f.key}`)}</span><span className="font-semibold tabular-nums text-fg">{Math.round(f.score)}</span></li>)}
                </ul>
                {(why.qs === qs ? why.by[j.id] : null) && <p lang={lang} className="mt-3 whitespace-pre-line text-fg">{why.by[j.id]}</p>}
                <div className="mt-auto flex flex-wrap items-center justify-between gap-3 pt-4">
                  <p className="text-sm font-semibold text-accent">{t(`jobs.${j.next_action}`)}</p>
                  <ButtonLink to={`/jobs/${j.id}`} variant="secondary">{t('jobs.view')}</ButtonLink>
                </div>
              </Card>
              </div>
            </li>
          ))}
        </ul>
        {data.has_more && <div className="flex justify-center"><Button variant="secondary" busy={loading} onClick={() => setPage((n) => n + 1)}>{t('jobs.more', { n: data.total - data.jobs.length })}</Button></div>}
      </>)}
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
      <PageTitle title={j.title} subtitle={where(j)} />
      <div className="flex flex-wrap gap-2">
        <Badge tone="red">{t('jobs.fit', { n: Math.round(j.fit) })}</Badge>
        {j.source === 'freehire' && <Badge>{t('live.via')}</Badge>}
        {j.employment_type && <Badge>{t(`live.type_${j.employment_type}`, { defaultValue: j.employment_type })}</Badge>}
        {j.education_level && <Badge>{t('job.education', { level: j.education_level })}</Badge>}
        {j.experience_years_min != null && <Badge>{t('job.experience', { n: j.experience_years_min })}</Badge>}
        {j.salary && <Badge>{String(j.salary)}</Badge>}
      </div>
      {j.is_live === false && <Notice tone="danger">{t('live.closed')}</Notice>}
      {(j.summary || j.requirements?.length > 0) && (
        <Card>
          <h2 className="mb-2 text-xl font-semibold">{t('job.summary')}</h2>
          {j.summary && <p lang="en">{j.summary}</p>}
          {j.requirements?.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-5" lang="en">{j.requirements.map((r, i) => <li key={i}>{r.text}</li>)}</ul>}
          <p className="mt-2 text-sm text-muted">{t('job.from_posting')}</p>
        </Card>
      )}
      <Card>
        <h2 className="mb-3 text-xl font-semibold">{t('jobs.factors')}</h2>
        <ul className="grid gap-2 sm:grid-cols-5">
          {j.factors.map((f) => <li key={f.key} className="rounded-lg bg-subtle p-2 text-sm"><span className="block text-muted">{t(`jobs.f_${f.key}`)} · {Math.round(f.weight * 100)}%</span><span className="text-xl font-semibold tabular-nums">{Math.round(f.score)}</span></li>)}
        </ul>
        <p className="mt-2 text-sm text-muted">{t('jobs.factors_how')}</p>
      </Card>
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} onClick={write}>{t('job.draft')}</Button>
        <Button variant="secondary" onClick={save} disabled={saved}>{saved ? t('job.saved') : t('job.save')}</Button>
      </div>
      <ErrorBox error={err} />
      {busy && <BusyNote>{t('job.drafting')}</BusyNote>}
      {draft && (
        <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
          <Card>
            <div className="mb-2 flex items-center justify-between gap-2">
              <h2 className="text-xl font-semibold">{t('job.draft_title')}</h2>
              <Button variant="ghost" onClick={() => { navigator.clipboard?.writeText(draft.body); setCopied(true) }}>{copied ? t('job.copied') : t('job.copy')}</Button>
            </div>
            <p className="mb-2 text-sm text-muted">{t('job.review_note')}</p>
            <p lang={draft.lang} className="whitespace-pre-line">{draft.body}</p>
          </Card>
          <Card as="aside">
            <h2 className="mb-3 text-xl font-semibold">{t('job.claims')}</h2>
            <ol className="space-y-3">
              {draft.claims.map((c, i) => (
                <li key={i} className={`rounded-lg p-3 ${c.unsupported ? 'bg-danger-soft' : 'bg-subtle'}`}>
                  <p lang={draft.lang} className="font-semibold">{c.claim}</p>
                  <p className={`mt-1 text-sm ${c.unsupported ? 'text-danger' : 'text-muted'}`}>{c.unsupported ? t('job.unsupported') : t('job.claim_line', { line: c.resume_line })}</p>
                </li>
              ))}
            </ol>
          </Card>
        </div>
      )}
      <div className="grid gap-5 md:grid-cols-2">
        <Card><h2 className="mb-3 text-xl font-semibold">{t('job.matched')}</h2>
          {j.matched_skills.length
            ? <ul className="flex flex-wrap gap-2">{j.matched_skills.map((s) => <li key={s}><Badge tone="green">{s}</Badge></li>)}</ul>
            : <p className="text-muted">{t('history.empty')}</p>}</Card>
        <Card><h2 className="mb-3 text-xl font-semibold">{t('job.missing')}</h2>
          {j.missing_skills.length
            ? <ul className="flex flex-wrap gap-2">{j.missing_skills.map((s) => <li key={s}><Badge tone="amber">{s}</Badge></li>)}</ul>
            : <p className="text-muted">{t('roadmap.no_gaps')}</p>}</Card>
      </div>
      <Card>
        <h2 className="mb-2 text-xl font-semibold">{t('job.description')}</h2>
        <p className="whitespace-pre-line text-fg" lang="en">{j.description}</p>
        {safeUrl(j.original_url) && <a href={j.original_url} target="_blank" rel="noopener noreferrer" className={`mt-3 inline-block py-1 ${linkClass}`}>{t('live.apply')}</a>}
      </Card>
    </div>
  )
}
