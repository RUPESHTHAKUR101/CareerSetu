import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { Bot, Download, FileText, Map, PenLine, Target, Trash2 } from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import { LanguageToggle } from '../components/Shell'
import { fmtScore } from '../format'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Modal, Page, PageSkeleton, PageTitle, Toggle, scoreTone, useToast,
} from '../components/ui'

const when = (iso, lang) => new Date(iso).toLocaleString(lang === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium', timeStyle: 'short' })

export function History() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data, error, loading, reload } = useLoad(() => api(`/history?lang=${lang}`), [lang])
  if (loading) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const items = [
    ...data.scores.map((s) => ({ at: s.created_at, icon: Target, to: `/score/${s.id}`, title: s.role, meta: <Badge tone={scoreTone(s.total)} className="tnum">{fmtScore(s.total)}</Badge>, kind: t('history.scores') })),
    ...data.roadmaps.map((r) => ({ at: r.created_at, icon: Map, to: `/roadmap/${r.id}`, title: r.role, meta: <span className="text-xs text-muted">{t('history.weeks', { n: r.weeks })} · {t(`lang.${r.lang}`)}</span>, kind: t('history.roadmaps') })),
    ...data.chats.map((c) => ({ at: c.created_at, icon: Bot, to: '/chat', title: t('history.chat_in', { lang: t(`lang.${c.lang}`) }), kind: t('history.chats') })),
    ...data.drafts.map((d) => ({ at: d.created_at, icon: PenLine, to: '/drafts', title: t(`drafts.type_${d.draft_type}`), meta: <span className="text-xs text-muted">{t(`lang.${d.lang}`)}</span>, kind: t('history.drafts') })),
    ...data.resumes.map((r) => ({ at: r.created_at, icon: FileText, to: `/confirm?resume=${r.id}`, title: r.label || r.file_name || t(r.source === 'text' ? 'history.text' : 'history.upload'), meta: r.is_current && <Badge tone="tea">{t('history.current')}</Badge>, kind: t('history.resumes') })),
  ].sort((a, b) => b.at.localeCompare(a.at))
  return (
    <Page className="mx-auto max-w-3xl">
      <PageTitle title={t('history.title')} subtitle={t('history.subtitle')} />
      {!items.length ? <EmptyState title={t('history.empty')} action={<Button as={Link} to="/onboarding">{t('landing.cta')}</Button>} /> : (
        <ol className="relative space-y-3 border-l border-line pl-6">
          {items.map((it, i) => (
            <li key={i} className="relative">
              <span className="absolute -left-[37px] top-3 flex h-6 w-6 items-center justify-center rounded-full bg-surface text-ink-700 ring-1 ring-line" aria-hidden="true">
                <it.icon className="h-3.5 w-3.5" /></span>
              <Link to={it.to} className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-line bg-surface px-4 py-3 shadow-card hover:border-ink-500/40">
                <span className="min-w-0"><span className="block text-xs text-muted">{it.kind}</span><span className="font-semibold">{it.title}</span></span>
                <span className="flex items-center gap-3">{it.meta}<span className="text-xs text-muted">{when(it.at, lang)}</span></span>
              </Link>
            </li>
          ))}
        </ol>
      )}
    </Page>
  )
}

export function Settings() {
  const { t } = useTranslation()
  const { user, logout, refreshMe, setUser } = useAuth()
  const nav = useNavigate()
  const toast = useToast()
  const p = user.profile || {}
  const [f, setF] = useState({ full_name: user.full_name, degree: p.degree || '', branch: p.branch || '', grad_year: p.grad_year || '', location_pref: p.location_pref || '' })
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [confirmDel, setConfirmDel] = useState(false)
  const student = user.role === 'student'
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? v.target.value : v }))
  const save = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null)
    try {
      setUser(await api('/me', { method: 'PATCH', body: { ...f, grad_year: f.grad_year ? Number(f.grad_year) : null } }))
      toast(t('settings.saved'))
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const consent = async (purpose, granted) => {
    try { await api('/consents', { method: 'POST', body: { purpose, granted } }); await refreshMe(); toast(t('settings.saved')) } catch (ex) { setErr(ex) }
  }
  const exportData = async () => {
    try {
      const blob = new Blob([JSON.stringify(await api('/me/export'), null, 2)], { type: 'application/json' })
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: 'career-setu-data.json' })
      a.click(); URL.revokeObjectURL(a.href)
    } catch (ex) { setErr(ex) }
  }
  const del = async () => {
    try { await api('/me', { method: 'DELETE' }); await logout(); nav('/') } catch (ex) { setErr(ex) }
  }
  return (
    <Page className="mx-auto max-w-3xl space-y-5">
      <PageTitle title={t('settings.title')} subtitle={user.email} />
      <ErrorBox error={err} />
      <Card title={t('settings.language')}>
        <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-muted">{t('settings.language_body')}</p><LanguageToggle /></div>
      </Card>
      {student && (
        <Card title={t('settings.profile')}>
          <form onSubmit={save} className="grid gap-4 md:grid-cols-2">
            <Field id="s-name" label={t('auth.full_name')} className="md:col-span-2"><AssameseInput id="s-name" value={f.full_name} onChange={set('full_name')} /></Field>
            <Field id="s-degree" label={t('settings.degree')}><Input id="s-degree" value={f.degree} onChange={set('degree')} placeholder="B.Sc / B.Tech / BCA" /></Field>
            <Field id="s-branch" label={t('settings.branch')}><Input id="s-branch" value={f.branch} onChange={set('branch')} /></Field>
            <Field id="s-year" label={t('settings.grad_year')}><Input id="s-year" type="number" min="1990" max="2100" value={f.grad_year} onChange={set('grad_year')} /></Field>
            <Field id="s-loc" label={t('settings.location')}><Input id="s-loc" value={f.location_pref} onChange={set('location_pref')} placeholder="Guwahati" /></Field>
            <div className="md:col-span-2"><Button type="submit" busy={busy}>{t('common.save')}</Button></div>
          </form>
        </Card>
      )}
      {student && (
        <Card title={t('settings.consents')}>
          <div className="space-y-3">
            <Toggle id="c-ai" checked={!!user.consents?.ai_processing} onChange={(e) => consent('ai_processing', e.target.checked)}
              label={t('profile.ai')} description={t('settings.ai_body')} />
            <Toggle id="c-share" checked={!!user.consents?.share_with_placement_cell} onChange={(e) => consent('share_with_placement_cell', e.target.checked)}
              label={t('profile.share')} description={t('settings.share_body')} />
          </div>
        </Card>
      )}
      <Card title={t('settings.data')}>
        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" icon={Download} onClick={exportData}>{t('profile.export')}</Button>
          <Button variant="danger" icon={Trash2} onClick={() => setConfirmDel(true)}>{t('profile.delete')}</Button>
        </div>
      </Card>
      <Modal open={confirmDel} onClose={() => setConfirmDel(false)} title={t('profile.delete')}
        footer={<div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setConfirmDel(false)}>{t('common.cancel')}</Button>
          <Button variant="danger" onClick={del}>{t('profile.delete')}</Button></div>}>
        <p>{t('profile.delete_confirm')}</p>
      </Modal>
    </Page>
  )
}
