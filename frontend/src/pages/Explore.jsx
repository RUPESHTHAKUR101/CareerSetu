import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { CheckCircle2, Compass, Info, Target, XCircle } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { FitRing } from './Jobs'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Notice, Page, PageSkeleton, PageTitle, SourceTag, WorkingPanel, listItem,
} from '../components/ui'

export function Explore() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const nav = useNavigate()
  const { refreshMe } = useAuth()
  const { data, error, loading, reload } = useLoad(() => api(`/recommendations/roles?lang=${lang}`), [lang])
  const [busy, setBusy] = useState(null)
  const [err, setErr] = useState(null)
  if (loading) return <Page><PageTitle title={t('explore.title')} subtitle={t('explore.subtitle')} /><WorkingPanel steps={[t('explore.st_skills'), t('explore.st_match'), t('explore.st_reasons')]} /></Page>
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const score = async (id) => {
    setBusy(id); setErr(null)
    try {
      await api('/me', { method: 'PATCH', body: { target_role_ids: [id] } })
      refreshMe().catch(() => {})
      const s = await api('/scores', { method: 'POST', body: { role_id: id, lang } })
      nav(`/score/${s.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(null) }
  }
  return (
    <Page>
      <PageTitle eyebrow={t('explore.eyebrow')} title={t('explore.title')} subtitle={t('explore.subtitle')} actions={<SourceTag source={data.source} />} />
      {!data.skills_confirmed ? (
        <EmptyState icon={Compass} title={t('explore.need_skills')} action={<Button as={Link} to="/onboarding">{t('landing.cta')}</Button>} />
      ) : (<>
        <ErrorBox error={err} />
        <ol className="space-y-3">
          {data.roles.map((r, i) => (
            <motion.li key={r.id} variants={listItem} initial="hidden" animate="show" custom={i}>
              <Card>
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
                  <div className="flex items-center gap-3 sm:w-64 sm:shrink-0">
                    <span className="font-display text-2xl font-semibold text-muted tnum">{i + 1}</span>
                    <FitRing value={r.fit} size={58} />
                    <div className="min-w-0">
                      <h2 className="font-semibold leading-snug">{r.title}</h2>
                      <p className="text-sm text-muted">{r.title_alt}</p>
                    </div>
                  </div>
                  <div className="min-w-0 flex-1 space-y-2">
                    {r.reason && <p lang={lang}>{r.reason}</p>}
                    <div className="flex flex-wrap gap-1.5">
                      {r.matched_skills.slice(0, 4).map((s) => <Badge key={s} tone="tea" icon={CheckCircle2}>{s}</Badge>)}
                      {r.missing_must_have.slice(0, 3).map((s) => <Badge key={s} tone="gamosa" icon={XCircle}>{s}</Badge>)}
                    </div>
                    <p className="text-xs text-muted tnum">{t('explore.working', { o: r.skill_overlap, s: r.semantic })}</p>
                  </div>
                  <Button variant="secondary" icon={Target} busy={busy === r.id} disabled={!!busy} onClick={() => score(r.id)} className="sm:self-center">
                    {t('explore.score')}
                  </Button>
                </div>
              </Card>
            </motion.li>
          ))}
        </ol>
        {data.others?.length > 0 && (
          <details className="mt-5 rounded-card border border-line bg-surface p-4">
            <summary className="cursor-pointer font-semibold">{t('explore.others', { count: data.others.length })}</summary>
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {data.others.map((o) => (
                <li key={o.id} className="flex items-center justify-between rounded-ctl border border-line px-3 py-2 text-sm">
                  <span>{o.title}</span><span className="tnum text-muted">{Math.round(o.fit)}%</span>
                </li>
              ))}
            </ul>
          </details>
        )}
        <Notice tone="ink" icon={Info} className="mt-5">{t('explore.method', { o: Math.round(data.method.overlap_weight * 100), s: Math.round(data.method.semantic_weight * 100) })}</Notice>
      </>)}
    </Page>
  )
}
