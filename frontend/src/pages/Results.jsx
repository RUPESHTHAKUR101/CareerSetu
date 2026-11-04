import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { num, safeUrl } from '../format'
import { useLoad } from '../hooks'
import ScoreRing, { Bar } from '../components/ScoreRing'
import { Badge, BusyNote, Button, ButtonLink, Card, checkboxClass, ErrorBox, linkClass, Loading, Meter, Notice, PageTitle, Segmented, SourceNote } from '../components/ui'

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

// Resume Quality is about the document; the score above is about the role. Every number here is counted from stated rules.
function QualityCard() {
  const { t } = useTranslation()
  const { data } = useLoad(() => api('/resumes/current/quality').catch(() => null), [])
  if (!data) return null
  return (
    <Card>
      <h2 className="text-xl font-semibold">{t('quality.title')}: <span className="tabular-nums">{num(data.total)}</span>/100</h2>
      <p className="mb-3 text-sm text-muted">{t('quality.intro')}</p>
      <div className="grid gap-4 md:grid-cols-2">
        {data.metrics.map((m) => (
          <div key={m.key}>
            <Bar label={t(`quality.m_${m.key}`)} value={m.score} weight={m.weight} />
            <p className="mt-1 text-sm text-muted">{t(`quality.d_${m.key}`)}</p>
            {m.missing?.length > 0 && <p className="mt-1 text-sm text-fg">{t('quality.fix')}: {m.missing.map((x) => t(`quality.x_${x}`)).join(', ')}</p>}
            {m.evidence?.[0] && <p className="mt-1 text-sm italic text-muted">“{m.evidence[0]}”</p>}
          </div>
        ))}
      </div>
    </Card>
  )
}

// The figures come from the generated validation report, never written in by hand.
function ReliabilityCard({ score }) {
  const { t } = useTranslation()
  const { data: v } = useLoad(() => api('/scoring/validation').catch(() => null), [])
  return (
    <details className="rounded-xl border border-line bg-surface p-4 shadow-card sm:p-6">
      <summary className="cursor-pointer text-xl font-semibold">{t('reliable.title')}</summary>
      <div className="mt-3 space-y-2 text-sm">
        <p>{t('reliable.method')}</p>
        {score.range && <p>{t('reliable.range', { lo: num(score.range[0]), hi: num(score.range[1]) })}</p>}
        <p className="text-muted">{t('score.config', { v: score.config_version })}</p>
        {v ? (
          <>
            <p className="font-semibold">{t('reliable.tested', { n: v.resumes, date: v.date })}</p>
            <ul className="list-disc space-y-1 pl-5">
              <li>{t('reliable.spearman', { n: v.spearman })}</li>
              <li>{t('reliable.accuracy', { n: Math.round(v.band_accuracy * 100) })}</li>
              <li>{t('reliable.mae', { n: v.mae })}</li>
              <li>{t('reliable.repeat', { n: v.run_to_run_std })}</li>
              <li>{t('reliable.lang', { n: v.language_max_difference })}</li>
              <li>{t('reliable.sens', { a: v.sensitivity_passed, b: v.sensitivity_total })}</li>
            </ul>
          </>
        ) : <p className="text-muted">{t('reliable.none')}</p>}
        <p className="text-muted">{t('reliable.limits')}</p>
      </div>
    </details>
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
    <div className="space-y-5">
      <PageTitle title={t('score.title')} subtitle={t('score.for_role', { role: s.role_title })} />
      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <Card className="flex flex-col items-center gap-3 text-center">
          <ScoreRing value={s.total} />
          {s.range && <p className="text-sm font-semibold text-fg">{t('score.range', { lo: num(s.range[0]), hi: num(s.range[1]) })}</p>}
          {s.data_quality && <p className="text-sm text-muted">{t('quality.data', { level: t(`quality.level_${s.data_quality}`) })}</p>}
          <p className="text-sm text-muted">{t('score.same_in_all')}</p>
          {s.hidden_text_found && <Notice tone="warning" className="text-sm">{t('score.hidden_note')}</Notice>}
          <div className="mt-auto w-full space-y-3 pt-2">
            <ErrorBox error={err} />
            {busy && <BusyNote>{t('score.making_roadmap')}</BusyNote>}
            <Button busy={busy} className="w-full" onClick={toRoadmap}>{t('score.to_roadmap')}</Button>
            <ButtonLink to={`/gap/${s.role_id}`} variant="secondary" className="w-full">{t('gap.open')}</ButtonLink>
          </div>
          <p className="text-xs text-muted">{t('score.config', { v: s.config_version })}</p>
        </Card>
        <Card>
          <h2 className="mb-3 text-xl font-semibold">{t('score.breakdown')}</h2>
          <div className="space-y-3">
            {s.components.map((c) => <Bar key={c.key} label={t(`components.${c.key}`)} value={c.score} weight={c.weight} />)}
          </div>
        </Card>
      </div>
      <QualityCard />
      <ReliabilityCard score={s} />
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

function PhaseList({ title, items }) {
  if (!items?.length) return null
  return (
    <div>
      <h4 className="text-sm font-semibold text-muted">{title}</h4>
      <ul className="mt-1 list-disc space-y-1 pl-5">{items.map((x, i) => <li key={i}>{x}</li>)}</ul>
    </div>
  )
}

export function Roadmap() {
  const { id } = useParams()
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const { data: rm, error, loading, reload } = useLoad(() => api(`/roadmaps/${id}`), [id])
  const prog = useLoad(() => api(`/roadmaps/${id}/progress`), [id])
  const [done, setDone] = useState(new Set())
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  useEffect(() => { if (prog.data) setDone(new Set(prog.data.done.map((d) => `${d.week}:${d.goal_index}`))) }, [prog.data])
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const lang = i18n.language
  const phased = rm.format === 'phases_v2'
  const total = rm.plan.reduce((a, w) => a + (w.goals?.length || 0), 0)
  const regenerate = async (hours) => {
    setBusy(true); setErr(null)
    try {
      const n = await api('/roadmaps', { method: 'POST', body: { role_id: rm.role_id, score_id: rm.score_id, lang, hours_per_week: hours || rm.hours_per_week || 10 } })
      nav(`/roadmap/${n.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  // Ticks are saved at once and rolled back if the server says no.
  const toggle = async (week, i) => {
    const key = `${week}:${i}`
    const on = !done.has(key)
    setDone((d) => { const n = new Set(d); if (on) n.add(key); else n.delete(key); return n })
    try { await api(`/roadmaps/${id}/progress`, { method: 'PUT', body: { week, goal_index: i, done: on } }) }
    catch (ex) { setDone((d) => { const n = new Set(d); if (on) n.delete(key); else n.add(key); return n }); setErr(ex) }
  }
  return (
    <div className="space-y-5" lang={rm.lang}>
      <PageTitle title={t('roadmap.title')} subtitle={t('roadmap.for_role', { role: rm.role_title })} />
      {rm.lang !== lang && (
        <Notice tone="warning" className="flex flex-wrap items-center justify-between gap-3">
          <p>{t('roadmap.other_lang', { lang: t(`lang.${rm.lang}`) })}</p>
          <Button busy={busy} onClick={() => regenerate()}>{t('roadmap.regenerate')}</Button>
        </Notice>
      )}
      {rm.outdated && (
        <Notice tone="info" className="flex flex-wrap items-center justify-between gap-3">
          <p>{t('roadmap.outdated')}</p>
          <Button busy={busy} onClick={() => regenerate()}>{t('roadmap.adapt')}</Button>
        </Notice>
      )}
      <SourceNote source={rm.source} error={rm.ai_error ? 'unavailable' : null} />
      <ErrorBox error={err} />
      <div className="grid gap-5 lg:grid-cols-[1fr_300px]">
        <div className="space-y-4 lg:order-2">
          <Card className="space-y-3">
            <Meter value={total ? (100 * done.size) / total : 0} label={t('roadmap.goals_done', { d: done.size, n: total })} />
            {rm.total_weeks && <p className="text-sm text-muted">{t('roadmap.total', { n: rm.total_weeks })}</p>}
            <div className="space-y-1.5">
              <p className="text-sm font-semibold">{t('roadmap.hours')}</p>
              <Segmented label={t('roadmap.hours')} value={String(rm.hours_per_week || 10)} onChange={(h) => Number(h) !== rm.hours_per_week && regenerate(Number(h))}
                options={[5, 10, 15, 20].map((h) => ({ value: String(h), label: h === 20 ? '20+' : String(h) }))} />
              <p className="text-xs text-muted">{busy ? t('roadmap.replanning') : t('roadmap.hours_hint')}</p>
            </div>
          </Card>
          <Card>
            <h2 className="mb-3 text-xl font-semibold">{t('roadmap.gaps')}</h2>
            {['must_have', 'nice_to_have'].map((k) => (
              <div key={k} className="mb-3 last:mb-0">
                <h3 className="mb-2 font-semibold">{t(k === 'must_have' ? 'roadmap.must' : 'roadmap.nice')}</h3>
                {rm.gaps[k]?.length
                  ? <ul className="flex flex-wrap gap-2">{rm.gaps[k].map((g) => <li key={g.skill}><Badge tone={k === 'must_have' ? 'red' : 'slate'}>{g.skill}</Badge></li>)}</ul>
                  : <p className="text-muted">{t('roadmap.no_gaps')}</p>}
              </div>
            ))}
          </Card>
        </div>
        <div className="space-y-4">
          {rm.gaps.summary && <Card><p>{rm.gaps.summary}</p>{rm.gaps.drift_flag && <p className="mt-2 text-sm text-warning">{t('roadmap.drift')}</p>}</Card>}
          <ol className="space-y-4">
            {rm.plan.map((w) => {
              const n = (w.goals || []).filter((_, i) => done.has(`${w.week}:${i}`)).length
              return (
                <li key={w.week}>
                  <Card className="space-y-3">
                    <div>
                      <p className="text-sm font-semibold text-accent">
                        {phased ? `${t('roadmap.phase', { n: w.phase })} · ${t(`roadmap.ph_${w.key}`)}` : t('roadmap.week', { n: w.week })}
                      </p>
                      <h3 className="mt-1 text-xl font-semibold">{w.focus}</h3>
                      <p className="text-sm text-muted">
                        {phased && `${t('roadmap.duration', { n: w.duration_weeks })} · `}{t('roadmap.tasks_done', { d: n, n: w.goals.length })}
                      </p>
                    </div>
                    {w.skills?.length > 0 && <p className="flex flex-wrap gap-1.5">{w.skills.map((x) => <Badge key={x}>{x}</Badge>)}</p>}
                    {phased && (
                      <div className="grid gap-3 sm:grid-cols-2">
                        <PhaseList title={t('roadmap.objectives')} items={w.objectives} />
                        <PhaseList title={t('roadmap.topics')} items={w.topics} />
                        <PhaseList title={t('roadmap.exercises')} items={w.exercises} />
                        <PhaseList title={t('roadmap.projects')} items={w.projects} />
                      </div>
                    )}
                    <div>
                      <h4 className="text-sm font-semibold text-muted">{t(phased ? 'roadmap.tasks' : 'roadmap.goals')}</h4>
                      <ul className="mt-1 space-y-1">
                        {w.goals.map((g, i) => {
                          const on = done.has(`${w.week}:${i}`)
                          return (
                            <li key={i}>
                              <label className="flex min-h-[40px] cursor-pointer items-start gap-3 rounded-md px-1 py-1.5 hover:bg-subtle">
                                <input type="checkbox" className={`mt-0.5 ${checkboxClass}`} checked={on} onChange={() => toggle(w.week, i)} />
                                <span className={on ? 'text-muted line-through' : ''}>{g}</span>
                              </label>
                            </li>
                          )
                        })}
                      </ul>
                    </div>
                    {w.resources?.length > 0 && (
                      <div>
                        <h4 className="text-sm font-semibold text-muted">{t('roadmap.resources')}</h4>
                        <ul className="mt-1 space-y-1">{w.resources.filter((r) => safeUrl(r.url)).map((r) => (
                          <li key={r.url}><a href={r.url} target="_blank" rel="noopener noreferrer" className={`inline-block py-1 ${linkClass}`}>{r.title}</a></li>
                        ))}</ul>
                      </div>
                    )}
                    {(w.outcomes?.length > 0 || w.outcome) && (
                      <p className="text-sm"><span className="font-semibold">{t('roadmap.outcome')}: </span>{w.outcomes?.length ? w.outcomes.join('; ') : w.outcome}</p>
                    )}
                  </Card>
                </li>
              )
            })}
          </ol>
        </div>
      </div>
      <div className="flex flex-wrap gap-3">
        <ButtonLink to="/chat">{t('score.to_chat')}</ButtonLink>
        <ButtonLink to="/jobs" variant="secondary">{t('score.to_jobs')}</ButtonLink>
        <ButtonLink to="/dashboard" variant="ghost">{t('nav.dashboard')}</ButtonLink>
      </div>
    </div>
  )
}
