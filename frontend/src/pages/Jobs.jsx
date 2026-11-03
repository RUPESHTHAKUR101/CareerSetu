import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight, Bookmark, BookmarkCheck, Briefcase, CheckCircle2, ClipboardList, Clock, ExternalLink, Globe2, Link2, MapPin,
  Radar, SlidersHorizontal, Target, TriangleAlert, XCircle,
} from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks'
import { OutreachWriter } from '../components/Outreach'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Notice, Page, PageSkeleton, PageTitle, Segmented, Select, SourceTag,
  Toggle, WorkingPanel, cx, listItem, scoreTone, useToast,
} from '../components/ui'
import { useAuth } from '../auth'

const ago = (iso, lang) => {
  if (!iso) return ''
  const days = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 86400000))
  try { return new Intl.RelativeTimeFormat(lang === 'as' ? 'as-IN' : 'en-IN', { numeric: 'auto' }).format(-days, 'day') } catch { return '' }
}

// Where a posting came from and what kind of job it is: source, job type, work mode, age, and a ghost-job warning.
export function JobFacts({ j, lang, detailed = false }) {
  const { t } = useTranslation()
  return (
    <>
      {j.source === 'freehire' && <Badge tone="slate" icon={Globe2}>{t('live.via')}</Badge>}
      {j.employment_type && <Badge tone="ink">{t(`live.type_${j.employment_type}`, { defaultValue: j.employment_type })}</Badge>}
      {j.work_mode && <Badge tone="slate">{t(`live.mode_${j.work_mode}`, { defaultValue: j.work_mode })}</Badge>}
      {detailed && j.seniority && <Badge tone="slate">{t(`live.level_${j.seniority}`, { defaultValue: j.seniority })}</Badge>}
      {j.posted_at && j.source === 'freehire' && <Badge tone="slate" icon={Clock}>{ago(j.posted_at, lang)}</Badge>}
      {j.freshness?.warning && <Badge tone="muga" icon={TriangleAlert}>{t(`live.warn_${j.freshness.warning}`)}</Badge>}
    </>
  )
}

// Live jobs: fetch fresh FreeHire postings for the target role, or import one posting from its link.
function LiveJobs({ sources, kind, onFound }) {
  const { t } = useTranslation()
  const nav = useNavigate()
  const toast = useToast()
  const { user } = useAuth()
  const [busy, setBusy] = useState(false)
  const [link, setLink] = useState('')
  const [importing, setImporting] = useState(false)
  const [err, setErr] = useState(null)
  if (!sources?.freehire?.enabled) return null
  const hasRole = !!user?.profile?.target_role_ids?.length
  const find = async () => {
    setBusy(true); setErr(null)
    try {
      const r = await api('/jobs/discover', { method: 'POST', body: { kind: kind === 'all' ? null : kind } })
      toast(r.cached ? t('live.cached') : t('live.found', { count: r.created, total: r.fetched }))
      onFound()
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const importLink = async (e) => {
    e.preventDefault()
    setImporting(true); setErr(null)
    try { const j = await api('/jobs/import', { method: 'POST', body: { url: link.trim() } }); nav(`/jobs/${j.id}`) } catch (ex) { setErr(ex) } finally { setImporting(false) }
  }
  return (
    <Card className="mb-5">
      <div className="grid gap-4 lg:grid-cols-[1fr_minmax(0,420px)] lg:items-end">
        <div>
          <p className="flex items-center gap-2 font-semibold"><Radar className="h-4 w-4 text-muga-600" aria-hidden="true" />{t('live.title')}</p>
          <p className="mt-1 text-sm text-muted">{t('live.body')}</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {hasRole
              ? <Button icon={Radar} busy={busy} onClick={find}>{t('live.find')}</Button>
              : <Button as={Link} to="/role" variant="secondary" icon={Target}>{t('live.need_role')}</Button>}
            <span className="text-xs text-muted">{t('live.source_note')}</span>
          </div>
        </div>
        <form onSubmit={importLink} className="flex items-end gap-2">
          <Field id="live-link" className="min-w-0 flex-1" label={t('live.paste')}>
            <Input id="live-link" value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://freehire.me/jobs/…" inputMode="url" />
          </Field>
          <Button type="submit" variant="secondary" icon={Link2} busy={importing} disabled={link.trim().length < 6}>{t('live.import')}</Button>
        </form>
      </div>
      {busy && <div className="mt-4"><WorkingPanel title={t('live.working')} steps={[t('live.st_search'), t('live.st_skills'), t('live.st_rank')]} /></div>}
      {err && <div className="mt-3"><ErrorBox error={err} /></div>}
    </Card>
  )
}

const STAGES = ['saved', 'drafted', 'applied', 'interview', 'offer', 'rejected']

export function FitRing({ value, size = 52 }) {
  const { t } = useTranslation()
  const r = (size - 6) / 2
  const c = 2 * Math.PI * r
  const color = { tea: 'rgb(var(--tea-500))', muga: 'rgb(var(--muga-500))', gamosa: 'rgb(var(--gamosa-500))' }[scoreTone(value)]
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={t('jobs.fit', { n: Math.round(value) })}>
      <svg viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="rgb(var(--ink-50))" strokeWidth="5" fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth="5" fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - value / 100)} />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-xs font-bold tnum" aria-hidden="true">{Math.round(value)}%</span>
    </div>
  )
}

const FACTOR_TONE = { skills: 'bg-ink-700', experience: 'bg-tea-500', education: 'bg-ink-500', preference: 'bg-muga-500', location: 'bg-muga-300' }

// Stacked bar: each factor's contribution (score x weight) to the fit, with a legend. Computed in code.
export function FactorBar({ factors, detailed = false }) {
  const { t } = useTranslation()
  if (!factors?.length) return null
  const label = factors.map((f) => `${t(`jobs.f_${f.key}`)} ${Math.round(f.score)}`).join(', ')
  return (
    <div>
      <div className="flex h-2.5 overflow-hidden rounded-full bg-ink-50 ring-1 ring-inset ring-line" role="img" aria-label={`${t('jobs.factors')}: ${label}`}>
        {factors.map((f) => <span key={f.key} className={FACTOR_TONE[f.key]} style={{ width: `${f.score * f.weight}%` }} />)}
      </div>
      <ul className={cx('mt-2 grid gap-x-3 gap-y-1 text-xs text-muted', detailed ? 'sm:grid-cols-2' : 'grid-cols-2 sm:grid-cols-3')}>
        {factors.map((f) => (
          <li key={f.key} className="flex items-center gap-1.5">
            <span className={cx('h-2 w-2 shrink-0 rounded-sm', FACTOR_TONE[f.key])} aria-hidden="true" />
            <span className="truncate">{t(`jobs.f_${f.key}`)}</span>
            <span className="ml-auto tnum text-body">{Math.round(f.score)}{detailed && <span className="text-muted"> · {Math.round(f.weight * 100)}%</span>}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function SaveButton({ job, onSaved }) {
  const { t } = useTranslation()
  const toast = useToast()
  const [stage, setStage] = useState(job.stage)
  const save = async () => {
    if (stage) return
    await api('/applications', { method: 'POST', body: { job_id: job.id, stage: 'saved' } })
    setStage('saved'); toast(t('job.saved')); onSaved?.()
  }
  return (
    <Button variant="ghost" size="sm" icon={stage ? BookmarkCheck : Bookmark} onClick={save} aria-pressed={!!stage}>
      {stage ? t(`apps.stage_${stage}`) : t('job.save')}
    </Button>
  )
}

export function Jobs() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const blank = { assam: false, role: '', loc: '', fit: 'all', kind: 'all', source: '' }
  const [f, setF] = useState(blank)
  const range = { all: [0, 100], high: [70, 100], mid: [45, 70], low: [0, 45] }[f.fit]
  const roles = useLoad(() => api('/roles'), [])
  const sources = useLoad(() => api('/jobs/sources').catch(() => null), [])
  const qs = `lang=${lang}&assam_only=${f.assam}&min_fit=${range[0]}&max_fit=${range[1]}&limit=20${f.role ? `&role_id=${f.role}` : ''}${f.loc.trim() ? `&location=${encodeURIComponent(f.loc.trim())}` : ''}${f.kind !== 'all' ? `&kind=${f.kind}` : ''}${f.source ? `&source=${f.source}` : ''}`
  // The list first (fast); the AI's one-line reasons follow in a second request (the LLM can take several seconds).
  const { data, error, loading, reload } = useLoad(() => api(`/jobs/recommended?${qs}&reasons=false`), [qs])
  const [why, setWhy] = useState({ qs: null, by: {}, source: null })
  useEffect(() => {
    if (!data?.jobs?.length) return undefined
    let alive = true
    api(`/jobs/recommended?${qs}`).then((r) => {
      if (alive) setWhy({ qs, by: Object.fromEntries(r.jobs.map((x) => [x.id, x.reason])), source: r.reasons_source })
    }).catch(() => {})
    return () => { alive = false }
  }, [data, qs])
  const reasonOf = (j) => (why.qs === qs ? why.by[j.id] : null)
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? (v.target.type === 'checkbox' ? v.target.checked : v.target.value) : v }))
  return (
    <Page>
      <PageTitle title={t('jobs.title')} subtitle={t('jobs.subtitle')}
        actions={<Button as={Link} to="/applications" variant="secondary" icon={ClipboardList}>{t('nav.applications')}</Button>} />
      <LiveJobs sources={sources.data} kind={f.kind} onFound={reload} />
      <Card className="mb-5" pad={false}>
        <div className="grid gap-3 p-4 md:grid-cols-[1fr_1fr_auto] md:items-end">
          <Field id="f-role" label={t('jobs.role_filter')}>
            <Select id="f-role" value={f.role} onChange={set('role')}>
              <option value="">{t('jobs.role_target')}</option>
              {(roles.data || []).map((r) => <option key={r.id} value={r.id}>{lang === 'as' ? r.title_as : r.title_en}</option>)}
            </Select>
          </Field>
          <Field id="f-loc" label={t('jobs.location')}>
            <Input id="f-loc" value={f.loc} onChange={set('loc')} placeholder="Guwahati" />
          </Field>
          <div className="space-y-1.5">
            <p className="text-sm font-semibold"><SlidersHorizontal className="mr-1 inline h-4 w-4" aria-hidden="true" />{t('jobs.fit_range')}</p>
            <Segmented label={t('jobs.fit_range')} value={f.fit} onChange={set('fit')} size="sm"
              options={['all', 'high', 'mid', 'low'].map((v) => ({ value: v, label: t(`jobs.fit_${v}`) }))} />
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-2">
          <Toggle id="f-assam" checked={f.assam} onChange={set('assam')} label={t('jobs.filter_assam')} />
          <div className="flex flex-wrap items-center gap-2">
            <Segmented label={t('live.type')} value={f.kind} onChange={set('kind')} size="sm"
              options={['all', 'internship', 'full_time'].map((v) => ({ value: v, label: v === 'all' ? t('live.type_all') : t(`live.type_${v}`) }))} />
            {sources.data?.freehire?.enabled && (
              <Select aria-label={t('live.source')} value={f.source} onChange={set('source')} className="!py-1.5 text-sm">
                <option value="">{t('live.source_all')}</option>
                <option value="freehire">{t('live.source_freehire')}</option>
                <option value="seed">{t('live.source_seed')}</option>
              </Select>
            )}
          </div>
        </div>
      </Card>
      {loading ? <PageSkeleton rows={2} /> : error ? <ErrorBox error={error} onRetry={reload} /> : !data.jobs.length ? (
        <EmptyState icon={Briefcase} title={t('jobs.none')} body={sources.data?.freehire?.enabled ? t('live.empty_hint') : undefined} action={<Button variant="secondary" onClick={() => setF(blank)}>{t('jobs.clear')}</Button>} />
      ) : (<>
        <p className="mb-3 flex items-center gap-2 text-sm text-muted">{t('jobs.count', { count: data.jobs.length })}<SourceTag source={why.qs === qs ? why.source : null} /></p>
        <ul className="grid gap-4 md:grid-cols-2">
          {data.jobs.map((j, i) => (
            <motion.li key={j.id} variants={listItem} initial="hidden" animate="show" custom={i}>
              <Card className="flex h-full flex-col" pad={false}>
                <div className="flex flex-1 flex-col p-4">
                  <div className="flex items-start gap-3">
                    <FitRing value={j.fit} />
                    <div className="min-w-0 flex-1">
                      <h2 className="text-lg font-semibold leading-snug">{j.title}</h2>
                      <p className="text-sm text-muted">{j.company} · <MapPin className="inline h-3.5 w-3.5" aria-hidden="true" /> {j.location}</p>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {j.is_demo && <Badge tone="ink">{t('jobs.demo')}</Badge>}
                    {j.is_assam && <Badge tone="muga">{t('jobs.assam')}</Badge>}
                    <JobFacts j={j} lang={lang} />
                    {j.matched_skills.slice(0, 3).map((s) => <Badge key={s} tone="tea" icon={CheckCircle2}>{s}</Badge>)}
                    {j.missing_skills.slice(0, 2).map((s) => <Badge key={s} tone="gamosa" icon={XCircle}>{s}</Badge>)}
                  </div>
                  <div className="mt-3"><FactorBar factors={j.factors} /></div>
                  {reasonOf(j) ? <p lang={lang} className="mt-3 whitespace-pre-line text-sm leading-relaxed">{reasonOf(j)}</p>
                    : why.qs !== qs && <span className="mt-3 block h-4 w-3/4 animate-pulse rounded bg-ink-50" aria-hidden="true" />}
                  <p className="mt-2 text-sm font-medium text-ink-700">{t(`jobs.${j.next_action}`)}</p>
                </div>
                <div className="flex items-center justify-between border-t border-line px-3 py-2">
                  <SaveButton job={j} />
                  <Link to={`/jobs/${j.id}`} className="inline-flex min-h-[40px] items-center gap-1 rounded-ctl px-3 font-semibold text-ink-800 hover:bg-ink-50">
                    {t('jobs.view')}<ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </div>
              </Card>
            </motion.li>
          ))}
        </ul>
      </>)}
    </Page>
  )
}

export function JobDetail() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const nav = useNavigate()
  const { data: j, error, loading, reload } = useLoad(() => api(`/jobs/${id}`), [id])
  const [scoring, setScoring] = useState(false)
  const [scoreErr, setScoreErr] = useState(null)
  // Skeleton only on first load: a reload after saving or drafting must not unmount the writer (and its draft).
  if (loading && !j) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const have = new Set(j.matched_skills)
  const known = new Set(j.skills.map((s) => s.name_en.toLowerCase().replace(/[^a-z0-9]+/g, '-')))
  const extra = (j.skills_raw || []).filter((s) => !known.has(s)).slice(0, 12)
  const scoreForJob = async () => {
    setScoring(true); setScoreErr(null)
    try {
      const s = await api('/scores', { method: 'POST', body: { role_id: j.role_id, job_id: j.id, lang } })
      nav(`/score/${s.id}`)
    } catch (ex) { setScoreErr(ex); setScoring(false) }
  }
  return (
    <Page className="space-y-5">
      <PageTitle eyebrow={j.company} title={j.title} subtitle={j.location}
        actions={<><SaveButton job={j} onSaved={reload} />
          {j.role_id && <Button variant="secondary" icon={Target} busy={scoring} onClick={scoreForJob}>{t('live.score_job')}</Button>}
          <Button as="a" href={j.original_url} target="_blank" rel="noreferrer" variant="secondary" icon={ExternalLink}>{t(j.is_external ? 'live.apply' : 'job.original')}</Button></>} />
      {j.is_live === false && <Notice tone="gamosa" icon={TriangleAlert}>{t('live.closed')}</Notice>}
      <ErrorBox error={scoreErr} />
      <div className="flex flex-wrap items-center gap-2">
        <FitRing value={j.fit} size={60} />
        {j.is_demo && <Badge tone="ink">{t('jobs.demo')}</Badge>}
        {j.is_assam && <Badge tone="muga">{t('jobs.assam')}</Badge>}
        <JobFacts j={j} lang={lang} detailed />
      </div>
      {j.freshness?.warning && <Notice icon={TriangleAlert}>{t(`live.warn_${j.freshness.warning}_body`, { n: j.freshness.repost_count })}</Notice>}
      <Card title={t('jobs.factors')}>
        <FactorBar factors={j.factors} detailed />
        <p className="mt-3 text-xs text-muted">{t('jobs.factors_how')}</p>
      </Card>
      <Card title={t('job.compare')}>
        <div className="grid gap-5 md:grid-cols-2">
          <div>
            <p className="mb-2 text-sm font-semibold">{t('job.requirements')}</p>
            <ul className="space-y-1.5">
              {j.skills.map((s) => (
                <li key={s.skill_id} className="flex items-center gap-2 text-sm">
                  {have.has(s.name_en) ? <CheckCircle2 className="h-4 w-4 text-tea-500" aria-hidden="true" /> : <XCircle className={cx('h-4 w-4', s.must_have ? 'text-gamosa-500' : 'text-muga-600')} aria-hidden="true" />}
                  <span>{s.name_en}</span>
                  {s.must_have && <Badge tone="slate" className="!text-xs">{t('score.must')}</Badge>}
                  <span className="sr-only">{have.has(s.name_en) ? t('job.matched') : t('job.missing')}</span>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="mb-2 text-sm font-semibold">{t('job.your_skills')}</p>
            <ul className="flex flex-wrap gap-1.5">
              {(j.your_skills || []).map((s) => <li key={s}><Badge tone={have.has(s) ? 'tea' : 'slate'}>{s}</Badge></li>)}
            </ul>
            {!j.your_skills?.length && <p className="text-sm text-muted">{t('job.no_skills')}</p>}
          </div>
        </div>
        {extra.length > 0 && (
          <div className="mt-4 border-t border-line pt-3">
            <p className="mb-1.5 text-sm font-semibold">{t('live.also_asks')}</p>
            <ul className="flex flex-wrap gap-1.5">{extra.map((s) => <li key={s}><Badge tone="slate">{s.replace(/-/g, ' ')}</Badge></li>)}</ul>
            <p className="mt-1.5 text-xs text-muted">{t('live.also_asks_note')}</p>
          </div>
        )}
      </Card>
      <Card title={t('job.description')} action={j.source_url && (
        <a href={j.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-muted hover:text-body hover:underline">
          <Globe2 className="h-4 w-4" aria-hidden="true" />{t('live.listing')}</a>)}>
        <p className="whitespace-pre-line break-words" lang="en">{j.description}</p>
      </Card>
      <OutreachWriter job={j} onDraft={reload} />
    </Page>
  )
}

export function Applications() {
  const { t } = useTranslation()
  const toast = useToast()
  const { data, error, loading, reload, setData } = useLoad(() => api('/applications'), [])
  const [view, setView] = useState('board')
  const cols = useMemo(() => STAGES.map((s) => ({ stage: s, items: (data || []).filter((a) => a.stage === s || (s === 'interview' && a.stage === 'screening')) })), [data])
  if (loading) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const move = async (a, stage) => {
    setData(data.map((x) => (x.id === a.id ? { ...x, stage } : x)))
    try { await api('/applications', { method: 'POST', body: { job_id: a.job_id, stage, notes: a.notes } }); toast(t('apps.moved', { stage: t(`apps.stage_${stage}`) })) } catch { reload() }
  }
  const tone = { saved: 'slate', drafted: 'ink', applied: 'muga', interview: 'tea', offer: 'tea', rejected: 'gamosa' }
  return (
    <Page>
      <PageTitle title={t('apps.title')} subtitle={t('apps.subtitle')}
        actions={<Segmented label={t('apps.view')} value={view} onChange={setView}
          options={[{ value: 'board', label: t('apps.board') }, { value: 'table', label: t('apps.table') }]} />} />
      {!data.length ? (
        <EmptyState icon={ClipboardList} title={t('apps.empty')} body={t('apps.empty_body')} action={<Button as={Link} to="/jobs">{t('score.to_jobs')}</Button>} />
      ) : view === 'board' ? (
        <div className="-mx-4 overflow-x-auto px-4 pb-2 scrollbar-thin">
          <div className="grid min-w-[960px] grid-cols-6 gap-3">
            {cols.map(({ stage, items }) => (
              <section key={stage} className="rounded-card border border-line bg-ink-50/60 p-2" aria-label={t(`apps.stage_${stage}`)}>
                <h2 className="flex items-center justify-between px-1.5 py-1 text-sm font-semibold">{t(`apps.stage_${stage}`)}<span className="tnum text-muted">{items.length}</span></h2>
                <ul className="mt-1 space-y-2">
                  {items.map((a) => (
                    <li key={a.id} className="rounded-ctl border border-line bg-surface p-2.5 shadow-card">
                      <Link to={`/jobs/${a.job_id}`} className="block text-sm font-semibold hover:underline">{a.title}</Link>
                      <p className="text-xs text-muted">{a.company}</p>
                      <label className="mt-2 block">
                        <span className="sr-only">{t('apps.move')}</span>
                        <select value={a.stage === 'screening' ? 'interview' : a.stage} onChange={(e) => move(a, e.target.value)}
                          className="w-full rounded-lg border border-line bg-surface px-2 py-1 text-xs">
                          {STAGES.map((s) => <option key={s} value={s}>{t(`apps.stage_${s}`)}</option>)}
                        </select>
                      </label>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </div>
      ) : (
        <Card pad={false}>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead><tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <th scope="col" className="px-4 py-2">{t('officer.job_title')}</th><th scope="col" className="px-4 py-2">{t('officer.company')}</th>
                <th scope="col" className="px-4 py-2">{t('apps.stage')}</th></tr></thead>
              <tbody>{data.map((a) => (
                <tr key={a.id} className="border-b border-line/60 last:border-0">
                  <td className="px-4 py-2.5"><Link to={`/jobs/${a.job_id}`} className="font-medium hover:underline">{a.title}</Link></td>
                  <td className="px-4 py-2.5 text-muted">{a.company}</td>
                  <td className="px-4 py-2.5"><Badge tone={tone[a.stage] || 'slate'}>{t(`apps.stage_${a.stage === 'screening' ? 'interview' : a.stage}`)}</Badge></td>
                </tr>))}</tbody>
            </table>
          </div>
        </Card>
      )}
    </Page>
  )
}
