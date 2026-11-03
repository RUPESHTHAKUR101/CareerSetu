import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { PenLine, ShieldAlert, ShieldCheck } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks'
import { DraftView, OutreachWriter } from '../components/Outreach'
import { Badge, Card, EmptyState, ErrorBox, Page, PageSkeleton, PageTitle, Tabs, cx } from '../components/ui'

export function Drafts() {
  const { t, i18n } = useTranslation()
  const { data, error, loading, reload } = useLoad(() => api('/drafts'), [])
  const [tab, setTab] = useState('list')
  const [open, setOpen] = useState(null)
  const when = (iso) => new Date(iso).toLocaleDateString(i18n.language === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium' })
  return (
    <Page>
      <PageTitle title={t('drafts.title')} subtitle={t('drafts.subtitle')} />
      <Tabs label={t('drafts.title')} value={tab} onChange={setTab} className="mb-5 max-w-md"
        tabs={[{ id: 'list', label: t('drafts.mine') }, { id: 'new', label: t('drafts.new'), icon: PenLine }]} />
      {tab === 'new' ? <OutreachWriter onDraft={reload} /> : loading ? <PageSkeleton rows={2} /> : error ? <ErrorBox error={error} onRetry={reload} /> :
        !data.length ? (
          <EmptyState icon={PenLine} title={t('drafts.empty')} body={t('drafts.empty_body')}
            action={<div className="flex gap-2"><Link to="/jobs" className="font-semibold underline">{t('score.to_jobs')}</Link></div>} />
        ) : (
          <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
            <ul className="space-y-2">
              {data.map((d) => (
                <li key={d.id}>
                  <button type="button" onClick={() => setOpen(d)} aria-current={open?.id === d.id || undefined}
                    className={cx('w-full rounded-card border p-3 text-left transition', open?.id === d.id ? 'border-ink-800 bg-surface shadow-lift' : 'border-line bg-surface hover:border-ink-500/40')}>
                    <span className="flex items-center justify-between gap-2">
                      <Badge tone="ink">{t(`drafts.type_${d.draft_type}`)}</Badge>
                      {d.all_claims_supported ? <ShieldCheck className="h-4 w-4 text-tea-500" aria-label={t('drafts.all_supported')} />
                        : <ShieldAlert className="h-4 w-4 text-gamosa-500" aria-label={t('drafts.some_unsupported')} />}
                    </span>
                    <span className="mt-2 block truncate font-semibold" lang={d.lang}>{d.subject || [d.target, d.company].filter(Boolean).join(' · ') || t(`drafts.type_${d.draft_type}`)}</span>
                    <span className="text-xs text-muted">{t(`lang.${d.lang}`)} · {when(d.created_at)}</span>
                  </button>
                </li>
              ))}
            </ul>
            <div>{open ? <DraftView key={open.id} draft={open} /> : <Card><p className="text-muted">{t('drafts.pick')}</p></Card>}</div>
          </div>
        )}
    </Page>
  )
}
