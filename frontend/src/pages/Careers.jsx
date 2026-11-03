import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight, Briefcase, Check, CheckCircle2, Columns3, Compass, ExternalLink, Search, Target, TrendingUp } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { BarList } from '../components/charts'
import {
  Badge, Button, Card, Drawer, EmptyState, ErrorBox, Input, Page, PageSkeleton, PageTitle, WorkingPanel, cx, listItem,
} from '../components/ui'

function SampleBadge({ isSample, n }) {
  const { t } = useTranslation()
  if (n == null) return null
  return <Badge tone={isSample ? 'muga' : 'tea'}>{isSample ? t('careers.sample') : t('careers.live')} · {t('careers.postings', { count: n })}</Badge>
}

function useScoreRole() {
  const { i18n } = useTranslation()
  const nav = useNavigate()
  const { refreshMe } = useAuth()
  const [busy, setBusy] = useState(null)
  const [err, setErr] = useState(null)
  const go = async (id) => {
    setBusy(id); setErr(null)
    try {
      await api('/me', { method: 'PATCH', body: { target_role_ids: [id] } })
      refreshMe().catch(() => {})
      const s = await api('/scores', { method: 'POST', body: { role_id: id, lang: i18n.language } })
      nav(`/score/${s.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(null) }
  }
  return { go, busy, err }
}

export function Careers() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data, error, loading, reload } = useLoad(() => api(`/careers?lang=${lang}`), [lang])
  const [q, setQ] = useState('')
  const [pick, setPick] = useState([])
  const [open, setOpen] = useState(false)
  const shown = useMemo(() => (data || []).filter((c) => !q.trim() || `${c.title_en} ${c.title_as}`.toLowerCase().includes(q.trim().toLowerCase())), [data, q])
  if (loading) return <PageSkeleton rows={2} />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const toggle = (id) => setPick((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length < 3 ? [...p, id] : p))
  return (
    <Page>
      <PageTitle eyebrow={t('careers.eyebrow')} title={t('careers.title')} subtitle={t('careers.subtitle')}
        actions={<Button as={Link} to="/explore" variant="secondary" icon={Compass}>{t('careers.for_you')}</Button>} />
      <div className="mb-5 grid gap-3 sm:grid-cols-[1fr_auto] sm:items-center">
        <label className="relative block">
          <span className="sr-only">{t('careers.search')}</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
          <Input className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('careers.search')} />
        </label>
        <p className="text-sm text-muted">{t('careers.compare_hint')}</p>
      </div>
      {!shown.length ? <EmptyState icon={Search} title={t('role.none')} /> : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((c, i) => {
            const on = pick.includes(c.id)
            return (
              <motion.li key={c.id} variants={listItem} initial="hidden" animate="show" custom={i}>
                <Card className={cx('flex h-full flex-col transition', on && 'ring-2 ring-muga-500')} pad={false}>
                  <div className="flex-1 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h2 className="font-semibold leading-snug">{lang === 'as' ? c.title_as : c.title_en}</h2>
                        <p className="text-sm text-muted">{lang === 'as' ? c.title_en : c.title_as}</p>
                      </div>
                      <Badge tone="ink">{t(`role.families.${c.role_family}`)}</Badge>
                    </div>
                    <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">{t('careers.typical')}</p>
                    <ul className="mt-1 flex flex-wrap gap-1.5">{c.must_have.map((s) => <li key={s}><Badge tone="slate">{s}</Badge></li>)}</ul>
                    {c.rising.length > 0 && <p className="mt-3 flex flex-wrap items-center gap-1.5 text-sm"><TrendingUp className="h-4 w-4 text-tea-500" aria-hidden="true" />
                      <span className="text-muted">{t('careers.rising')}:</span> {c.rising.join(', ')}</p>}
                    <div className="mt-3 flex flex-wrap gap-1.5"><SampleBadge isSample={c.is_sample} n={c.n_postings} />
                      {c.open_jobs > 0 && <Badge tone="slate" icon={Briefcase}>{t('careers.jobs', { count: c.open_jobs })}</Badge>}</div>
                  </div>
                  <div className="flex items-center justify-between border-t border-line px-3 py-2">
                    <button type="button" onClick={() => toggle(c.id)} aria-pressed={on} disabled={!on && pick.length >= 3}
                      className="inline-flex min-h-[40px] items-center gap-2 rounded-ctl px-2 text-sm font-medium text-ink-800 hover:bg-ink-50 disabled:opacity-40">
                      <span className={cx('flex h-5 w-5 items-center justify-center rounded border', on ? 'border-muga-500 bg-muga-500 text-white' : 'border-line')} aria-hidden="true">
                        {on && <Check className="h-3.5 w-3.5" />}</span>{t('careers.compare')}
                    </button>
                    <Link to={`/careers/${c.id}`} className="inline-flex min-h-[40px] items-center gap-1 rounded-ctl px-3 font-semibold text-ink-800 hover:bg-ink-50">
                      {t('careers.view')}<ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
                  </div>
                </Card>
              </motion.li>
            )
          })}
        </ul>
      )}
      {pick.length > 0 && (
        <div className="sticky bottom-[72px] z-20 mt-6 flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-surface/95 p-3 shadow-lift backdrop-blur lg:bottom-4">
          <p className="text-sm">{t('careers.selected', { n: pick.length })}</p>
          <div className="flex gap-2">
            <Button variant="ghost" size="sm" onClick={() => setPick([])}>{t('careers.clear')}</Button>
            <Button size="sm" icon={Columns3} disabled={pick.length < 2} onClick={() => setOpen(true)}>{t('careers.compare_n', { n: pick.length })}</Button>
          </div>
        </div>
      )}
      <Drawer open={open} onClose={() => setOpen(false)} title={t('careers.compare_title')}>
        {open && <Compare ids={pick} />}
      </Drawer>
    </Page>
  )
}

function Compare({ ids }) {
  const { t, i18n } = useTranslation()
  const { data, error, loading } = useLoad(() => api(`/roles/compare?ids=${ids.join(',')}&lang=${i18n.language}`), [ids.join(','), i18n.language])
  if (loading) return <WorkingPanel steps={[t('common.loading')]} />
  if (error) return <ErrorBox error={error} />
  return (
    <div className="space-y-4">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead><tr className="border-b border-line align-bottom">
            <th scope="col" className="py-2 pr-2 font-semibold">{t('careers.skill')}</th>
            {data.roles.map((r) => <th key={r.id} scope="col" className="px-2 py-2 font-semibold">{r.title}</th>)}
          </tr></thead>
          <tbody>
            {data.matrix.map((m) => (
              <tr key={m.skill} className="border-b border-line/60">
                <th scope="row" className="py-1.5 pr-2 font-normal">{m.skill}</th>
                {m.roles.map((x, i) => (
                  <td key={i} className="px-2 py-1.5">
                    {x ? <span className={cx('inline-flex items-center gap-1 text-xs font-medium', x.must_have ? 'text-gamosa-700' : 'text-tea-700')}>
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />{x.must_have ? t('score.must') : t('score.nice')}</span>
                      : <span className="text-muted" aria-label={t('careers.not_needed')}>–</span>}
                  </td>
                ))}
              </tr>
            ))}
            <tr><th scope="row" className="py-2 pr-2 font-normal text-muted">{t('careers.weeks')}</th>
              {data.roles.map((r) => <td key={r.id} className="px-2 py-2 tnum">{r.weeks}</td>)}</tr>
          </tbody>
        </table>
      </div>
      {data.shared.length > 0 && <p className="text-sm"><b>{t('careers.shared')}:</b> {data.shared.join(', ')}</p>}
    </div>
  )
}

export function CareerDetail() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data: c, error, loading, reload } = useLoad(() => api(`/roles/${id}?lang=${lang}`), [id, lang])
  const { go, busy, err } = useScoreRole()
  if (loading) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const must = c.skills.filter((s) => s.must_have)
  const nice = c.skills.filter((s) => !s.must_have)
  return (
    <Page className="space-y-5">
      <PageTitle eyebrow={t(`role.families.${c.role_family}`)} title={c.title} subtitle={lang === 'as' ? c.title_en : c.title_as}
        actions={<><Button icon={Target} busy={busy === c.id} onClick={() => go(c.id)}>{t('explore.score')}</Button>
          <Button as={Link} to="/careers" variant="secondary">{t('careers.all')}</Button></>} />
      <ErrorBox error={err} />
      {c.notes && <Card><p>{c.notes}</p><p className="mt-2 text-xs text-muted">{t('careers.notes_hint')}</p></Card>}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={t('careers.must')}>
          <BarList label={t('careers.must')} tone="gamosa" max={1} items={must.map((s) => ({ key: s.skill_id, label: s.name_en, value: s.weight }))}
            valueFmt={(v, it) => { const s = must.find((x) => x.skill_id === it.key); return s.demand_share != null ? t('careers.in_postings', { p: Math.round(s.demand_share * 100) }) : `${Math.round(v * 100)}%` }} />
        </Card>
        <Card title={t('careers.nice')}>
          <BarList label={t('careers.nice')} tone="muga" max={1} items={nice.map((s) => ({ key: s.skill_id, label: s.name_en, value: s.weight }))}
            valueFmt={(v, it) => { const s = nice.find((x) => x.skill_id === it.key); return s.demand_share != null ? t('careers.in_postings', { p: Math.round(s.demand_share * 100) }) : `${Math.round(v * 100)}%` }} />
        </Card>
      </div>
      <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
        <Card title={t('careers.resources')}>
          {c.resources.length ? (
            <ul className="grid gap-2 sm:grid-cols-2">
              {c.resources.map((r) => (
                <li key={r.url}><a href={r.url} target="_blank" rel="noreferrer" className="flex h-full items-start gap-2 rounded-ctl border border-line p-3 text-sm hover:bg-ink-50">
                  <ExternalLink className="mt-0.5 h-4 w-4 shrink-0 text-ink-700" aria-hidden="true" />
                  <span><span className="block font-medium" lang="en">{r.title}</span><span className="text-xs text-muted">{r.skill}</span></span></a></li>
              ))}
            </ul>
          ) : <p className="text-muted">{t('careers.no_resources')}</p>}
        </Card>
        <Card title={t('careers.market')}>
          {c.market ? (<div className="space-y-2 text-sm">
            <SampleBadge isSample={c.market.is_sample} n={c.market.n_postings} />
            {c.market.rising.length > 0 && <p><span className="text-muted">{t('careers.rising')}:</span> {c.market.rising.map((r) => r.skill).join(', ')}</p>}
            {c.market.notes && <p className="text-xs text-muted">{c.market.notes}</p>}
          </div>) : <p className="text-sm text-muted">{t('score.market_none')}</p>}
          {c.signals.length > 0 && <><p className="mt-4 text-sm font-semibold">{t('careers.signals')}</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm">{c.signals.map((s) => <li key={s}>{s}</li>)}</ul></>}
          {c.open_jobs > 0 && <Button as={Link} to="/jobs" variant="secondary" size="sm" className="mt-4" icon={Briefcase}>{t('careers.jobs', { count: c.open_jobs })}</Button>}
        </Card>
      </div>
    </Page>
  )
}
