import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ArrowDownRight, ArrowUpRight, LineChart as LineIcon, Minus, RefreshCw, Target } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks'
import { SrTable } from '../components/charts'
import { Badge, Button, Card, EmptyState, ErrorBox, Notice, Page, PageSkeleton, PageTitle, Select, cx, useToast } from '../components/ui'

export function Delta({ value, unit = '' }) {
  const { t } = useTranslation()
  if (value === null || value === undefined) return <span className="text-sm text-muted">–</span>
  const up = value > 0
  const flat = value === 0
  const Icon = flat ? Minus : up ? ArrowUpRight : ArrowDownRight
  return (
    <span className={cx('inline-flex items-center gap-0.5 font-semibold tnum', flat ? 'text-muted' : up ? 'text-tea-700' : 'text-gamosa-700')}
      aria-label={t('progress.delta_aria', { v: `${up ? '+' : ''}${value}${unit}` })}>
      <Icon className="h-4 w-4" aria-hidden="true" />{up ? '+' : ''}{value}{unit}
    </span>
  )
}

export function Progress() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const toast = useToast()
  const [role, setRole] = useState('')
  const [busy, setBusy] = useState(false)
  const { data, error, loading, reload } = useLoad(() => api(`/progress?lang=${lang}${role ? `&role_id=${role}` : ''}`), [lang, role])
  if (loading && !data) return <PageSkeleton rows={2} />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const when = (iso) => new Date(iso).toLocaleDateString(lang === 'as' ? 'as-IN' : 'en-IN', { day: 'numeric', month: 'short' })
  const reassess = async () => {
    setBusy(true)
    try { await api('/scores', { method: 'POST', body: { role_id: data.role.id, lang } }); toast(t('progress.reassessed')); reload() }
    catch { toast(t('common.error'), 'gamosa') } finally { setBusy(false) }
  }
  if (!data.points.length) {
    return (
      <Page>
        <PageTitle title={t('progress.title')} subtitle={t('progress.subtitle')} />
        <EmptyState icon={LineIcon} title={t('progress.empty')} body={t('progress.empty_body')} action={<Button as={Link} to="/role" icon={Target}>{t('dash.get_score')}</Button>} />
      </Page>
    )
  }
  const rows = data.points.map((p) => ({ ...p, label: when(p.date) }))
  const last = rows[rows.length - 1]
  return (
    <Page className="space-y-6">
      <PageTitle eyebrow={t('progress.eyebrow')} title={t('progress.title')} subtitle={data.role ? t('dash.for_role', { role: data.role.title }) : ''}
        actions={<>
          {data.roles.length > 1 && <Select aria-label={t('dash.target')} value={role || data.role.id} onChange={(e) => setRole(e.target.value)}>
            {data.roles.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}</Select>}
          <Button icon={RefreshCw} busy={busy} onClick={reassess}>{t('progress.reassess')}</Button>
        </>} />
      {data.has_demo && <Notice tone="muga">{t('progress.demo_note')}</Notice>}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card><p className="text-sm text-muted">{t('progress.latest')}</p><p className="mt-1 font-display text-4xl font-semibold tnum">{last.total}</p></Card>
        <Card><p className="text-sm text-muted">{t('progress.since_last')}</p><p className="mt-2 text-2xl"><Delta value={data.since_last} /></p></Card>
        <Card><p className="text-sm text-muted">{t('progress.since_first')}</p><p className="mt-2 text-2xl"><Delta value={data.since_first} /></p></Card>
      </div>
      <Card title={t('progress.chart')}>
        <figure>
          <div className="h-72" aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rows} margin={{ top: 10, right: 16, bottom: 0, left: -12 }}>
                <CartesianGrid vertical={false} stroke="rgb(var(--line))" />
                <XAxis dataKey="label" tick={{ fontSize: 12, fill: 'rgb(var(--muted))' }} tickLine={false} axisLine={{ stroke: 'rgb(var(--line))' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: 'rgb(var(--muted))' }} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ borderRadius: 10, border: '1px solid rgb(var(--line))', fontSize: 13, background: 'rgb(var(--surface))', color: 'rgb(var(--body))' }} />
                <Legend wrapperStyle={{ fontSize: 13 }} formatter={(v) => <span className="text-body">{v}</span>} />
                <Line type="monotone" dataKey="total" name={t('progress.score')} stroke="rgb(var(--ink-700))" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="readiness" name={t('dash.readiness')} stroke="rgb(var(--muga-500))" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <SrTable caption={t('progress.chart')} rows={rows.map((r) => [r.label, `${r.total} / ${r.readiness ?? '–'}`])} />
        </figure>
      </Card>
      <Card title={t('progress.history')} pad={false}>
        <ol className="divide-y divide-line">
          {[...rows].reverse().map((r) => (
            <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
              <span className="flex items-center gap-2"><span className="tnum text-muted">{r.label}</span>{r.is_demo && <Badge tone="muga">{t('progress.demo')}</Badge>}</span>
              <span className="flex items-center gap-4 text-sm">
                <span>{t('progress.score')} <b className="tnum">{r.total}</b> <Delta value={r.delta} /></span>
                <span>{t('dash.readiness')} <b className="tnum">{r.readiness ?? '–'}</b> <Delta value={r.readiness_delta} /></span>
              </span>
            </li>
          ))}
        </ol>
      </Card>
    </Page>
  )
}
