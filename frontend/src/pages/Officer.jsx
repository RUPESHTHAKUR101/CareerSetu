import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Briefcase, Database, Download, ExternalLink, Gauge, Plus, RefreshCw, Search, ShieldCheck, Users } from 'lucide-react'
import { api, tokens } from '../api'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import { BarList, ColumnChart } from '../components/charts'
import {
  Badge, Button, Card, DataTable, EmptyState, ErrorBox, Field, Input, Notice, Page, PageSkeleton, PageTitle, Progress, Select,
  Stat, Toggle, scoreTone, useToast,
} from '../components/ui'

const BASE = import.meta.env.VITE_API_URL || '/api/v1'

async function downloadCsv(lang) {
  const r = await fetch(`${BASE}/admin/cohort.csv?lang=${lang}`, { headers: { Authorization: `Bearer ${tokens.access}` } })
  if (!r.ok) throw new Error(String(r.status))
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(await r.blob()), download: 'career-setu-cohort.csv' })
  a.click(); URL.revokeObjectURL(a.href)
}

function MarketCard() {
  const { t, i18n } = useTranslation()
  const toast = useToast()
  const runs = useLoad(() => api('/admin/market/runs'), [])
  const [source, setSource] = useState('sample')
  const [busy, setBusy] = useState(false)
  const last = runs.data?.[0]
  const active = last && (last.status === 'queued' || last.status === 'running')
  useEffect(() => {
    if (!active) return undefined
    const id = setInterval(() => runs.reload(), 2000)
    return () => clearInterval(id)
  }, [active]) // eslint-disable-line react-hooks/exhaustive-deps
  const refresh = async () => {
    setBusy(true)
    try { await api(`/admin/market/refresh?source=${source}`, { method: 'POST' }); toast(t('market.started')); runs.reload() }
    catch { toast(t('common.error'), 'gamosa') } finally { setBusy(false) }
  }
  const when = (iso) => (iso ? new Date(iso).toLocaleString(i18n.language === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '–')
  const tone = { done: 'tea', failed: 'gamosa', running: 'muga', queued: 'slate' }
  return (
    <Card title={<span className="flex items-center gap-2 font-semibold"><Database className="h-4 w-4 text-muga-600" aria-hidden="true" />{t('market.title')}</span>}
      action={last && <Badge tone={last.is_sample ? 'muga' : 'tea'}>{last.is_sample ? t('market.sample') : t('market.live')}</Badge>}>
      <div className="grid gap-5 md:grid-cols-[1fr_280px]">
        <div>
          {runs.loading ? <PageSkeleton rows={0} /> : !last ? <p className="text-muted">{t('market.none')}</p> : (
            <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div><dt className="text-muted">{t('market.status')}</dt><dd className="mt-0.5"><Badge tone={tone[last.status]}>{t(`market.st_${last.status}`)}</Badge></dd></div>
              <div><dt className="text-muted">{t('market.source')}</dt><dd className="mt-0.5 font-medium">{t(`market.src_${last.source}`)}</dd></div>
              <div><dt className="text-muted">{t('market.postings')}</dt><dd className="mt-0.5 font-display text-xl font-semibold tnum">{last.postings}</dd></div>
              <div><dt className="text-muted">{t('market.when')}</dt><dd className="mt-0.5">{when(last.finished_at || last.started_at)}</dd></div>
            </dl>
          )}
          {last?.status === 'done' && <p className="mt-3 text-sm">{t('market.result', { s: last.snapshots, c: last.changed.length })}</p>}
          {last?.changed?.length > 0 && (
            <ul className="mt-2 flex flex-wrap gap-1.5">{last.changed.slice(0, 8).map((c) => (
              <li key={`${c.role}-${c.skill}`}><Badge tone={c.to > c.from ? 'tea' : 'slate'}>{c.skill} · {c.role}: {c.from} → {c.to}</Badge></li>))}</ul>
          )}
          {last?.errors?.length > 0 && <Notice tone="gamosa" className="mt-3">{last.errors.slice(0, 3).join(' · ')}</Notice>}
        </div>
        <div className="space-y-2">
          <Field id="m-source" label={t('market.source')}>
            <Select id="m-source" value={source} onChange={(e) => setSource(e.target.value)}>
              {['sample', 'rss', 'api', 'freehire'].map((x) => <option key={x} value={x}>{t(`market.src_${x}`)}</option>)}
            </Select>
          </Field>
          <Button icon={RefreshCw} busy={busy || active} onClick={refresh} className="w-full">{t('market.refresh')}</Button>
          <p className="text-xs text-muted">{t('market.note')}</p>
        </div>
      </div>
    </Card>
  )
}

export function Officer() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api(`/admin/cohort?lang=${lang}`), [lang])
  const drift = useLoad(() => api('/admin/drift'), [])
  if (loading) return <PageSkeleton rows={2} />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const pct = data.students_total ? (100 * data.students_consented) / data.students_total : 0
  return (
    <Page className="space-y-6">
      <PageTitle eyebrow={t('officer.eyebrow')} title={t('officer.title')} subtitle={t('officer.subtitle')}
        actions={<Button variant="secondary" icon={Download} onClick={() => downloadCsv(lang).then(() => toast(t('officer.csv_done'))).catch(() => toast(t('common.error'), 'gamosa'))}>{t('officer.csv')}</Button>} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat icon={Users} label={t('officer.students')} value={data.students_total} />
        <Stat icon={ShieldCheck} tone="tea" label={t('officer.consented')} value={data.students_consented} hint={t('officer.of_total', { p: Math.round(pct) })} />
        <Stat icon={Gauge} tone="muga" label={t('officer.avg_readiness')} value={data.average_readiness ?? '–'} />
        <Stat icon={Briefcase} label={t('officer.openings')} value={data.openings_posted} />
      </div>
      <Card title={t('officer.consent_title')}>
        <Progress value={pct} tone="tea" label={t('officer.consent_line', { c: data.students_consented, n: data.students_total })} showValue />
        <p className="mt-2 text-xs text-muted">{t('officer.consent_note')}</p>
      </Card>
      {!data.students_consented ? <EmptyState icon={Users} title={t('officer.none')} /> : (<>
        <div className="grid gap-5 lg:grid-cols-2">
          <Card title={t('officer.avg_by_role')}>
            {data.roles.length ? (
              <BarList label={t('officer.avg_by_role')} items={data.roles.map((r) => ({ key: r.role_id, label: `${r.role} · ${t('officer.gap_students', { count: r.students })}`,
                value: r.average_readiness ?? r.average_score ?? 0, tone: scoreTone(r.average_readiness ?? r.average_score ?? 0) === 'tea' ? 'tea' : 'ink' }))}
                valueFmt={(v, it) => { const r = data.roles.find((x) => x.role_id === it.key); return `${r.average_readiness ?? '–'} · ${t('officer.score_short')} ${r.average_score ?? '–'}` }} />
            ) : <p className="text-muted">{t('officer.none')}</p>}
            <p className="mt-3 text-xs text-muted">{t('officer.avg_note')}</p>
          </Card>
          <Card title={t('officer.gaps_title')}>
            {data.gaps.length ? (
              <BarList label={t('officer.gaps_title')} tone="gamosa" max={Math.max(...data.gaps.map((g) => g.students))}
                items={data.gaps.map((g) => ({ key: g.skill, label: g.skill, value: g.students }))}
                valueFmt={(v) => t('officer.gap_students', { count: v })} />
            ) : <p className="text-muted">{t('officer.none')}</p>}
          </Card>
        </div>
        <Card title={t('officer.histogram')}>
          <ColumnChart data={data.histogram} xKey="range" yKey="students" label={t('officer.histogram')} color="rgb(27 64 121)" />
        </Card>
      </>)}
      <MarketCard />
      {drift.data && <p className="text-sm text-muted">{t('officer.drift', { t: drift.data.assamese_calls, d: drift.data.drift_flags })}</p>}
    </Page>
  )
}

export function OfficerOpenings() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const toast = useToast()
  const list = useLoad(() => api('/admin/openings'), [])
  const roles = useLoad(() => api('/roles'), [])
  const empty = { title: '', company: '', location: '', description: '', original_url: '', role_id: '', is_assam: true }
  const [f, setF] = useState(empty)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? (v.target.type === 'checkbox' ? v.target.checked : v.target.value) : v }))
  const post = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      await api('/admin/jobs', { method: 'POST', body: { ...f, role_id: f.role_id || null } })
      toast(t('officer.posted')); setF(empty); list.reload()
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <Page className="space-y-6">
      <PageTitle title={t('officer.openings_title')} subtitle={t('officer.openings_sub')} />
      <div className="grid gap-5 lg:grid-cols-[1fr_400px]">
        <Card title={t('officer.posted_list')}>
          {list.loading ? <PageSkeleton rows={1} /> : list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : !list.data.length ? (
            <EmptyState icon={Briefcase} title={t('officer.no_openings')} />
          ) : (
            <ul className="divide-y divide-line">
              {list.data.map((o) => (
                <li key={o.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div><p className="font-semibold">{o.title}</p><p className="text-sm text-muted">{o.company} · {o.location}</p></div>
                  <div className="flex items-center gap-2">
                    <Badge tone={o.is_live ? 'tea' : 'slate'}>{t(o.is_live ? 'officer.live' : 'officer.closed')}</Badge>
                    <a href={o.original_url} target="_blank" rel="noreferrer" className="inline-flex h-9 w-9 items-center justify-center rounded-lg hover:bg-ink-50" aria-label={t('job.original')}>
                      <ExternalLink className="h-4 w-4" aria-hidden="true" /></a>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title={<span className="flex items-center gap-2 font-semibold"><Plus className="h-4 w-4" aria-hidden="true" />{t('officer.post_title')}</span>}>
          <form onSubmit={post} className="space-y-4">
            <Field id="j-title" label={t('officer.job_title')} required><Input id="j-title" value={f.title} onChange={set('title')} required minLength={2} /></Field>
            <Field id="j-company" label={t('officer.company')} required><Input id="j-company" value={f.company} onChange={set('company')} required minLength={2} /></Field>
            <Field id="j-loc" label={t('officer.location')}><Input id="j-loc" value={f.location} onChange={set('location')} /></Field>
            <Field id="j-role" label={t('officer.role')}>
              <Select id="j-role" value={f.role_id} onChange={set('role_id')}>
                <option value="">–</option>
                {(roles.data || []).map((r) => <option key={r.id} value={r.id}>{lang === 'as' ? r.title_as : r.title_en}</option>)}
              </Select>
            </Field>
            <Field id="j-desc" label={t('officer.description')} hint={t('officer.desc_hint')} required>
              <AssameseInput id="j-desc" multiline rows={5} value={f.description} onChange={set('description')} translitDefault={false} />
            </Field>
            <Field id="j-url" label={t('officer.url')} required><Input id="j-url" type="url" value={f.original_url} onChange={set('original_url')} required /></Field>
            <Toggle id="j-assam" checked={f.is_assam} onChange={set('is_assam')} label={t('officer.is_assam')} />
            <ErrorBox error={err} />
            <Button type="submit" busy={busy} className="w-full">{t('officer.post')}</Button>
          </form>
        </Card>
      </div>
    </Page>
  )
}

export function OfficerStudents() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data, error, loading, reload } = useLoad(() => api(`/admin/students?lang=${lang}`), [lang])
  const [q, setQ] = useState('')
  const [role, setRole] = useState('')
  const roles = useMemo(() => [...new Set((data || []).map((s) => s.target_role).filter(Boolean))].sort(), [data])
  if (loading) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const rows = data.filter((s) => (!role || s.target_role === role) && (!q.trim() || s.name.toLowerCase().includes(q.trim().toLowerCase())))
  return (
    <Page>
      <PageTitle title={t('officer.students_title')} subtitle={t('officer.students_sub')} />
      <Notice tone="tea" icon={ShieldCheck} className="mb-4">{t('officer.consent_note')}</Notice>
      <Card pad={false}>
        <div className="grid gap-3 border-b border-line p-4 sm:grid-cols-2">
          <Field id="st-q" label={t('officer.search')}>
            <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
              <Input id="st-q" value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" /></div>
          </Field>
          <Field id="st-role" label={t('officer.role')}>
            <Select id="st-role" value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="">{t('role.all')}</option>{roles.map((r) => <option key={r} value={r}>{r}</option>)}
            </Select>
          </Field>
        </div>
        <DataTable caption={t('officer.students_title')} empty={t('officer.none')} rows={rows} columns={[
          { key: 'name', label: t('officer.name'), render: (s) => <span className="font-medium">{s.name}</span> },
          { key: 'target_role', label: t('officer.role'), render: (s) => s.target_role || '–' },
          { key: 'latest_score', label: t('officer.score_short'), className: 'tnum', render: (s) => s.latest_score ?? '–' },
          { key: 'readiness', label: t('dash.readiness'), render: (s) => <Badge tone={scoreTone(s.readiness)}>{s.readiness}</Badge> },
          { key: 'roadmap_percent', label: t('dash.roadmap'), className: 'tnum', render: (s) => (s.roadmap_percent != null ? `${Math.round(s.roadmap_percent)}%` : '–') },
          { key: 'top_gaps', label: t('officer.gaps_short'), render: (s) => <span className="text-xs">{s.top_gaps.join(', ') || '–'}</span> },
        ]} />
      </Card>
    </Page>
  )
}
