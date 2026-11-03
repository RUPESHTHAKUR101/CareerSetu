import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight, Calculator, CheckCircle2, Circle, Compass, Flame, Map, Target, Upload, Zap } from 'lucide-react'
import { api } from '../api'
import { fmtScore } from '../format'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { Funnel, SkillRadar, Sparkline, BarList } from '../components/charts'
import {
  Accordion, Badge, Button, Card, EmptyState, ErrorBox, Page, PageSkeleton, PageTitle, Progress, RadialGauge, Select, cx, listItem,
} from '../components/ui'

const PARTS = ['role_score', 'roadmap_progress', 'profile_completeness', 'application_activity']

export function Dashboard() {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const lang = i18n.language
  const [role, setRole] = useState('')
  const { data: d, error, loading, reload } = useLoad(() => api(`/dashboard?lang=${lang}${role ? `&role_id=${role}` : ''}`), [lang, role])
  if (loading && !d) return <PageSkeleton rows={2} />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const first = user.full_name.split(/\s+/)[0]
  if (!d.has_resume) {
    return (
      <Page>
        <PageTitle eyebrow={t('dash.eyebrow')} title={t('dash.hello', { name: first })} subtitle={t('dash.start_sub')} />
        <EmptyState icon={Upload} title={t('dash.empty_title')} body={t('dash.empty_body')}
          action={<Button as={Link} to="/onboarding" iconRight={ArrowRight}>{t('dash.empty_cta')}</Button>} />
      </Page>
    )
  }
  const r = d.readiness
  const funnel = ['saved', 'drafted', 'applied', 'interview', 'offer'].map((s) => ({
    key: s, label: t(`apps.stage_${s}`), value: s === 'interview' ? d.applications.interview + d.applications.screening : d.applications[s],
  }))
  return (
    <Page className="space-y-6">
      <PageTitle eyebrow={t('dash.eyebrow')} title={t('dash.hello', { name: first })} subtitle={d.role ? t('dash.for_role', { role: d.role.title }) : t('dash.no_role')}
        actions={d.roles_scored.length > 1 && (
          <label className="flex items-center gap-2 text-sm"><span className="text-muted">{t('dash.target')}</span>
            <Select value={role || d.role?.id || ''} onChange={(e) => setRole(e.target.value)} aria-label={t('dash.target')}>
              {d.roles_scored.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
            </Select></label>
        )} />

      <div className="grid gap-5 lg:grid-cols-[1.1fr_1fr]">
        <Card>
          <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-start">
            <RadialGauge value={r.score} size={168} label={t('dash.readiness')} sub={t('dash.readiness')} decimals={r.score % 1 ? 1 : 0} />
            <div className="w-full flex-1 space-y-3">
              <div>
                <h2 className="font-display text-xl font-semibold">{t('dash.readiness_title')}</h2>
                <p className="text-sm text-muted">{t('dash.readiness_sub')}</p>
              </div>
              <BarList label={t('dash.readiness_title')} items={PARTS.map((k) => ({ key: k, label: `${t(`dash.part_${k}`)} · ${Math.round(r.weights[k] * 100)}%`, value: r.parts[k],
                tone: k === 'role_score' ? 'ink' : k === 'roadmap_progress' ? 'tea' : 'muga' }))} valueFmt={(v) => Math.round(v)} />
            </div>
          </div>
          <div className="mt-4"><Accordion icon={Calculator} title={t('dash.how')}>
            <p>{t('dash.how_body')}</p>
            <p className="mt-2 font-mono text-xs tnum">{PARTS.map((k) => `${r.weights[k]} × ${r.parts[k]}`).join(' + ')} = {r.score}</p>
            <p className="mt-1 text-xs text-muted">{t('dash.how_version', { v: r.config_version })}</p>
          </Accordion></div>
        </Card>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          <Card title={t('dash.latest_score')}>
            {d.latest_score ? (<>
              <p className="font-display text-4xl font-semibold tnum">{fmtScore(d.latest_score.total)}</p>
              {d.trend?.length > 1 && <Sparkline data={d.trend} label={t('dash.trend')} />}
              <Link to={`/score/${d.latest_score.id}`} className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-ink-800 hover:underline">{t('dash.open_score')}<ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
            </>) : <Button as={Link} to="/role" variant="secondary" icon={Target}>{t('dash.get_score')}</Button>}
          </Card>
          <Card title={<span className="flex items-center gap-2 font-semibold"><Flame className="h-4 w-4 text-muga-600" aria-hidden="true" />{t('dash.streak')}</span>}>
            <p className="font-display text-4xl font-semibold tnum">{d.streak.days}</p>
            <p className="text-sm text-muted">{t('dash.streak_days', { count: d.streak.days })}</p>
            <ol className="mt-3 flex gap-1.5" aria-label={t('dash.last7')}>
              {d.streak.week.map((w) => (
                <li key={w.date} className={cx('h-7 flex-1 rounded-md', w.active ? 'bg-tea-500' : 'bg-ink-50 ring-1 ring-inset ring-line')}
                  title={w.date}><span className="sr-only">{w.date}: {w.active ? t('dash.active') : t('dash.inactive')}</span></li>
              ))}
            </ol>
          </Card>
        </div>
      </div>

      <section aria-labelledby="next-h">
        <h2 id="next-h" className="mb-3 flex items-center gap-2 text-lg font-semibold"><Zap className="h-5 w-5 text-muga-600" aria-hidden="true" />{t('dash.next')}</h2>
        <ol className="grid gap-3 md:grid-cols-3">
          {d.next_actions.map((a, i) => (
            <motion.li key={`${a.code}-${i}`} variants={listItem} initial="hidden" animate="show" custom={i}>
              <Link to={a.href} className="flex h-full flex-col rounded-card border border-line bg-surface p-4 shadow-card transition hover:border-muga-500 hover:shadow-lift">
                <span className="flex items-center justify-between">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-ink-900 text-sm font-bold text-white tnum">{i + 1}</span>
                  {a.gain ? <Badge tone="tea">{t('score.gain', { g: a.gain })}</Badge> : null}
                </span>
                <span className="mt-3 flex-1 font-medium">{a.title}</span>
                <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-ink-700">{t('dash.go')}<ArrowRight className="h-4 w-4" aria-hidden="true" /></span>
              </Link>
            </motion.li>
          ))}
        </ol>
      </section>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title={t('dash.coverage')}>
          {d.skill_coverage.length > 2 ? <SkillRadar data={d.skill_coverage.map((c) => ({ category: c.category, you: c.percent, role: 100 }))}
            label={t('dash.coverage')} youLabel={t('score.you')} roleLabel={t('score.role_needs')} />
            : d.skill_coverage.length ? <BarList items={d.skill_coverage.map((c) => ({ key: c.category, label: t(`categories.${c.category}`, { defaultValue: c.category }), value: c.percent, tone: 'muga' }))} valueFmt={(v) => `${Math.round(v)}%`} />
              : <p className="text-sm text-muted">{t('dash.no_role')}</p>}
          <p className="mt-2 text-xs text-muted">{t('dash.skills_confirmed', { count: d.skills_confirmed })}</p>
        </Card>
        <Card title={t('dash.roadmap')}>
          {d.roadmap ? (<>
            <p className="font-display text-4xl font-semibold tnum">{Math.round(d.roadmap.percent)}%</p>
            <Progress value={d.roadmap.percent} tone="tea" className="mt-2" label={t('roadmap.goals_done', { d: d.roadmap.done_goals, n: d.roadmap.total_goals })} />
            <Button as={Link} to={`/roadmap/${d.roadmap.id}`} variant="secondary" size="sm" className="mt-4" icon={Map}>{t('dash.open_roadmap')}</Button>
          </>) : <EmptyState icon={Map} title={t('dash.no_roadmap')} action={d.latest_score && <Button as={Link} to={`/score/${d.latest_score.id}`} size="sm">{t('score.to_roadmap')}</Button>} />}
        </Card>
        <Card title={t('dash.funnel')}>
          <Funnel steps={funnel} label={t('dash.funnel')} />
          <Link to="/applications" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-ink-800 hover:underline">{t('nav.applications')}<ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <Card title={t('dash.profile')}>
          <Progress value={d.profile.percent} tone="muga" showValue label={t('dash.profile_complete')} />
          <ul className="mt-3 grid gap-1.5 sm:grid-cols-2">
            {d.profile.items.map((it) => (
              <li key={it.key} className="flex items-center gap-2 text-sm">
                {it.ok ? <CheckCircle2 className="h-4 w-4 text-tea-500" aria-hidden="true" /> : <Circle className="h-4 w-4 text-line" aria-hidden="true" />}
                <span className={cx(!it.ok && 'text-muted')}>{t(`dash.item_${it.key}`)}</span>
              </li>
            ))}
          </ul>
        </Card>
        <section className="relative overflow-hidden rounded-card bg-ink-900 p-5 text-white shadow-card">
          <div className="jaapi-pattern absolute inset-0" aria-hidden="true" />
          <div className="relative">
            <h2 className="font-display text-xl font-semibold">{t('dash.explore_title')}</h2>
            <p className="mt-1 text-ink-100/85">{t('dash.explore_body')}</p>
            <Button as={Link} to="/explore" variant="gold" className="mt-4" icon={Compass}>{t('nav.explore')}</Button>
          </div>
        </section>
      </div>
    </Page>
  )
}
