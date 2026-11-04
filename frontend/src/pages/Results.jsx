import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight, Bot, Briefcase, Calculator, Check, CheckCircle2, CircleDashed, ExternalLink, EyeOff, Languages, ListChecks,
  Map as MapIcon, RefreshCw, Sparkles, TrendingUp, Zap,
} from 'lucide-react'
import { api } from '../api'
import { num, safeUrl } from '../format'
import { useLoad } from '../hooks'
import { BarList, SkillRadar } from '../components/charts'
import SkillLevels from '../components/SkillLevels'
import {
  Accordion, Badge, Button, Card, EmptyState, ErrorBox, Notice, Page, PageSkeleton, PageTitle, Progress, RadialGauge,
  Segmented, SourceTag, WorkingPanel, cx, listItem, scoreTone, useToast,
} from '../components/ui'

// /score and /roadmap without an id: jump to the latest one.
export function Latest({ kind }) {
  const { data, error, loading } = useLoad(() => api('/history'), [])
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} />
  const list = kind === 'score' ? data.scores : data.roadmaps
  if (list.length) return <Navigate to={`/${kind}/${list[0].id}`} replace />
  if (kind === 'roadmap' && data.scores.length) return <Navigate to={`/score/${data.scores[0].id}`} replace />
  return <Navigate to={data.resumes.length ? '/role' : '/onboarding'} replace />
}

export function Score() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const lang = i18n.language
  const { data: s, error, loading, reload } = useLoad(() => api(`/scores/${id}?lang=${lang}`), [id, lang])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  if (loading && !s) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const toRoadmap = async () => {
    setBusy(true); setErr(null)
    try {
      const rm = await api('/roadmaps', { method: 'POST', body: { role_id: s.role_id, score_id: s.id, lang } })
      nav(`/roadmap/${rm.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  // Skill names stay in English in both languages (spec: how Assamese students actually write them).
  const skillName = (m) => m.name_en
  return (
    <Page className="space-y-6">
      <PageTitle eyebrow={t('score.eyebrow')} title={t('score.title')} subtitle={t('score.for_role', { role: s.role_title })}
        actions={<Button as={Link} to="/role" variant="secondary" icon={RefreshCw}>{t('score.rescore')}</Button>} />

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
            items={s.components.map((c) => ({ key: c.key, label: `${t(`components.${c.key}`)} · ${t('score.weight', { w: Math.round(c.weight * 100) })}`,
              value: c.score, tone: c.score >= 70 ? 'tea' : c.score >= 45 ? 'ink' : 'muga' }))}
            valueFmt={(v, it) => `${Math.round(v)} → ${s.components.find((c) => c.key === it.key).points.toFixed(1)}`} />
        </Card>
      </div>
      <Card>
        <h2 className="mb-3 text-xl font-semibold">{t('score.fixes')}</h2>
        {s.top_fixes.length ? (
          <ol className="space-y-3">
            {s.top_fixes.map((f, i) => (
              <li key={`${f.code}-${i}`} className="flex items-start gap-3">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-subtle text-sm font-semibold text-fg">{i + 1}</span>
                <p className="flex-1 font-semibold text-fg">{f.title}</p>
                <span className="shrink-0"><Badge tone="green">{t('score.gain', { g: num(f.gain) })}</Badge></span>
              </li>
            ))}
          </ol>
        ) : <p className="text-muted">{t('history.empty')}</p>}
      </Card>
      <Card>
        <h2 className="mb-2 text-xl font-semibold">{t('score.explanation')}</h2>
        {loading ? <Loading /> : <p className="whitespace-pre-line text-fg">{s.explanation}</p>}
      </Card>
      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-xl font-semibold">{t('score.matched')}</h2>
          {s.matched_skills.length
            ? <ul className="flex flex-wrap gap-2">{s.matched_skills.map((m) => <li key={m.skill_id}><Badge tone="green">{skillName(m)}</Badge></li>)}</ul>
            : <p className="text-muted">{t('history.empty')}</p>}
        </Card>
        <Card>
          <h2 className="mb-3 text-xl font-semibold">{t('score.missing')}</h2>
          {s.missing_skills.length ? (
            <ul className="flex flex-wrap gap-2">
              {s.missing_skills.map((m) => <li key={m.skill_id}><Badge tone={m.must_have ? 'red' : 'amber'}>{skillName(m)} · {t(m.must_have ? 'score.must' : 'score.nice')}</Badge></li>)}
            </ul>
          ) : <p className="text-muted">{t('roadmap.no_gaps')}</p>}
        </Card>
      </div>
      <div className="flex flex-wrap gap-3">
        <ButtonLink to="/chat" variant="secondary">{t('score.to_chat')}</ButtonLink>
        <ButtonLink to="/jobs" variant="secondary">{t('score.to_jobs')}</ButtonLink>
        <ButtonLink to="/role" variant="ghost">{t('score.rescore')}</ButtonLink>
      </div>
    </div>
  )
}

export function Roadmap() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const { data: rm, error, loading, reload } = useLoad(() => api(`/roadmaps/${id}`), [id])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const lang = i18n.language
  const regenerate = async () => {
    setBusy(true); setErr(null)
    try {
      const n = await api('/roadmaps', { method: 'POST', body: { role_id: rm.role_id, score_id: rm.score_id, lang } })
      nav(`/roadmap/${n.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const gapName = (g) => g.skill
  return (
    <div className="space-y-5" lang={rm.lang}>
      <PageTitle title={t('roadmap.title')} subtitle={t('roadmap.for_role', { role: rm.role_title })} />
      {rm.lang !== lang && (
        <Notice tone="warning" className="flex flex-wrap items-center justify-between gap-3">
          <p>{t('roadmap.other_lang', { lang: t(`lang.${rm.lang}`) })}</p>
          <Button busy={busy} onClick={regenerate}>{t('roadmap.regenerate')}</Button>
        </Notice>
      )}
      <ErrorBox error={err} />
      {rm.gaps.summary && <Card><p>{rm.gaps.summary}</p>
        {rm.gaps.drift_flag && <p className="mt-2 text-sm text-warning">{t('roadmap.drift')}</p>}</Card>}
      <Card>
        <h2 className="mb-3 text-xl font-semibold">{t('roadmap.gaps')}</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {['must_have', 'nice_to_have'].map((k) => (
            <div key={k}>
              <h3 className="mb-2 font-semibold">{t(k === 'must_have' ? 'roadmap.must' : 'roadmap.nice')}</h3>
              {rm.gaps[k]?.length ? (
                <ul className="flex flex-wrap gap-2">{rm.gaps[k].map((g) => <li key={g.skill}><Badge tone={k === 'must_have' ? 'red' : 'amber'}>{gapName(g)}</Badge></li>)}</ul>
              ) : <p className="text-muted">{t('roadmap.no_gaps')}</p>}
            </div>
          ))}
        </div>
      </Card>
      <ol className="grid gap-4 md:grid-cols-2">
        {rm.plan.map((w) => (
          <li key={w.week}>
            <Card className="h-full">
              <p className="text-sm font-semibold text-accent">{t('roadmap.week', { n: w.week })}</p>
              <h3 className="mt-1 text-xl font-semibold">{w.focus}</h3>
              <h4 className="mt-3 text-sm font-semibold text-muted">{t('roadmap.goals')}</h4>
              <ul className="mt-1 list-disc space-y-1 pl-5">{w.goals.map((g, i) => <li key={i}>{g}</li>)}</ul>
              {w.resources?.length > 0 && (<>
                <h4 className="mt-3 text-sm font-semibold text-muted">{t('roadmap.resources')}</h4>
                <ul className="mt-1 space-y-1">{w.resources.filter((r) => safeUrl(r.url)).map((r) => (
                  <li key={r.url}><a href={r.url} target="_blank" rel="noreferrer" className={`inline-block py-1 ${linkClass}`}>{r.title}</a></li>
                ))}</ul>
              </>)}
              {w.outcome && <p className="mt-3 text-sm"><span className="font-semibold">{t('roadmap.outcome')}: </span>{w.outcome}</p>}
            </Card>
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap gap-3">
        <ButtonLink to="/chat">{t('score.to_chat')}</ButtonLink>
        <ButtonLink to="/jobs" variant="secondary">{t('score.to_jobs')}</ButtonLink>
      </div>
    </div>
  )
}
