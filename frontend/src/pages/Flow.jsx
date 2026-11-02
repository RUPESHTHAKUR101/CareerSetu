import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import FileDrop from '../components/FileDrop'
import { Badge, Button, Card, ErrorBox, Field, inputClass, Loading, PageTitle } from '../components/ui'

const LAST_RESULT = 'cs_last_result'
export const remember = (v) => { try { sessionStorage.setItem(LAST_RESULT, JSON.stringify(v)) } catch { /* ignore */ } }
export const recall = () => { try { return JSON.parse(sessionStorage.getItem(LAST_RESULT) || 'null') } catch { return null } }

// Decides where a returning student continues: onboarding, latest score, or role pick.
export function Start() {
  const { data, error, loading } = useLoad(() => api('/history'), [])
  if (loading) return <Loading />
  if (error || !data) return <Navigate to="/onboarding" replace />
  if (!data.resumes.length) return <Navigate to="/onboarding" replace />
  if (data.scores.length) return <Navigate to={`/score/${data.scores[0].id}`} replace />
  return <Navigate to="/confirm" replace />
}

export function Onboarding() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const [mode, setMode] = useState('text')
  const [file, setFile] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const submit = async () => {
    setBusy(true); setErr(null)
    try {
      let res
      if (mode === 'upload') {
        const form = new FormData()
        form.append('file', file)
        res = await api('/resumes', { method: 'POST', form })
      } else {
        res = await api('/profile/from-text', { method: 'POST', body: { text, lang: i18n.language } })
      }
      remember(res)
      nav('/confirm')
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const tab = (m, label) => (
    <button type="button" role="tab" aria-selected={mode === m} onClick={() => setMode(m)}
      className={`flex-1 rounded-xl px-3 py-2.5 font-semibold ${mode === m ? 'bg-brand-700 text-white' : 'bg-white text-brand-800 ring-1 ring-slate-200'}`}>
      {label}
    </button>
  )
  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle title={t('onboarding.title')} subtitle={t('onboarding.subtitle')} />
      <div role="tablist" className="mb-4 flex gap-2">{tab('text', t('onboarding.text_title'))}{tab('upload', t('onboarding.upload_title'))}</div>
      <Card>
        {mode === 'upload' ? (
          <div className="space-y-3">
            <p className="text-slate-700">{t('onboarding.upload_body')}</p>
            <FileDrop id="resume" file={file} onFile={setFile} />
          </div>
        ) : (
          <div className="space-y-3">
            <Field id="about" label={t('onboarding.text_title')} hint={t('onboarding.text_body')}>
              <AssameseInput id="about" multiline rows={6} value={text} onChange={setText} placeholder={t('onboarding.text_placeholder')} describedBy="about-hint" />
            </Field>
            <button type="button" className="text-sm font-medium text-brand-800 underline" onClick={() => setText(t('onboarding.text_placeholder').replace(/^[^:：]+[:：]\s*/, ''))}>
              {t('onboarding.examples')}
            </button>
          </div>
        )}
        <div className="mt-5 space-y-3">
          <ErrorBox error={err} />
          {busy && <p role="status" className="text-brand-800">{t('onboarding.processing')}</p>}
          <Button busy={busy} className="w-full" disabled={mode === 'upload' ? !file : text.trim().length < 5} onClick={submit}>
            {mode === 'upload' ? t('file.upload') : t('onboarding.continue')}
          </Button>
        </div>
      </Card>
    </div>
  )
}

export function ConfirmSkills() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const { refreshMe } = useAuth()
  const last = recall()
  const { data, error, loading, reload } = useLoad(() => api('/resumes/current'), [])
  const [removed, setRemoved] = useState(new Set())
  const [added, setAdded] = useState([])
  const [q, setQ] = useState('')
  const [hits, setHits] = useState([])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  useEffect(() => {
    if (q.trim().length < 2) { setHits([]); return undefined }
    const id = setTimeout(() => api(`/skills/search?q=${encodeURIComponent(q.trim())}`).then(setHits).catch(() => setHits([])), 250)
    return () => clearTimeout(id)
  }, [q])
  if (loading) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  // English skill name first (as students write it), Assamese spelling as a hint in the Assamese UI.
  const name = (s) => (i18n.language === 'as' && s.name_as ? `${s.name_en} · ${s.name_as}` : s.name_en)
  const toggle = (id) => setRemoved((r) => { const n = new Set(r); n.has(id) ? n.delete(id) : n.add(id); return n })
  const save = async () => {
    setBusy(true); setErr(null)
    try {
      const keep = data.skills.filter((s) => !removed.has(s.skill_id)).map((s) => ({ skill_id: s.skill_id, confirmed: true }))
      await api(`/resumes/${data.id}/skills`, { method: 'PATCH', body: {
        skills: [...keep, ...added.map((s) => ({ skill_id: s.skill_id, confirmed: true, evidence_line: null }))], remove: [...removed] } })
      if (last?.profile?.target_role_id) {
        await api('/me', { method: 'PATCH', body: { target_role_ids: [last.profile.target_role_id] } })
        await refreshMe()
      }
      nav('/role')
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const warnings = last?.warnings || []
  return (
    <div className="mx-auto max-w-3xl">
      <PageTitle title={t('confirm.title')} subtitle={t('confirm.subtitle')} />
      {warnings.map((w) => <p key={w.code} className="mb-3 rounded-xl bg-accent-100 p-3 text-accent-700" role="status">{i18n.language === 'as' ? w.message_as : w.message_en}</p>)}
      {last?.converted_text && (
        <Card className="mb-4"><p className="text-sm text-slate-600">{t('confirm.converted')}</p><p lang="as" className="mt-1 font-as text-lg">{last.converted_text}</p></Card>
      )}
      <Card>
        {!data.skills.length && !added.length && <p className="text-slate-700">{t('confirm.none')}</p>}
        <ul className="divide-y divide-slate-100">
          {data.skills.map((s) => (
            <li key={s.skill_id} className={`flex flex-col gap-1 py-3 sm:flex-row sm:items-start sm:justify-between ${removed.has(s.skill_id) ? 'opacity-50' : ''}`}>
              <div>
                <p className="font-semibold text-slate-900">{name(s)}</p>
                <p className="text-sm text-slate-600">
                  <span className="font-medium">{t('confirm.evidence')}: </span>
                  {s.evidence_line ? `“${s.evidence_line}”` : t('confirm.no_evidence')}
                </p>
              </div>
              <Button variant="ghost" className="self-start" onClick={() => toggle(s.skill_id)}>
                {removed.has(s.skill_id) ? t('confirm.undo') : t('confirm.remove')}
              </Button>
            </li>
          ))}
          {added.map((s) => (
            <li key={s.skill_id} className="flex items-center justify-between py-3">
              <span className="font-semibold">{name(s)} <Badge tone="green">+</Badge></span>
              <Button variant="ghost" onClick={() => setAdded((a) => a.filter((x) => x.skill_id !== s.skill_id))}>{t('confirm.remove')}</Button>
            </li>
          ))}
        </ul>
        <div className="mt-4 space-y-2">
          <Field id="add-skill" label={t('confirm.add_label')}>
            <AssameseInput id="add-skill" value={q} onChange={setQ} placeholder={t('confirm.add_placeholder')} translitDefault={false} />
          </Field>
          {hits.length > 0 && (
            <ul className="flex flex-wrap gap-2" aria-live="polite">
              {hits.map((h) => (
                <li key={h.skill_id}>
                  <button type="button" className="rounded-full bg-brand-50 px-3 py-1.5 text-brand-900 ring-1 ring-brand-200 hover:bg-brand-100"
                    onClick={() => { if (!added.some((a) => a.skill_id === h.skill_id) && !data.skills.some((s) => s.skill_id === h.skill_id)) setAdded((a) => [...a, h]); setQ('') }}>
                    {t('confirm.add')}: {name(h)}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="mt-6 space-y-3">
          <ErrorBox error={err} />
          <Button busy={busy} className="w-full" onClick={save}>{t('confirm.confirm')}</Button>
        </div>
      </Card>
    </div>
  )
}

export function PickRole() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const { user, refreshMe } = useAuth()
  const [q, setQ] = useState('')
  const [debounced, setDebounced] = useState('')
  useEffect(() => { const id = setTimeout(() => setDebounced(q), 250); return () => clearTimeout(id) }, [q])
  const { data, error, loading, reload } = useLoad(() => api(`/roles${debounced.trim() ? `?q=${encodeURIComponent(debounced.trim())}` : ''}`), [debounced])
  const [selected, setSelected] = useState(user?.profile?.target_role_ids?.[0] || null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const roles = useMemo(() => data || [], [data])
  const go = async () => {
    setBusy(true); setErr(null)
    try {
      await api('/me', { method: 'PATCH', body: { target_role_ids: [selected] } })
      refreshMe().catch(() => {})
      const s = await api('/scores', { method: 'POST', body: { role_id: selected, lang: i18n.language } })
      nav(`/score/${s.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <div className="mx-auto max-w-4xl">
      <PageTitle title={t('role.title')} subtitle={t('role.subtitle')} />
      <Field id="role-q" label={t('role.search')}>
        <AssameseInput id="role-q" value={q} onChange={setQ} translitDefault={false} />
      </Field>
      <div className="mt-4">
        {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : (
          <ul className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label={t('role.title')}>
            {roles.map((r) => (
              <li key={r.id}>
                <button type="button" role="radio" aria-checked={selected === r.id} onClick={() => setSelected(r.id)}
                  className={`h-full w-full rounded-2xl bg-white p-4 text-left shadow-sm ring-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-500 ${selected === r.id ? 'ring-brand-700' : 'ring-slate-200 hover:ring-brand-300'}`}>
                  <span className="block text-lg font-semibold text-slate-900">{i18n.language === 'as' ? r.title_as : r.title_en}</span>
                  <span className="mt-1 block text-sm text-slate-500">{i18n.language === 'as' ? r.title_en : r.title_as}</span>
                  <span className="mt-2 inline-block"><Badge tone="green">{t(`role.families.${r.role_family}`)}</Badge></span>
                  {selected === r.id && (r.notes_en || r.notes_as) && (
                    <span className="mt-2 block text-sm text-slate-700">{i18n.language === 'as' ? r.notes_as : r.notes_en}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="sticky bottom-0 mt-6 space-y-3 bg-slate-50/95 py-3">
        <ErrorBox error={err} />
        {busy && <p role="status" className="text-brand-800">{t('role.scoring')}</p>}
        <Button busy={busy} disabled={!selected} className="w-full" onClick={go}>{t('role.score_me')}</Button>
      </div>
    </div>
  )
}

export { inputClass }
