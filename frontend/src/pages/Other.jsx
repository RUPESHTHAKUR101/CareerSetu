import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { num } from '../format'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import { LanguageToggle } from '../components/Shell'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Modal, Page, PageSkeleton, PageTitle, Toggle, scoreTone, useToast,
} from '../components/ui'

const when = (iso, lang) => new Date(iso).toLocaleString(lang === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium', timeStyle: 'short' })
const row = 'flex flex-wrap items-center justify-between gap-x-3 gap-y-1 py-2'

export function History() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data, error, loading, reload } = useLoad(() => api(`/history?lang=${lang}`), [lang])
  if (loading) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const items = [
    ...data.scores.map((s) => ({ at: s.created_at, icon: Target, to: `/score/${s.id}`, title: s.role, meta: <Badge tone={scoreTone(s.total)}>{s.total}</Badge>, kind: t('history.scores') })),
    ...data.roadmaps.map((r) => ({ at: r.created_at, icon: Map, to: `/roadmap/${r.id}`, title: r.role, meta: <span className="text-xs text-muted">{t('history.weeks', { n: r.weeks })} · {t(`lang.${r.lang}`)}</span>, kind: t('history.roadmaps') })),
    ...data.chats.map((c) => ({ at: c.created_at, icon: Bot, to: '/chat', title: t('history.chat_in', { lang: t(`lang.${c.lang}`) }), kind: t('history.chats') })),
    ...data.drafts.map((d) => ({ at: d.created_at, icon: PenLine, to: '/drafts', title: t(`drafts.type_${d.draft_type}`), meta: <span className="text-xs text-muted">{t(`lang.${d.lang}`)}</span>, kind: t('history.drafts') })),
    ...data.resumes.map((r) => ({ at: r.created_at, icon: FileText, to: '/confirm', title: t(r.source === 'text' ? 'history.text' : 'history.upload'), meta: r.is_current && <Badge tone="tea">{t('history.current')}</Badge>, kind: t('history.resumes') })),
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
  const { data, error, loading, reload } = useLoad(() => api(`/history?lang=${lang}`), [lang])
  const [err, setErr] = useState(null)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const consent = async (purpose, granted) => {
    setSaving(true); setSaved(false); setErr(null)
    try { await api('/consents', { method: 'POST', body: { purpose, granted } }); await refreshMe(); setSaved(true) } catch (ex) { setErr(ex) } finally { setSaving(false) }
  }
  const exportData = async () => {
    setExporting(true); setErr(null)
    try {
      const blob = new Blob([JSON.stringify(await api('/me/export'), null, 2)], { type: 'application/json' })
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: 'career-setu-data.json' })
      a.click(); URL.revokeObjectURL(a.href)
    } catch (ex) { setErr(ex) } finally { setExporting(false) }
  }
  const del = async () => {
    setDeleting(true)
    try { await api('/me', { method: 'DELETE' }); await logout(); nav('/') } catch (ex) { setErr(ex); setConfirming(false); setDeleting(false) }
  }
  const section = (title, items, render) => (
    <Card>
      <h2 className="mb-3 text-xl font-semibold">{title}</h2>
      {items.length ? <ul className="divide-y divide-line">{items.map(render)}</ul> : <p className="text-muted">{t('history.empty')}</p>}
    </Card>
  )
  return (
    <div className="space-y-5">
      <PageTitle title={t('history.title')} subtitle={user.full_name} />
      <div className="grid gap-5 md:grid-cols-2">
        {section(t('history.scores'), data.scores, (s) => (
          <li key={s.id} className={row}>
            <Link to={`/score/${s.id}`} className={linkClass}>{s.role}</Link>
            <span className="flex items-center gap-2 text-sm text-muted"><Badge tone="green">{num(s.total)}</Badge>{when(s.created_at, lang)}</span>
          </li>))}
        {section(t('history.roadmaps'), data.roadmaps, (r) => (
          <li key={r.id} className={row}>
            <Link to={`/roadmap/${r.id}`} className={linkClass}>{r.role}</Link>
            <span className="text-sm text-muted">{t('history.weeks', { n: r.weeks })} · {t(`lang.${r.lang}`)}</span>
          </li>))}
        {section(t('history.resumes'), data.resumes, (r) => (
          <li key={r.id} className={row}>
            <span>{t(r.source === 'text' ? 'history.text' : 'history.upload')} {r.is_current && <Badge tone="green">{t('history.current')}</Badge>}</span>
            <span className="text-sm text-muted">{when(r.created_at, lang)}</span>
          </li>))}
        {section(t('history.chats'), data.chats, (c) => (
          <li key={c.id} className={row}><span>{t('history.chat_in', { lang: t(`lang.${c.lang}`) })}</span>
            <span className="text-sm text-muted">{when(c.created_at, lang)}</span></li>))}
      </div>
      <Card>
        <h2 className="mb-3 text-xl font-semibold">{t('profile.title')}</h2>
        <div className="space-y-3">
          {['ai_processing', 'share_with_placement_cell'].map((p) => (
            <label key={p} className="flex cursor-pointer items-center gap-3">
              <input type="checkbox" className={checkboxClass} checked={!!user.consents?.[p]} disabled={saving} onChange={(e) => consent(p, e.target.checked)} />
              {t(p === 'ai_processing' ? 'profile.ai' : 'profile.share')}
            </label>
          ))}
          {saved && <p role="status" className="text-sm text-success">{t('profile.saved')}</p>}
          <ErrorBox error={err} />
          <div className="flex flex-wrap gap-3 pt-1">
            <Button variant="secondary" busy={exporting} onClick={exportData}>{t('profile.export')}</Button>
            <Button variant="danger" onClick={() => setConfirming(true)}>{t('profile.delete')}</Button>
          </div>
        </div>
      </Card>
      <ConfirmDialog open={confirming} title={t('profile.delete')} message={t('profile.delete_confirm')} confirmLabel={t('profile.delete')}
        busy={deleting} onConfirm={del} onCancel={() => setConfirming(false)} />
    </div>
  )
}

export function Officer() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { data, error, loading, reload } = useLoad(() => api(`/admin/cohort?lang=${lang}`), [lang])
  const drift = useLoad(() => api('/admin/drift'), [])
  const roles = useLoad(() => api('/roles'), [])
  const [f, setF] = useState({ title: '', company: '', location: '', description: '', original_url: '', role_id: '' })
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? v.target.value : v }))
  const post = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null); setMsg(null)
    try { await api('/admin/jobs', { method: 'POST', body: { ...f, role_id: f.role_id || null } }); setMsg(t('officer.posted'))
      setF({ title: '', company: '', location: '', description: '', original_url: '', role_id: '' }) }
    catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <div className="space-y-5">
      <PageTitle title={t('officer.title')} subtitle={t('officer.subtitle')} />
      {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : (<>
        <div className="grid grid-cols-2 gap-4">
          <Card><p className="text-sm text-muted">{t('officer.students')}</p><p className="text-3xl font-bold">{data.students_total}</p></Card>
          <Card><p className="text-sm text-muted">{t('officer.consented')}</p><p className="text-3xl font-bold text-accent">{data.students_consented}</p></Card>
        </div>
        <div className="grid gap-5 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-xl font-semibold">{t('officer.avg')}</h2>
            {data.roles.length ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left">
                  <thead><tr className="text-sm text-muted"><th scope="col" className="py-1 pr-3 font-semibold">{t('officer.role')}</th><th scope="col" className="pr-3 text-right font-semibold">{t('officer.count')}</th><th scope="col" className="text-right font-semibold">{t('officer.average')}</th></tr></thead>
                  <tbody>{data.roles.map((r) => <tr key={r.role_id} className="border-t border-line"><td className="py-2 pr-3">{r.role}</td><td className="pr-3 text-right">{r.students}</td><td className="text-right font-semibold tabular-nums">{num(r.average_score)}</td></tr>)}</tbody>
                </table>
              </div>
            ) : <p className="text-muted">{t('officer.none')}</p>}
          </Card>
          <Card>
            <h2 className="mb-3 text-xl font-semibold">{t('officer.gaps')}</h2>
            {data.top_gaps.length ? (
              <ol className="space-y-2">{data.top_gaps.map((g) => (
                <li key={g.skill} className="flex items-center justify-between gap-2"><span>{g.skill}</span>
                  <span className="shrink-0"><Badge tone="amber">{t('officer.gap_students', { count: g.students })}</Badge></span></li>))}</ol>
            ) : <p className="text-muted">{t('officer.none')}</p>}
          </Card>
        </div>
        {drift.data && <p className="text-sm text-muted">{t('officer.drift', { t: drift.data.assamese_calls, d: drift.data.drift_flags })}</p>}
      </>)}
      <Card>
        <h2 className="mb-3 text-xl font-semibold">{t('officer.post_title')}</h2>
        <form onSubmit={post} className="grid gap-4 md:grid-cols-2">
          <Field id="j-title" label={t('officer.job_title')} required><input id="j-title" className={inputClass} value={f.title} onChange={set('title')} required minLength={2} /></Field>
          <Field id="j-company" label={t('officer.company')} required><input id="j-company" className={inputClass} value={f.company} onChange={set('company')} required minLength={2} /></Field>
          <Field id="j-loc" label={t('officer.location')}><input id="j-loc" className={inputClass} value={f.location} onChange={set('location')} /></Field>
          <Field id="j-role" label={t('officer.role')}>
            <select id="j-role" className={inputClass} value={f.role_id} onChange={set('role_id')}>
              <option value="">{t('officer.role_none')}</option>
              {(roles.data || []).map((r) => <option key={r.id} value={r.id}>{lang === 'as' ? r.title_as : r.title_en}</option>)}
            </select>
          </Field>
          <div className="md:col-span-2"><Field id="j-desc" label={t('officer.description')} required>
            <AssameseInput id="j-desc" multiline rows={5} value={f.description} onChange={set('description')} translitDefault={false} /></Field></div>
          <div className="md:col-span-2"><Field id="j-url" label={t('officer.url')} required><input id="j-url" type="url" className={inputClass} value={f.original_url} onChange={set('original_url')} required /></Field></div>
          <div className="space-y-3 md:col-span-2">
            <ErrorBox error={err} />{msg && <Notice tone="success">{msg}</Notice>}
            <Button type="submit" busy={busy}>{t('officer.post')}</Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
