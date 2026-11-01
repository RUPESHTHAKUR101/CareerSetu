import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import { Badge, Button, Card, ErrorBox, Field, inputClass, Loading, PageTitle } from '../components/ui'

const when = (iso, lang) => new Date(iso).toLocaleString(lang === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium', timeStyle: 'short' })

export function History() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { user, logout, refreshMe } = useAuth()
  const nav = useNavigate()
  const { data, error, loading, reload } = useLoad(() => api(`/history?lang=${lang}`), [lang])
  const [err, setErr] = useState(null)
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const consent = async (purpose, granted) => {
    try { await api('/consents', { method: 'POST', body: { purpose, granted } }); await refreshMe() } catch (ex) { setErr(ex) }
  }
  const exportData = async () => {
    try {
      const blob = new Blob([JSON.stringify(await api('/me/export'), null, 2)], { type: 'application/json' })
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: 'career-setu-data.json' })
      a.click(); URL.revokeObjectURL(a.href)
    } catch (ex) { setErr(ex) }
  }
  const del = async () => {
    if (!window.confirm(t('profile.delete_confirm'))) return
    try { await api('/me', { method: 'DELETE' }); await logout(); nav('/') } catch (ex) { setErr(ex) }
  }
  const section = (title, items, render) => (
    <Card>
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {items.length ? <ul className="divide-y divide-slate-100">{items.map(render)}</ul> : <p className="text-slate-600">{t('history.empty')}</p>}
    </Card>
  )
  return (
    <div className="space-y-5">
      <PageTitle title={t('history.title')} subtitle={user.full_name} />
      <div className="grid gap-5 md:grid-cols-2">
        {section(t('history.scores'), data.scores, (s) => (
          <li key={s.id} className="flex items-center justify-between py-2">
            <Link to={`/score/${s.id}`} className="font-medium text-brand-800 underline">{s.role}</Link>
            <span className="flex items-center gap-2 text-sm text-slate-600"><Badge tone="green">{s.total}</Badge>{when(s.created_at, lang)}</span>
          </li>))}
        {section(t('history.roadmaps'), data.roadmaps, (r) => (
          <li key={r.id} className="flex items-center justify-between py-2">
            <Link to={`/roadmap/${r.id}`} className="font-medium text-brand-800 underline">{r.role}</Link>
            <span className="text-sm text-slate-600">{t('history.weeks', { n: r.weeks })} · {t(`lang.${r.lang}`)}</span>
          </li>))}
        {section(t('history.resumes'), data.resumes, (r) => (
          <li key={r.id} className="flex items-center justify-between py-2">
            <span>{t(r.source === 'text' ? 'history.text' : 'history.upload')} {r.is_current && <Badge tone="green">{t('history.current')}</Badge>}</span>
            <span className="text-sm text-slate-600">{when(r.created_at, lang)}</span>
          </li>))}
        {section(t('history.chats'), data.chats, (c) => (
          <li key={c.id} className="flex items-center justify-between py-2"><span>{t(`lang.${c.lang}`)}</span>
            <span className="text-sm text-slate-600">{when(c.created_at, lang)}</span></li>))}
      </div>
      <Card>
        <h2 className="mb-3 text-lg font-semibold">{t('profile.title')}</h2>
        <div className="space-y-3">
          {['ai_processing', 'share_with_placement_cell'].map((p) => (
            <label key={p} className="flex items-center gap-3">
              <input type="checkbox" className="h-5 w-5 accent-brand-700" checked={!!user.consents?.[p]} onChange={(e) => consent(p, e.target.checked)} />
              {t(p === 'ai_processing' ? 'profile.ai' : 'profile.share')}
            </label>
          ))}
          <ErrorBox error={err} />
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={exportData}>{t('profile.export')}</Button>
            <Button variant="danger" onClick={del}>{t('profile.delete')}</Button>
          </div>
        </div>
      </Card>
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
          <Card><p className="text-sm text-slate-600">{t('officer.students')}</p><p className="text-3xl font-bold">{data.students_total}</p></Card>
          <Card><p className="text-sm text-slate-600">{t('officer.consented')}</p><p className="text-3xl font-bold text-brand-700">{data.students_consented}</p></Card>
        </div>
        <div className="grid gap-5 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-lg font-semibold">{t('officer.avg')}</h2>
            {data.roles.length ? (
              <table className="w-full text-left">
                <thead><tr className="text-sm text-slate-600"><th className="py-1">{t('officer.role')}</th><th>{t('officer.count')}</th><th>{t('officer.average')}</th></tr></thead>
                <tbody>{data.roles.map((r) => <tr key={r.role_id} className="border-t border-slate-100"><td className="py-2">{r.role}</td><td>{r.students}</td><td className="font-semibold">{r.average_score}</td></tr>)}</tbody>
              </table>
            ) : <p className="text-slate-600">{t('officer.none')}</p>}
          </Card>
          <Card>
            <h2 className="mb-3 text-lg font-semibold">{t('officer.gaps')}</h2>
            {data.top_gaps.length ? (
              <ol className="space-y-2">{data.top_gaps.map((g) => (
                <li key={g.skill} className="flex justify-between"><span>{lang === 'as' && g.skill_as ? `${g.skill_as} (${g.skill})` : g.skill}</span>
                  <Badge tone="amber">{t('officer.gap_students', { n: g.students })}</Badge></li>))}</ol>
            ) : <p className="text-slate-600">{t('officer.none')}</p>}
          </Card>
        </div>
        {drift.data && <p className="text-sm text-slate-600">{t('officer.drift', { t: drift.data.assamese_calls, d: drift.data.drift_flags })}</p>}
      </>)}
      <Card>
        <h2 className="mb-3 text-lg font-semibold">{t('officer.post_title')}</h2>
        <form onSubmit={post} className="grid gap-4 md:grid-cols-2">
          <Field id="j-title" label={t('officer.job_title')} required><input id="j-title" className={inputClass} value={f.title} onChange={set('title')} required minLength={2} /></Field>
          <Field id="j-company" label={t('officer.company')} required><input id="j-company" className={inputClass} value={f.company} onChange={set('company')} required minLength={2} /></Field>
          <Field id="j-loc" label={t('officer.location')}><input id="j-loc" className={inputClass} value={f.location} onChange={set('location')} /></Field>
          <Field id="j-role" label={t('officer.role')}>
            <select id="j-role" className={inputClass} value={f.role_id} onChange={set('role_id')}>
              <option value="">-</option>
              {(roles.data || []).map((r) => <option key={r.id} value={r.id}>{lang === 'as' ? r.title_as : r.title_en}</option>)}
            </select>
          </Field>
          <div className="md:col-span-2"><Field id="j-desc" label={t('officer.description')} required>
            <AssameseInput id="j-desc" multiline rows={5} value={f.description} onChange={set('description')} translitDefault={false} /></Field></div>
          <div className="md:col-span-2"><Field id="j-url" label={t('officer.url')} required><input id="j-url" type="url" className={inputClass} value={f.original_url} onChange={set('original_url')} required /></Field></div>
          <div className="md:col-span-2 space-y-2">
            <ErrorBox error={err} />{msg && <p role="status" className="text-brand-800">{msg}</p>}
            <Button type="submit" busy={busy}>{t('officer.post')}</Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
