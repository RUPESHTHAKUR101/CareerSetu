import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { Badge, BusyNote, Button, ButtonLink, Card, Empty, ErrorBox, inputClass, PageTitle, ScoreDial, SourceNote } from '../components/ui'

const GROUPS = ['possessed', 'partial', 'missing', 'optional']
// Group colours from the theme only: filled accent, tinted accent, error, and the muted surface.
const BAR = { possessed: 'bg-accent', partial: 'bg-accent/40', missing: 'bg-danger', optional: 'bg-line-strong' }
const PRIORITY_TONE = { high: 'red', medium: 'slate', low: 'slate' }

// /gap: the first target role's analysis, or the role picker when there is none yet.
export function SkillGapIndex() {
  const { user } = useAuth()
  const rid = user?.profile?.target_role_ids?.[0]
  return <Navigate to={rid ? `/gap/${rid}` : '/role'} replace />
}

export function SkillGap() {
  const { roleId } = useParams()
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const nav = useNavigate()
  const [refresh, setRefresh] = useState(0)
  const { data: g, error, loading, reload } = useLoad(() => api(`/skill-gap/${roleId}?lang=${lang}${refresh ? '&refresh=true' : ''}`), [roleId, lang, refresh])
  const roles = useLoad(() => api('/roles'), [])
  const [making, setMaking] = useState(false)
  const [err, setErr] = useState(null)
  if (loading && !g) return <BusyNote>{t('gap.working')}</BusyNote>
  if (error?.code === 'no_resume') return <Empty><p>{t('gap.need_resume')}</p><ButtonLink to="/profile" className="mt-3">{t('nav.profile')}</ButtonLink></Empty>
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const title = lang === 'as' ? g.role.title_as : g.role.title_en
  const name = (x) => (lang === 'as' && x.name_as ? `${x.name_as} (${x.name_en})` : x.name_en)
  const total = GROUPS.reduce((a, k) => a + g.counts[k], 0) || 1
  const makeRoadmap = async () => {
    setMaking(true); setErr(null)
    try {
      const rm = await api('/roadmaps', { method: 'POST', body: { role_id: roleId, lang, hours_per_week: g.estimate.hours_per_week } })
      nav(`/roadmap/${rm.id}`)
    } catch (ex) { setErr(ex); setMaking(false) }
  }
  return (
    <div className="space-y-5">
      <PageTitle title={t('gap.title', { role: title })} subtitle={t('gap.subtitle')} />
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1.5">
          <span className="block text-sm font-semibold">{t('gap.role')}</span>
          <select className={`${inputClass} !w-auto`} value={roleId} onChange={(e) => nav(`/gap/${e.target.value}`)}>
            {(roles.data || []).map((r) => <option key={r.id} value={r.id}>{lang === 'as' ? r.title_as : r.title_en}</option>)}
          </select>
        </label>
        <Button variant="secondary" busy={loading} onClick={() => setRefresh((n) => n + 1)}>{t('gap.refresh')}</Button>
      </div>

      <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
        <Card className="flex flex-col items-center gap-3 text-center">
          <ScoreDial value={g.skill_compatibility} label={t('gap.compat')} />
          <p className="text-sm">{g.estimate.weeks_to_ready ? t('gap.weeks', { n: g.estimate.weeks_to_ready, h: g.estimate.hours_per_week }) : t('gap.ready')}</p>
          <p className="text-xs text-muted">{t('gap.compat_how')}</p>
        </Card>
        <Card className="space-y-4">
          <h2 className="text-xl font-semibold">{t('gap.overview')}</h2>
          <div className="flex h-3 overflow-hidden rounded-full bg-subtle" role="img" aria-label={GROUPS.map((k) => `${t(`gap.g_${k}`)} ${g.counts[k]}`).join(', ')}>
            {GROUPS.map((k) => g.counts[k] > 0 && <span key={k} className={BAR[k]} style={{ width: `${(100 * g.counts[k]) / total}%` }} />)}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {GROUPS.map((k) => (
              <section key={k}>
                <h3 className="mb-1.5 flex items-center gap-2 text-sm font-semibold">
                  <span className={`size-2.5 rounded-sm ${BAR[k]}`} aria-hidden="true" />{t(`gap.g_${k}`)} · {g.counts[k]}
                </h3>
                {g.groups[k].length ? (
                  <ul className="space-y-1">
                    {g.groups[k].map((x) => (
                      <li key={x.skill_id} className="text-sm">
                        <span className="font-semibold">{name(x)}{x.must_have ? ' *' : ''}</span>
                        {x.why && <span className="text-muted"> · {t(`gap.why_${x.why}`, { via: x.via })}</span>}
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-sm text-muted">{t('gap.none')}</p>}
              </section>
            ))}
          </div>
          <p className="text-xs text-muted">{t('gap.must_note')}</p>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-xl font-semibold">{t('gap.priorities')}</h2>
          {g.priorities.length ? (
            <ol className="space-y-2">
              {g.priorities.map((p, i) => (
                <li key={p.skill_id} className="flex items-center gap-3 rounded-lg border border-line px-3 py-2">
                  <span className="grid size-7 shrink-0 place-items-center rounded-full bg-tint text-sm font-semibold text-on-tint">{i + 1}</span>
                  <span className="min-w-0 flex-1">
                    <span className="font-semibold">{p.name_en}</span>
                    <span className="block text-xs text-muted">{t(`gap.r_${p.reason}`)}{p.via ? ` · ${t('gap.why_transferable', { via: p.via })}` : ''}</span>
                  </span>
                  <Badge tone={PRIORITY_TONE[p.priority]}>{t(`gap.p_${p.priority}`)}</Badge>
                  <span className="w-12 text-right text-xs tabular-nums text-muted">~{p.hours} h</span>
                </li>
              ))}
            </ol>
          ) : <p className="text-muted">{t('gap.no_priorities')}</p>}
        </Card>
        <Card>
          <h2 className="mb-3 text-xl font-semibold">{t('gap.project_reqs')}</h2>
          {g.project_requirements.length
            ? <ul className="list-disc space-y-1 pl-5">{g.project_requirements.map((s) => <li key={s.key}>{lang === 'as' ? s.label_as : s.label_en}</li>)}</ul>
            : <p className="text-muted">{t('gap.reqs_met')}</p>}
          {g.signals_met?.length > 0 && <p className="mt-3 text-sm">{t('gap.reqs_have', { list: g.signals_met.map((s) => (lang === 'as' ? s.label_as : s.label_en)).join(', ') })}</p>}
        </Card>
      </div>

      <Card className="space-y-3" lang={g.lang}>
        <h2 className="text-xl font-semibold">{t('gap.strategy')}</h2>
        <SourceNote source={g.ai.source} error={g.ai.error} />
        {g.ai.summary && <p>{g.ai.summary}</p>}
        {g.ai.strategy.length > 0 && (
          <ol className="space-y-3">
            {g.ai.strategy.map((s, i) => (
              <li key={i} className="rounded-lg border border-line p-3">
                <p className="font-semibold">{i + 1}. {s.skill}</p>
                {s.why && <p className="mt-1 text-sm">{s.why}</p>}
                {s.how && <p className="mt-1 text-sm"><span className="font-semibold">{t('gap.how')}: </span>{s.how}</p>}
                {s.project && <p className="mt-1 text-sm"><span className="font-semibold">{t('gap.practice')}: </span>{s.project}</p>}
              </li>
            ))}
          </ol>
        )}
        {g.ai.projects.length > 0 && (
          <div>
            <h3 className="mb-2 font-semibold">{t('gap.projects')}</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              {g.ai.projects.map((p, i) => (
                <div key={i} className="rounded-lg bg-subtle p-3">
                  <p className="font-semibold">{p.title}</p>
                  <p className="mt-1 text-sm">{p.description}</p>
                  {p.skills?.length > 0 && <p className="mt-2 flex flex-wrap gap-1">{p.skills.map((s) => <Badge key={s}>{s}</Badge>)}</p>}
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>

      <ErrorBox error={err} />
      <div className="flex flex-wrap gap-3">
        <Button busy={making} onClick={makeRoadmap}>{t('gap.make_roadmap')}</Button>
        <ButtonLink to="/jobs" variant="secondary">{t('score.to_jobs')}</ButtonLink>
        <ButtonLink to="/chat" variant="ghost">{t('score.to_chat')}</ButtonLink>
      </div>
    </div>
  )
}
