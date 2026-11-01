import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useLoad } from '../hooks'
import ScoreRing, { Bar } from '../components/ScoreRing'
import { Badge, Button, Card, ErrorBox, Loading, PageTitle } from '../components/ui'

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
  const skillName = (m) => (lang === 'as' && m.name_as ? m.name_as : m.name_en)
  return (
    <div className="space-y-5">
      <PageTitle title={t('score.title')} subtitle={t('score.for_role', { role: s.role_title })} />
      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <Card className="flex flex-col items-center gap-3 text-center">
          <ScoreRing value={s.total} />
          <p className="text-sm text-slate-600">{t('score.same_in_all')}</p>
          {s.hidden_text_found && <p className="rounded-lg bg-accent-100 p-2 text-sm text-accent-700">{t('score.hidden_note')}</p>}
          <p className="text-xs text-slate-500">{t('score.config', { v: s.config_version, src: s.rubric_source })}</p>
        </Card>
        <Card>
          <h2 className="mb-3 text-lg font-semibold">{t('score.breakdown')}</h2>
          <div className="space-y-3">
            {s.components.map((c) => <Bar key={c.key} label={t(`components.${c.key}`)} value={c.score} weight={c.weight} />)}
          </div>
        </Card>
      </div>
      <Card>
        <h2 className="mb-3 text-lg font-semibold">{t('score.fixes')}</h2>
        <ol className="space-y-3">
          {s.top_fixes.map((f, i) => (
            <li key={`${f.code}-${i}`} className="flex items-start gap-3">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-700 font-bold text-white">{i + 1}</span>
              <div className="flex-1">
                <p className="font-medium text-slate-900">{f.title}</p>
              </div>
              <Badge tone="green">{t('score.gain', { g: f.gain })}</Badge>
            </li>
          ))}
        </ol>
      </Card>
      <Card>
        <h2 className="mb-2 text-lg font-semibold">{t('score.explanation')}</h2>
        {loading ? <Loading /> : <p className="whitespace-pre-line leading-relaxed text-slate-800">{s.explanation}</p>}
      </Card>
      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <h2 className="mb-2 font-semibold">{t('score.matched')}</h2>
          <ul className="flex flex-wrap gap-2">{s.matched_skills.map((m) => <li key={m.skill_id}><Badge tone="green">{skillName(m)}</Badge></li>)}</ul>
        </Card>
        <Card>
          <h2 className="mb-2 font-semibold">{t('score.missing')}</h2>
          <ul className="flex flex-wrap gap-2">
            {s.missing_skills.map((m) => <li key={m.skill_id}><Badge tone={m.must_have ? 'red' : 'amber'}>{skillName(m)} · {t(m.must_have ? 'score.must' : 'score.nice')}</Badge></li>)}
          </ul>
        </Card>
      </div>
      <ErrorBox error={err} />
      {busy && <p role="status" className="text-brand-800">{t('score.making_roadmap')}</p>}
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} onClick={toRoadmap}>{t('score.to_roadmap')}</Button>
        <Link to="/chat" className="rounded-xl border border-brand-700 px-4 py-2.5 font-semibold text-brand-800 hover:bg-brand-50">{t('score.to_chat')}</Link>
        <Link to="/jobs" className="rounded-xl border border-brand-700 px-4 py-2.5 font-semibold text-brand-800 hover:bg-brand-50">{t('score.to_jobs')}</Link>
        <Link to="/role" className="rounded-xl px-4 py-2.5 font-semibold text-brand-800 hover:bg-brand-50">{t('score.rescore')}</Link>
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
  const gapName = (g) => (lang === 'as' && g.skill_as ? `${g.skill_as} (${g.skill})` : g.skill)
  return (
    <div className="space-y-5" lang={rm.lang}>
      <PageTitle title={t('roadmap.title')} subtitle={t('roadmap.for_role', { role: rm.role_title })} />
      {rm.lang !== lang && (
        <Card className="flex flex-wrap items-center justify-between gap-3 bg-accent-100">
          <p>{t('roadmap.other_lang', { lang: t(`lang.${rm.lang}`) })}</p>
          <Button busy={busy} onClick={regenerate}>{t('roadmap.regenerate')}</Button>
        </Card>
      )}
      <ErrorBox error={err} />
      {rm.gaps.summary && <Card><p className="leading-relaxed">{rm.gaps.summary}</p>
        {rm.gaps.drift_flag && <p className="mt-2 text-sm text-accent-700">{t('roadmap.drift')}</p>}</Card>}
      <Card>
        <h2 className="mb-3 text-lg font-semibold">{t('roadmap.gaps')}</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {['must_have', 'nice_to_have'].map((k) => (
            <div key={k}>
              <h3 className="mb-2 font-medium">{t(k === 'must_have' ? 'roadmap.must' : 'roadmap.nice')}</h3>
              {rm.gaps[k]?.length ? (
                <ul className="flex flex-wrap gap-2">{rm.gaps[k].map((g) => <li key={g.skill}><Badge tone={k === 'must_have' ? 'red' : 'amber'}>{gapName(g)}</Badge></li>)}</ul>
              ) : <p className="text-slate-600">{t('roadmap.no_gaps')}</p>}
            </div>
          ))}
        </div>
      </Card>
      <ol className="grid gap-4 md:grid-cols-2">
        {rm.plan.map((w) => (
          <li key={w.week}>
            <Card className="h-full">
              <p className="text-sm font-semibold uppercase tracking-wide text-accent-700">{t('roadmap.week', { n: w.week })}</p>
              <h3 className="mt-1 text-lg font-semibold">{w.focus}</h3>
              <h4 className="mt-3 text-sm font-semibold text-slate-700">{t('roadmap.goals')}</h4>
              <ul className="mt-1 list-disc space-y-1 pl-5">{w.goals.map((g, i) => <li key={i}>{g}</li>)}</ul>
              {w.resources?.length > 0 && (<>
                <h4 className="mt-3 text-sm font-semibold text-slate-700">{t('roadmap.resources')}</h4>
                <ul className="mt-1 space-y-1">{w.resources.map((r) => (
                  <li key={r.url}><a href={r.url} target="_blank" rel="noreferrer" className="text-brand-800 underline">{r.title}</a></li>
                ))}</ul>
              </>)}
              {w.outcome && <p className="mt-3 text-sm"><span className="font-semibold">{t('roadmap.outcome')}: </span>{w.outcome}</p>}
            </Card>
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap gap-3">
        <Link to="/chat" className="rounded-xl bg-brand-700 px-4 py-2.5 font-semibold text-white hover:bg-brand-800">{t('score.to_chat')}</Link>
        <Link to="/jobs" className="rounded-xl border border-brand-700 px-4 py-2.5 font-semibold text-brand-800 hover:bg-brand-50">{t('score.to_jobs')}</Link>
      </div>
    </div>
  )
}
