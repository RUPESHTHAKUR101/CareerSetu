import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight, Bot, Briefcase, Calculator, Check, CheckCircle2, CircleDashed, ExternalLink, EyeOff, Languages, ListChecks,
  FileText, Map as MapIcon, RefreshCw, Sparkles, TrendingUp, Zap,
} from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks'
import { BarList, SkillRadar } from '../components/charts'
import SkillLevels from '../components/SkillLevels'
import { resumeName } from '../format'
import {
  Accordion, Badge, Button, Card, EmptyState, ErrorBox, Notice, Page, PageSkeleton, PageTitle, Progress, RadialGauge,
  Segmented, SourceTag, WorkingPanel, cx, listItem, scoreTone, useToast,
} from '../components/ui'

// /score and /roadmap without an id: jump to the latest one.
export function Latest({ kind }) {
  const { data, error, loading } = useLoad(() => api('/history'), [])
  if (loading) return <PageSkeleton />
  if (error) return <ErrorBox error={error} />
  const list = kind === 'score' ? data.scores : data.roadmaps
  if (list.length) return <Navigate to={`/${kind}/${list[0].id}`} replace />
  if (kind === 'roadmap' && data.scores.length) return <Navigate to={`/score/${data.scores[0].id}`} replace />
  return <Navigate to={data.resumes.length ? '/role' : '/onboarding'} replace />
}

function MarketPanel({ m }) {
  const { t, i18n } = useTranslation()
  if (!m) return <p className="text-muted">{t('score.market_none')}</p>
  const date = m.taken_at ? new Date(m.taken_at).toLocaleDateString(i18n.language === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium' }) : ''
  return (
    <div className="space-y-3">
      <p>{t('score.market_line', { n: m.n_postings, date, src: m.is_sample ? t('score.market_sample') : m.source })}</p>
      {m.is_sample && <Badge tone="muga">{t('score.market_sample_badge')}</Badge>}
      {m.rising?.length > 0 && (
        <div>
          <p className="mb-1.5 font-semibold">{t('score.rising')}</p>
          <ul className="flex flex-wrap gap-1.5">
            {m.rising.map((r) => <li key={r.skill}><Badge tone="tea" icon={TrendingUp}>{r.skill} <span className="tnum">+{r.change}%</span></Badge></li>)}
          </ul>
        </div>
      )}
      <p className="text-xs text-muted">{t('score.market_bounds')}</p>
    </div>
  )
}

export function Score() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const lang = i18n.language
  const { data: s, error, loading, reload } = useLoad(() => api(`/scores/${id}?lang=${lang}`), [id, lang])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  if (loading && !s) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const toRoadmap = async () => {
    setBusy(true); setErr(null)
    try {
      const rm = await api('/roadmaps', { method: 'POST', body: { role_id: s.role_id, score_id: s.id, lang } })
      nav(`/roadmap/${rm.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  // Skill names stay in English in both languages (how Assamese students actually write them).
  const must = s.missing_skills.filter((m) => m.must_have)
  const nice = s.missing_skills.filter((m) => !m.must_have)
  const tone = scoreTone(s.total)
  return (
    <Page className="space-y-6">
      <PageTitle eyebrow={t('score.eyebrow')} title={t('score.title')} subtitle={t('score.for_role', { role: s.role_title })}
        actions={<>
          <Button as={Link} to="/resumes" variant="ghost" icon={FileText}>{t('resumes.manage')}</Button>
          <Button as={Link} to={`/role?resume=${s.resume_id}`} variant="secondary" icon={RefreshCw}>{t('score.rescore')}</Button>
        </>} />
      {s.resume && (
        <p className="-mt-3 flex flex-wrap items-center gap-2 text-sm text-muted">
          <FileText className="h-4 w-4" aria-hidden="true" />{t('resumes.scored_resume', { name: resumeName(s.resume, t) })}
          {s.resume.is_current && <Badge tone="tea" className="text-xs">{t('resumes.active')}</Badge>}
        </p>
      )}

      <div className="grid gap-5 lg:grid-cols-[340px_1fr]">
        <Card className="text-center">
          <div className="flex flex-col items-center gap-3">
            <RadialGauge value={s.total} size={184} label={t('score.out_of')} sub={t('score.out_of')} decimals={s.total % 1 ? 1 : 0} />
            <Badge tone={tone}>{t(`score.band_${tone}`)}</Badge>
            <p className="flex items-start gap-1.5 text-left text-sm text-muted"><Languages className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />{t('score.same_in_all')}</p>
            {s.hidden_text_found && <Notice icon={EyeOff} className="text-left">{t('score.hidden_note')}</Notice>}
          </div>
        </Card>
        <Card title={t('score.breakdown')} action={<span className="text-xs text-muted">{t('score.points_hint')}</span>}>
          <BarList label={t('score.breakdown')}
            items={[...s.components].sort((a, b) => b.weight - a.weight).map((c) => ({ key: c.key, label: `${t(`components.${c.key}`)} · ${t('score.weight', { w: Math.round(c.weight * 100) })}`,
              value: c.score, tone: c.score >= 70 ? 'tea' : c.score >= 45 ? 'ink' : 'muga' }))}
            valueFmt={(v, it) => `${Math.round(v)} → ${s.components.find((c) => c.key === it.key).points.toFixed(1)}`} />
        </Card>
      </div>

      <section aria-labelledby="fixes-h">
        <h2 id="fixes-h" className="mb-3 flex items-center gap-2 text-lg font-semibold"><Zap className="h-5 w-5 text-muga-600" aria-hidden="true" />{t('score.fixes')}</h2>
        {s.top_fixes.length ? (
          <ol className="grid gap-3 md:grid-cols-3">
            {s.top_fixes.map((f, i) => (
              <motion.li key={`${f.code}-${i}`} variants={listItem} initial="hidden" animate="show" custom={i}
                className="flex flex-col rounded-card border border-line bg-surface p-4 shadow-card">
                <div className="flex items-center justify-between">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-ink-900 text-sm font-bold text-white tnum">{i + 1}</span>
                  <Badge tone="tea">{t('score.gain', { g: f.gain })}</Badge>
                </div>
                <p className="mt-3 font-medium">{f.title}</p>
              </motion.li>
            ))}
          </ol>
        ) : <EmptyState icon={CheckCircle2} title={t('score.no_fixes')} />}
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={t('score.matched')}>
          {s.matched_skills.length ? (
            <ul className="flex flex-wrap gap-2">{s.matched_skills.map((m) => (
              <li key={m.skill_id}><Badge tone="tea" icon={m.how === 'confirmed' ? CheckCircle2 : CircleDashed}>{m.name_en}</Badge></li>))}</ul>
          ) : <p className="text-muted">{t('score.no_matched')}</p>}
          <p className="mt-3 text-xs text-muted">{t('score.mentioned_hint')}</p>
        </Card>
        <Card title={t('score.missing')}>
          <div className="space-y-3">
            {must.length > 0 && <div><p className="mb-1.5 text-sm font-semibold text-gamosa-700">{t('score.must')}</p>
              <ul className="flex flex-wrap gap-2">{must.map((m) => <li key={m.skill_id}><Badge tone="gamosa">{m.name_en}</Badge></li>)}</ul></div>}
            {nice.length > 0 && <div><p className="mb-1.5 text-sm font-semibold text-muga-700">{t('score.nice')}</p>
              <ul className="flex flex-wrap gap-2">{nice.map((m) => <li key={m.skill_id}><Badge tone="muga">{m.name_en}</Badge></li>)}</ul></div>}
            {!s.missing_skills.length && <p className="text-muted">{t('roadmap.no_gaps')}</p>}
          </div>
        </Card>
      </div>

      {s.skill_levels?.skills?.length > 0 && <Card title={t('levels.title')}><SkillLevels data={s.skill_levels} compact /></Card>}

      <div className="grid gap-5 lg:grid-cols-[1fr_380px]">
        <Card title={<span className="flex items-center gap-2 font-semibold">{t('score.explanation')} <SourceTag source={s.explanation_source} /></span>}>
          {loading ? <WorkingPanel steps={[t('score.writing')]} /> :
            <p lang={lang} className="whitespace-pre-line leading-relaxed">{s.explanation}</p>}
        </Card>
        <Card title={t('score.radar')}>
          {s.categories?.length > 2 ? <SkillRadar data={s.categories} label={t('score.radar')} youLabel={t('score.you')} roleLabel={t('score.role_needs')} />
            : <BarList items={(s.categories || []).map((c) => ({ key: c.category, label: t(`categories.${c.category}`, { defaultValue: c.category }), value: c.you, tone: 'muga' }))} valueFmt={(v) => `${Math.round(v)}%`} />}
        </Card>
      </div>

      <Accordion icon={Calculator} title={t('score.how')}>
        <div className="grid gap-5 md:grid-cols-2">
          <div className="space-y-2">
            <p>{t('score.how_body')}</p>
            <p className="text-muted">{t('score.config', { v: s.config_version, src: t(`score.rubric_${s.rubric_source === 'llm' ? 'llm' : 'rules'}`) })}</p>
          </div>
          <div><p className="mb-2 font-semibold">{t('score.market_title')}</p><MarketPanel m={s.market} /></div>
        </div>
      </Accordion>

      <ErrorBox error={err} />
      {busy && <WorkingPanel title={t('score.making_roadmap')} steps={[t('score.step_gaps'), t('score.step_resources'), t('score.step_plan')]} />}
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} onClick={toRoadmap} size="lg" icon={MapIcon}>{t('score.to_roadmap')}</Button>
        <Button as={Link} to="/chat" variant="secondary" size="lg" icon={Bot}>{t('score.to_chat')}</Button>
        <Button as={Link} to="/jobs" variant="secondary" size="lg" icon={Briefcase}>{t('score.to_jobs')}</Button>
      </div>
    </Page>
  )
}

export function Roadmap() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const toast = useToast()
  const { data: rm, error, loading, reload } = useLoad(() => api(`/roadmaps/${id}`), [id])
  const prog = useLoad(() => api(`/roadmaps/${id}/progress`), [id])
  const [done, setDone] = useState(new Set())
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  useEffect(() => { if (prog.data) setDone(new Set(prog.data.done.map((d) => `${d.week}:${d.goal_index}`))) }, [prog.data])
  const total = useMemo(() => (rm ? rm.plan.reduce((a, w) => a + (w.goals?.length || 0), 0) : 0), [rm])
  if (loading) return <PageSkeleton rows={4} />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const lang = i18n.language
  const pct = total ? (100 * done.size) / total : 0
  const resources = rm.plan.reduce((a, w) => a + (w.resources?.length || 0), 0)
  const regenerate = async (hours) => {
    setBusy(true); setErr(null)
    try {
      const n = await api('/roadmaps', { method: 'POST', body: { role_id: rm.role_id, score_id: rm.score_id, lang,
        hours_per_week: hours || rm.hours_per_week || 10 } })
      nav(`/roadmap/${n.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const toggle = async (week, i) => {
    const key = `${week}:${i}`
    const on = !done.has(key)
    setDone((d) => { const n = new Set(d); on ? n.add(key) : n.delete(key); return n })
    try {
      await api(`/roadmaps/${id}/progress`, { method: 'PUT', body: { week, goal_index: i, done: on } })
      if (on) toast(t('roadmap.ticked'))
    } catch (ex) {
      setDone((d) => { const n = new Set(d); on ? n.delete(key) : n.add(key); return n })
      setErr(ex)
    }
  }
  const weekDone = (w) => (w.goals || []).every((_, i) => done.has(`${w.week}:${i}`))
  const activeWeek = rm.plan.find((w) => !weekDone(w))?.week
  return (
    <Page className="space-y-6" >
      <PageTitle eyebrow={t('roadmap.eyebrow')} title={t('roadmap.title')} subtitle={t('roadmap.for_role', { role: rm.role_title })}
        actions={<SourceTag source={rm.source} />} />
      {rm.lang !== lang && (
        <Notice tone="ink" icon={Languages}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{t('roadmap.other_lang', { lang: t(`lang.${rm.lang}`) })}</span>
            <Button size="sm" busy={busy} onClick={() => regenerate()}>{t('roadmap.regenerate')}</Button>
          </div>
        </Notice>
      )}
      <ErrorBox error={err} />
      <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
        <div className="space-y-5 lg:order-2">
          <Card title={t('roadmap.progress')}>
            <p className="font-display text-3xl font-semibold tnum">{Math.round(pct)}%</p>
            <Progress value={pct} tone="tea" className="mt-2" label={t('roadmap.goals_done', { d: done.size, n: total })} />
            <dl className="mt-4 grid grid-cols-3 gap-2 text-center text-sm">
              <div className="rounded-ctl bg-ink-50 p-2"><dt className="text-muted">{t('roadmap.weeks_label')}</dt><dd className="font-semibold tnum">{rm.plan.length}</dd></div>
              <div className="rounded-ctl bg-ink-50 p-2"><dt className="text-muted">{t('roadmap.goals')}</dt><dd className="font-semibold tnum">{total}</dd></div>
              <div className="rounded-ctl bg-ink-50 p-2"><dt className="text-muted">{t('roadmap.links')}</dt><dd className="font-semibold tnum">{resources}</dd></div>
            </dl>
            <div className="mt-4">
              <p className="mb-1.5 text-sm font-semibold">{t('roadmap.hours')}</p>
              <Segmented label={t('roadmap.hours')} size="sm" value={rm.hours_per_week || 10} onChange={(h) => h !== rm.hours_per_week && regenerate(h)}
                options={[5, 10, 15, 20].map((h) => ({ value: h, label: h === 20 ? '20+' : String(h) }))} />
              <p className="mt-1.5 text-xs text-muted">{busy ? t('roadmap.replanning') : t('roadmap.hours_hint')}</p>
            </div>
          </Card>
          {rm.skill_levels?.skills?.length > 0 && <Card title={t('levels.title')}><SkillLevels data={rm.skill_levels} compact /></Card>}
          <Card title={t('roadmap.gaps')}>
            {['must_have', 'nice_to_have'].map((k) => (
              <div key={k} className="mb-3 last:mb-0">
                <p className={cx('mb-1.5 text-sm font-semibold', k === 'must_have' ? 'text-gamosa-700' : 'text-muga-700')}>{t(k === 'must_have' ? 'roadmap.must' : 'roadmap.nice')}</p>
                {rm.gaps[k]?.length ? (
                  <ul className="flex flex-wrap gap-1.5">{rm.gaps[k].map((g) => <li key={g.skill}><Badge tone={k === 'must_have' ? 'gamosa' : 'muga'}>{g.skill}</Badge></li>)}</ul>
                ) : <p className="text-sm text-muted">{t('roadmap.no_gaps')}</p>}
              </div>
            ))}
          </Card>
        </div>
        <div className="space-y-5" lang={rm.lang}>
          {rm.gaps.summary && (
            <Card><p className="flex gap-2 leading-relaxed"><Sparkles className="mt-1 h-4 w-4 shrink-0 text-muga-600" aria-hidden="true" />{rm.gaps.summary}</p>
              {rm.gaps.drift_flag && <p className="mt-2 text-sm text-muga-700">{t('roadmap.drift')}</p>}</Card>
          )}
          <ol className="relative space-y-5 border-l-2 border-line pl-6">
            {rm.plan.map((w) => {
              const complete = weekDone(w)
              return (
                <li key={w.week} className="relative">
                  <span className={cx('absolute -left-[33px] top-4 flex h-5 w-5 items-center justify-center rounded-full ring-4 ring-page',
                    complete ? 'bg-tea-500 text-white' : w.week === activeWeek ? 'bg-muga-500' : 'bg-line')} aria-hidden="true">
                    {complete && <Check className="h-3 w-3" />}
                  </span>
                  <Card>
                    <p className="text-xs font-semibold uppercase tracking-wider text-muga-700">{t('roadmap.week', { n: w.week })}</p>
                    <h3 className="mt-1 text-lg font-semibold">{w.focus}</h3>
                    <ul className="mt-3 space-y-1.5">
                      {w.goals.map((g, i) => {
                        const on = done.has(`${w.week}:${i}`)
                        return (
                          <li key={i}>
                            <label className="flex min-h-[40px] cursor-pointer items-start gap-3 rounded-ctl px-2 py-1.5 hover:bg-ink-50">
                              <input type="checkbox" className="mt-1 h-[18px] w-[18px] shrink-0 accent-[rgb(var(--tea-500))]" checked={on} onChange={() => toggle(w.week, i)} />
                              <span className={cx(on && 'text-muted line-through')}>{g}</span>
                            </label>
                          </li>
                        )
                      })}
                    </ul>
                    {w.resources?.length > 0 && (
                      <div className="mt-3 grid gap-2 sm:grid-cols-2">
                        {w.resources.map((r) => (
                          <a key={r.url} href={r.url} target="_blank" rel="noreferrer"
                            className="group flex items-center gap-2 rounded-ctl border border-line px-3 py-2 text-sm hover:border-ink-500/40 hover:bg-ink-50">
                            <ExternalLink className="h-4 w-4 shrink-0 text-ink-700" aria-hidden="true" />
                            <span className="min-w-0 flex-1 truncate" lang="en">{r.title}</span>
                          </a>
                        ))}
                      </div>
                    )}
                    {w.outcome && <p className="mt-3 rounded-ctl bg-tea-100/50 px-3 py-2 text-sm"><span className="font-semibold">{t('roadmap.outcome')}: </span>{w.outcome}</p>}
                  </Card>
                </li>
              )
            })}
          </ol>
          {!rm.plan.length && <EmptyState icon={ListChecks} title={t('roadmap.empty')} />}
        </div>
      </div>
      <div className="flex flex-wrap gap-3">
        <Button as={Link} to="/chat" icon={Bot}>{t('score.to_chat')}</Button>
        <Button as={Link} to="/jobs" variant="secondary" icon={Briefcase}>{t('score.to_jobs')}</Button>
        <Button as={Link} to="/dashboard" variant="ghost" iconRight={ArrowRight}>{t('nav.dashboard')}</Button>
      </div>
    </Page>
  )
}

