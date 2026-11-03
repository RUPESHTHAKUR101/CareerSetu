import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight, Bookmark, BookmarkCheck, Briefcase, CheckCircle2, ClipboardList, ExternalLink, MapPin, SlidersHorizontal, XCircle,
} from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks'
import { OutreachWriter } from '../components/Outreach'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Page, PageSkeleton, PageTitle, Segmented, Select, SourceTag, Toggle,
  cx, listItem, scoreTone, useToast,
} from '../components/ui'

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
  const [f, setF] = useState({ assam: false, role: '', loc: '', fit: 'all' })
  const range = { all: [0, 100], high: [70, 100], mid: [45, 70], low: [0, 45] }[f.fit]
  const roles = useLoad(() => api('/roles'), [])
  const qs = `lang=${lang}&assam_only=${f.assam}&min_fit=${range[0]}&max_fit=${range[1]}&limit=20${f.role ? `&role_id=${f.role}` : ''}${f.loc.trim() ? `&location=${encodeURIComponent(f.loc.trim())}` : ''}`
  const { data, error, loading, reload } = useLoad(() => api(`/jobs/recommended?${qs}`), [qs])
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? (v.target.type === 'checkbox' ? v.target.checked : v.target.value) : v }))
  return (
    <Page>
      <PageTitle title={t('jobs.title')} subtitle={t('jobs.subtitle')}
        actions={<Button as={Link} to="/applications" variant="secondary" icon={ClipboardList}>{t('nav.applications')}</Button>} />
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
        <div className="border-t border-line px-4 py-2"><Toggle id="f-assam" checked={f.assam} onChange={set('assam')} label={t('jobs.filter_assam')} /></div>
      </Card>
      {loading ? <PageSkeleton rows={2} /> : error ? <ErrorBox error={error} onRetry={reload} /> : !data.jobs.length ? (
        <EmptyState icon={Briefcase} title={t('jobs.none')} action={<Button variant="secondary" onClick={() => setF({ assam: false, role: '', loc: '', fit: 'all' })}>{t('jobs.clear')}</Button>} />
      ) : (<>
        <p className="mb-3 flex items-center gap-2 text-sm text-muted">{t('jobs.count', { count: data.jobs.length })}<SourceTag source={data.reasons_source} /></p>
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
                    {j.matched_skills.slice(0, 3).map((s) => <Badge key={s} tone="tea" icon={CheckCircle2}>{s}</Badge>)}
                    {j.missing_skills.slice(0, 2).map((s) => <Badge key={s} tone="gamosa" icon={XCircle}>{s}</Badge>)}
                  </div>
                  <div className="mt-3"><FactorBar factors={j.factors} /></div>
                  {j.reason && <p lang={lang} className="mt-3 whitespace-pre-line text-sm leading-relaxed">{j.reason}</p>}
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
  const { t } = useTranslation()
  const { data: j, error, loading, reload } = useLoad(() => api(`/jobs/${id}`), [id])
  // Skeleton only on first load: a reload after saving or drafting must not unmount the writer (and its draft).
  if (loading && !j) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const have = new Set(j.matched_skills)
  return (
    <Page className="space-y-5">
      <PageTitle eyebrow={j.company} title={j.title} subtitle={j.location}
        actions={<><SaveButton job={j} onSaved={reload} />
          <Button as="a" href={j.original_url} target="_blank" rel="noreferrer" variant="secondary" icon={ExternalLink}>{t('job.original')}</Button></>} />
      <div className="flex flex-wrap items-center gap-2">
        <FitRing value={j.fit} size={60} />
        {j.is_demo && <Badge tone="ink">{t('jobs.demo')}</Badge>}
        {j.is_assam && <Badge tone="muga">{t('jobs.assam')}</Badge>}
      </div>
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
      </Card>
      <Card title={t('job.description')}>
        <p className="whitespace-pre-line" lang="en">{j.description}</p>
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
