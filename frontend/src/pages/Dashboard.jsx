import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { Badge, ButtonLink, Card, Empty, ErrorBox, inputClass, Loading, Meter, PageTitle, ScoreDial, Stat } from '../components/ui'

const pct = (v) => (v == null ? '—' : `${Math.round(v * 10) / 10}%`)

function Section({ title, link, children }) {
  return (
    <Card className="space-y-3">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-xl font-semibold">{title}</h2>
        {link}
      </div>
      {children}
    </Card>
  )
}

// Placement readiness: every number is computed by the server from stored data; this page only shows it.
export function Dashboard() {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const lang = i18n.language
  const [role, setRole] = useState('')
  const { data: d, error, loading, reload } = useLoad(() => api(`/dashboard?lang=${lang}${role ? `&role_id=${role}` : ''}`), [lang, role])
  if (loading && !d) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const first = user.full_name.split(/\s+/)[0]
  if (!d.has_resume && !d.technical) {
    return (
      <div>
        <PageTitle title={t('dash.hello', { name: first })} subtitle={t('dash.start_sub')} />
        <Empty><p className="font-semibold text-fg">{t('dash.empty_title')}</p><p className="mt-1">{t('dash.empty_body')}</p>
          <ButtonLink to="/profile" className="mt-4">{t('dash.empty_cta')}</ButtonLink></Empty>
      </div>
    )
  }
  const r = d.readiness
  const m = d.measures
  const roles = [...d.selected_roles, ...d.roles_scored.filter((x) => !d.selected_roles.some((y) => y.id === x.id))]
  const tech = d.technical
  const prog = d.career_progress
  const market = d.market
  const more = (to, key) => <Link to={to} className="inline-block py-2 text-sm font-semibold text-accent underline underline-offset-2 hover:text-accent-hover">{t(key)}</Link>
  return (
    <div className="space-y-5">
      <PageTitle title={t('dash.hello', { name: first })} subtitle={d.role ? t('dash.for_role', { role: d.role.title }) : t('dash.no_role')} />
      {roles.length > 1 && (
        <label className="flex flex-wrap items-center gap-2 text-sm">
          <span className="text-muted">{t('dash.target')}</span>
          <select className={`${inputClass} !w-auto`} value={role || d.role?.id || ''} onChange={(e) => setRole(e.target.value)}>
            {roles.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
          </select>
        </label>
      )}

      <div className="grid gap-5 lg:grid-cols-[1.15fr_1fr]">
        <Card className="space-y-4">
          <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-start">
            <div className="flex flex-col items-center gap-2">
              <ScoreDial value={r.score} label={t('dash.readiness')} />
              <p className="text-xs text-muted">{t('dash.coverage', { n: Math.round(r.coverage) })}</p>
            </div>
            <div className="w-full flex-1 space-y-3">
              <div>
                <h2 className="text-xl font-semibold">{t('dash.readiness_title')}</h2>
                <p className="text-sm text-muted">{t('dash.readiness_sub2')}</p>
              </div>
              {r.breakdown.map((b) => (
                <Meter key={b.key} value={b.value ?? 0} label={`${t(`dash.p_${b.key}`)} · ${Math.round(b.weight * 100)}%${b.measured ? '' : ` · ${t('dash.not_measured')}`}`} />
              ))}
            </div>
          </div>
          <details className="rounded-lg border border-line p-3">
            <summary className="cursor-pointer font-semibold">{t('dash.how')}</summary>
            <ul className="mt-2 space-y-1.5 text-sm">
              {r.breakdown.map((b) => <li key={b.key}><span className="font-semibold">{t(`dash.p_${b.key}`)} ({Math.round(b.weight * 100)}%): </span>{t(`dash.how_${b.key}`)}</li>)}
            </ul>
            <p className="mt-2 text-sm text-muted">{t('dash.how_missing')}</p>
          </details>
        </Card>

        <Section title={t('dash.next')}>
          {d.insights.length ? (
            <ol className="space-y-2">
              {d.insights.map((x, i) => (
                <li key={x.code + i}>
                  <Link to={x.href} className="flex items-start gap-3 rounded-lg border border-line px-3 py-2.5 text-sm transition-colors hover:border-accent hover:bg-subtle" lang={lang}>
                    <span className="grid size-6 shrink-0 place-items-center rounded-full bg-tint text-xs font-semibold text-on-tint">{i + 1}</span>
                    <span className="min-w-0 flex-1">{x.title}</span>
                  </Link>
                </li>
              ))}
            </ol>
          ) : <p className="text-muted">{t('dash.all_done')}</p>}
        </Section>
      </div>

      <section aria-label={t('dash.measures')} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label={t('dash.m_profile')} value={pct(m.profile_completeness)} hint={t('dash.m_profile_hint')} to="/profile" />
        <Stat label={t('dash.m_skills')} value={pct(m.skill_compatibility)} hint={m.skill_compatibility == null ? t('dash.not_measured') : t('dash.m_skills_hint')} to={d.role ? `/gap/${d.role.id}` : '/role'} />
        <Stat label={t('dash.m_resume')} value={pct(m.resume_quality)} hint={m.resume_quality == null ? t('dash.not_measured') : t('dash.m_resume_hint')} />
        <Stat label={t('dash.m_fit')} value={pct(m.role_fit_score)} hint={m.role_fit_score == null ? t('dash.not_measured') : t('dash.m_fit_hint')} to={d.latest_score ? `/score/${d.latest_score.id}` : '/role'} />
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title={t('dash.technical')} link={d.role && more(`/gap/${d.role.id}`, 'gap.open')}>
          {tech ? (<>
            {tech.compatibility != null && <Meter value={tech.compatibility} label={t('dash.m_skills')} />}
            <ul className="flex flex-wrap gap-1.5">{tech.skills.slice(0, 16).map((s) => <li key={s.name_en}><Badge>{s.name_en} · {t(`pf.prof_${s.proficiency}`)}</Badge></li>)}</ul>
            {tech.missing.length > 0 && <p className="text-sm"><span className="font-semibold">{t('gap.g_missing')}: </span>{tech.missing.join(', ')}</p>}
            {tech.partial.some((p) => p.why === 'transferable') && (
              <p className="text-sm text-muted">{tech.partial.filter((p) => p.why === 'transferable').map((p) => t('jobs.transfer', { via: p.via, skill: p.name })).join(' · ')}</p>
            )}
            {tech.weeks_to_ready != null && <p className="text-sm text-muted">{tech.weeks_to_ready ? t('gap.weeks', { n: tech.weeks_to_ready, h: 10 }) : t('gap.ready')}</p>}
          </>) : <p className="text-muted">{t('dash.no_role')}</p>}
        </Section>

        <Section title={t('dash.resume')} link={more('/profile', 'nav.profile')}>
          {d.resume ? (
            <div className="space-y-2 text-sm">
              {d.resume.quality != null && <Meter value={d.resume.quality} label={t('dash.m_resume')} />}
              {d.resume.strengths.length > 0 && <p><span className="font-semibold">{t('dash.strengths')}: </span>{d.resume.strengths.join(', ')}</p>}
              {d.resume.missing_info.length > 0 && <p><span className="font-semibold">{t('dash.missing_info')}: </span>{d.resume.missing_info.map((k) => t(`dash.mi_${k}`, { defaultValue: k })).join(', ')}</p>}
              {d.resume.suggestions.length > 0
                ? <ul className="space-y-1.5">{d.resume.suggestions.map((s) => <li key={s.code + s.title} className="flex justify-between gap-3"><span>{s.title}</span><span className="shrink-0 font-semibold tabular-nums text-accent">+{Math.round(s.gain * 10) / 10}</span></li>)}</ul>
                : !d.resume.scored && <p className="text-muted">{t('dash.score_first')} <Link to="/role" className="font-semibold text-accent underline">{t('dash.score_cta')}</Link></p>}
            </div>
          ) : <p className="text-muted">{t('dash.no_resume')}</p>}
        </Section>

        <Section title={t('dash.progress')}>
          {d.selected_roles.length > 0 && <p className="flex flex-wrap items-center gap-1.5 text-sm"><span className="text-muted">{t('dash.paths')}:</span>{d.selected_roles.map((x) => <Badge key={x.id}>{x.title}</Badge>)}</p>}
          {prog ? (
            <div className="space-y-3">
              <Meter value={prog.percent} label={t('roadmap.goals_done', { d: prog.done, n: prog.total })} />
              {prog.format === 'phases_v2' && (
                <ol className="grid grid-cols-6 gap-1" aria-label={t('dash.phases')}>
                  {prog.phases.map((p) => <li key={p.n} title={p.title} className={`h-2 rounded-full ${p.total && p.done === p.total ? 'bg-accent' : p.done ? 'bg-accent/40' : 'bg-subtle'}`} />)}
                </ol>
              )}
              {prog.current_phase && <p className="text-sm"><span className="font-semibold">{t('dash.current_phase')}: </span>{prog.current_phase.title}</p>}
              {prog.pending.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">{prog.pending.map((g, i) => <li key={i}>{g}</li>)}</ul>}
              <ButtonLink to={`/roadmap/${prog.roadmap_id}`} variant="secondary">{t('dash.open_roadmap')}</ButtonLink>
            </div>
          ) : <p className="text-muted">{t('dash.no_roadmap')} {d.role && <Link to={`/gap/${d.role.id}`} className="font-semibold text-accent underline">{t('gap.make_roadmap')}</Link>}</p>}
          <p className="text-xs text-muted">{t('dash.interviews', { n: d.interview.answers })} · {t('dash.projects_n', { n: d.counts.projects })}</p>
        </Section>

        <Section title={t('dash.market')} link={more('/jobs', 'nav.jobs')}>
          {market && market.jobs_considered > 0 ? (
            <div className="space-y-3">
              <dl className="grid grid-cols-3 gap-2 text-center text-sm">
                <div className="rounded-lg bg-subtle p-2"><dt className="text-muted">{t('dash.jobs_fetched')}</dt><dd className="font-semibold tabular-nums">{market.jobs_considered}</dd></div>
                <div className="rounded-lg bg-subtle p-2"><dt className="text-muted">{t('dash.relevant')}</dt><dd className="font-semibold tabular-nums">{market.relevant_jobs}</dd></div>
                <div className="rounded-lg bg-subtle p-2"><dt className="text-muted">{t('dash.avg_fit')}</dt><dd className="font-semibold tabular-nums">{pct(market.average_fit_top10)}</dd></div>
              </dl>
              {market.best.length > 0 && (
                <ul className="space-y-1 text-sm">
                  {market.best.map((j) => (
                    <li key={j.id}><Link to={`/jobs/${j.id}`} className="flex justify-between gap-3 rounded-md px-2 py-1 hover:bg-subtle">
                      <span className="min-w-0 truncate">{j.title} · <span className="text-muted">{j.company}</span></span><span className="shrink-0 font-semibold tabular-nums">{Math.round(j.fit)}%</span>
                    </Link></li>
                  ))}
                </ul>
              )}
              {market.most_demanded.length > 0 && (
                <div className="space-y-2">
                  <p className="text-sm font-semibold">{t('dash.demanded')}</p>
                  {market.most_demanded.slice(0, 6).map((x) => {
                    const max = Math.max(...market.most_demanded.map((y) => y.postings))
                    return <Meter key={x.skill} value={(100 * x.postings) / max} tone={x.have ? 'accent' : 'danger'} showValue={false} label={`${x.skill} · ${x.postings}${x.have ? ' ✓' : ''}`} />
                  })}
                  <p className="text-xs text-muted">{t('dash.demanded_note')}</p>
                </div>
              )}
            </div>
          ) : <Empty><p>{t('dash.no_market')}</p><ButtonLink to="/jobs" className="mt-3">{t('live.refresh')}</ButtonLink></Empty>}
        </Section>
      </div>
    </div>
  )
}
