import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { Badge, BusyNote, Button, ButtonLink, Card, Empty, ErrorBox, PageTitle, SourceNote } from '../components/ui'

// Personalised career recommendations: every role ranked in code, the best ones explained from the student's own gaps.
export function Explore() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const nav = useNavigate()
  const { refreshMe } = useAuth()
  // The stored set first (instant); "Refresh" asks again with the latest profile.
  const [fresh, setFresh] = useState(0)
  const { data, error, loading, reload } = useLoad(() => api(`/recommendations/roles?lang=${lang}${fresh ? '' : '&cached=true'}`), [lang, fresh])
  const [busy, setBusy] = useState(null)
  const [err, setErr] = useState(null)
  if (loading && !data) return <BusyNote>{t('explore.working')}</BusyNote>
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const score = async (id) => {
    setBusy(id); setErr(null)
    try {
      await api('/me', { method: 'PATCH', body: { target_role_ids: [id] } })
      refreshMe().catch(() => {})
      const s = await api('/scores', { method: 'POST', body: { role_id: id, lang } })
      nav(`/score/${s.id}`)
    } catch (ex) { setErr(ex); setBusy(null) }
  }
  const empty = !data.roles?.length || data.roles.every((r) => !r.skill_compatibility)
  return (
    <div className="space-y-5">
      <PageTitle title={t('explore.title')} subtitle={t('explore.subtitle')} />
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" busy={loading} onClick={() => setFresh((n) => n + 1)}>{t('explore.refresh')}</Button>
        <SourceNote source={data.source} error={data.ai_error ? 'unavailable' : null} />
      </div>
      {empty ? (
        <Empty><p>{t('explore.need_skills')}</p><ButtonLink to="/profile" className="mt-3">{t('nav.profile')}</ButtonLink></Empty>
      ) : (<>
        <ErrorBox error={err} />
        <ol className="space-y-4">
          {data.roles.map((r, i) => (
            <li key={r.id}>
              <Card>
                <div className="flex flex-col gap-4 md:flex-row md:items-start">
                  <div className="flex items-center gap-3 md:w-60 md:shrink-0">
                    <span className="text-2xl font-bold tabular-nums text-muted">{i + 1}</span>
                    <div className="min-w-0">
                      <h2 className="text-xl font-semibold">{r.title}</h2>
                      <p className="text-sm text-muted">{r.title_alt}</p>
                      <p className="mt-1"><Badge tone="red">{t('jobs.fit', { n: Math.round(r.fit) })}</Badge></p>
                    </div>
                  </div>
                  <div className="min-w-0 flex-1 space-y-2" lang={lang}>
                    {r.advice?.why && <p>{r.advice.why}</p>}
                    {r.advice?.have && <p className="text-sm"><span className="font-semibold">{t('explore.have')}: </span>{r.advice.have}</p>}
                    {r.advice?.missing && <p className="text-sm"><span className="font-semibold">{t('explore.missing')}: </span>{r.advice.missing}</p>}
                    <div className="flex flex-wrap gap-1.5">
                      {r.matched_skills.slice(0, 4).map((s) => <Badge key={s}>{s}</Badge>)}
                      {(r.partial_skills || []).filter((p) => p.why === 'transferable').slice(0, 2).map((p) => <Badge key={p.name}>{t('jobs.transfer', { via: p.via, skill: p.name })}</Badge>)}
                      {r.missing_must_have.slice(0, 3).map((s) => <Badge key={s} tone="red">{s}</Badge>)}
                    </div>
                    {r.advice?.learn_next?.length > 0 && <p className="text-sm"><span className="font-semibold">{t('explore.learn_next')}: </span>{r.advice.learn_next.join(' → ')}</p>}
                    {r.advice?.projects?.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">{r.advice.projects.map((p, k) => <li key={k}>{p}</li>)}</ul>}
                    {r.advice?.target_roles?.length > 0 && <p className="text-sm"><span className="font-semibold">{t('explore.search_for')}: </span>{r.advice.target_roles.join(', ')}</p>}
                    <p className="text-sm">{r.advice?.timeline || t('gap.weeks', { n: r.weeks_to_ready, h: r.hours_per_week })}</p>
                    <p className="text-xs tabular-nums text-muted">{t('explore.working2', { c: r.skill_compatibility, s: r.semantic })}</p>
                  </div>
                  <div className="flex flex-col gap-2 md:self-center">
                    <ButtonLink to={`/gap/${r.id}`} variant="secondary">{t('gap.open')}</ButtonLink>
                    <Button variant="ghost" busy={busy === r.id} disabled={!!busy} onClick={() => score(r.id)}>{t('explore.score')}</Button>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ol>
        {data.others?.length > 0 && (
          <details className="rounded-xl border border-line bg-surface p-4">
            <summary className="cursor-pointer font-semibold">{t('explore.others', { count: data.others.length })}</summary>
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {data.others.map((o) => (
                <li key={o.id} className="flex items-center justify-between rounded-lg border border-line px-3 py-2 text-sm">
                  <span>{o.title}</span><span className="tabular-nums text-muted">{Math.round(o.fit)}%</span>
                </li>
              ))}
            </ul>
          </details>
        )}
      </>)}
    </div>
  )
}
