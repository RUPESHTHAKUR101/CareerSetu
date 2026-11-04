import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import FileDrop from '../components/FileDrop'
import { ScoreCalculating } from '../components/ScoreRing'
import { arrowKeys, Badge, BusyNote, Button, Card, chipClass, Empty, ErrorBox, Field, inputClass, linkClass, Loading, Notice, PageTitle } from '../components/ui'

const LAST_RESULT = 'cs_last_result'
export const remember = (v) => { try { sessionStorage.setItem(LAST_RESULT, JSON.stringify(v)) } catch { /* ignore */ } }
export const recall = () => { try { return JSON.parse(sessionStorage.getItem(LAST_RESULT) || 'null') } catch { return null } }

// Decides where a returning student continues: onboarding, latest score, or role pick.
export function Start() {
  const { data, error, loading } = useLoad(() => api('/history'), [])
  if (loading) return <Loading />
  if (error || !data) return <Navigate to="/profile" replace />
  if (!data.resumes.length) return <Navigate to="/profile" replace />
  if (data.scores.length) return <Navigate to="/dashboard" replace />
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
    <button type="button" role="tab" id={`tab-${m}`} data-mode={m} aria-selected={mode === m} aria-controls="onboarding-panel"
      tabIndex={mode === m ? 0 : -1} onClick={() => setMode(m)}
      className={`min-h-[44px] flex-1 rounded-md px-3 py-2 font-semibold transition-colors ${mode === m ? 'border border-line bg-surface text-fg shadow-card' : 'text-muted hover:text-fg'}`}>
      {label}
    </button>
  )
  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle title={t('onboarding.title')} subtitle={t('onboarding.subtitle')} />
      <div role="tablist" className="mb-4 flex gap-1 rounded-lg bg-subtle p-1" onKeyDown={(e) => arrowKeys(e, (el) => setMode(el.dataset.mode))}>
        {tab('text', t('onboarding.text_title'))}{tab('upload', t('onboarding.upload_title'))}
      </div>
      <Card>
        <div id="onboarding-panel" role="tabpanel" aria-labelledby={`tab-${mode}`}>
          {mode === 'upload' ? (
            <div className="space-y-3">
              <p className="text-muted">{t('onboarding.upload_body')}</p>
              <FileDrop id="resume" file={file} onFile={setFile} />
            </div>
          ) : (
            <div className="space-y-3">
              <Field id="about" label={t('onboarding.text_title')} hint={t('onboarding.text_body')}>
                <AssameseInput id="about" multiline rows={6} value={text} onChange={setText} placeholder={t('onboarding.text_placeholder')} describedBy="about-hint" />
              </Field>
              <button type="button" className={`py-3 text-sm ${linkClass}`} onClick={() => setText(t('onboarding.text_placeholder').replace(/^[^:：]+[:：]\s*/, ''))}>
                {t('onboarding.examples')}
              </button>
            </div>
          )}
        </div>
        <div className="mt-6 space-y-3">
          <ErrorBox error={err} />
          {busy && <BusyNote>{t('onboarding.processing')}</BusyNote>}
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
  if (error?.code === 'no_resume') return <Navigate to="/onboarding" replace />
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
      {warnings.map((w) => <Notice key={w.code} tone="warning" className="mb-3">{i18n.language === 'as' ? w.message_as : w.message_en}</Notice>)}
      {data.ai_fallback && <Notice tone="warning" className="mb-3">{t('confirm.ai_fallback')}</Notice>}
      {last?.converted_text && (
        <Card className="mb-4"><p className="text-sm text-muted">{t('confirm.converted')}</p><p lang="as" className="mt-1 font-as text-xl">{last.converted_text}</p></Card>
      )}
      <Card>
        {!data.skills.length && !added.length && <Empty>{t('confirm.none')}</Empty>}
        <ul className="divide-y divide-line">
          {data.skills.map((s) => (
            <li key={s.skill_id} className="flex flex-col gap-1 py-3 first:pt-0 sm:flex-row sm:items-start sm:justify-between">
              <div className={removed.has(s.skill_id) ? 'text-muted line-through' : ''}>
                <p className="font-semibold">{name(s)}</p>
                <p className="text-sm text-muted">
                  <span className="font-semibold">{t('confirm.evidence')}: </span>
                  {s.evidence_line ? `“${s.evidence_line}”` : t('confirm.no_evidence')}
                </p>
              </div>
              <Button variant="ghost" className="shrink-0 self-start" onClick={() => toggle(s.skill_id)}>
                {removed.has(s.skill_id) ? t('confirm.undo') : t('confirm.remove')}
              </Button>
            </li>
          ))}
          {added.map((s) => (
            <li key={s.skill_id} className="flex items-center justify-between gap-2 py-3">
              <span className="font-semibold">{name(s)} <Badge tone="green">+</Badge></span>
              <Button variant="ghost" className="shrink-0" onClick={() => setAdded((a) => a.filter((x) => x.skill_id !== s.skill_id))}>{t('confirm.remove')}</Button>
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
                  <button type="button" className={chipClass}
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
  const { data: live, reload: reloadLive } = useLoad(() => api('/roles/live').catch(() => null), [])
  const { data: fits } = useLoad(() => api(`/recommendations/roles?cached=true&limit=10&lang=${i18n.language}`).catch(() => null), [i18n.language])
  // A refresh runs on the server when the data is old: check back once while it finishes.
  useEffect(() => {
    if (!live?.refreshing) return undefined
    const id = setTimeout(reloadLive, 8000)
    return () => clearTimeout(id)
  }, [live, reloadLive])
  const roles = useMemo(() => {
    const fit = Object.fromEntries((fits?.roles || []).map((r) => [r.id, r.fit]))
    const rank = (r) => (fit[r.id] || 0) * 0.7 + Math.min(live?.roles?.[r.id]?.openings || 0, 500) * 0.06
    return [...(data || [])].sort((a, b) => rank(b) - rank(a))
  }, [data, live, fits])
  const go = async () => {
    setBusy(true); setErr(null)
    try {
      await api('/me', { method: 'PATCH', body: { target_role_ids: [selected] } })
      refreshMe().catch(() => {})
      const s = await api('/scores', { method: 'POST', body: { role_id: selected, lang: i18n.language } })
      nav(`/score/${s.id}`)
    } catch (ex) {
      if (ex.code === 'no_resume') nav('/onboarding')
      else setErr(ex)
    } finally { setBusy(false) }
  }
  // Keyboard: one Tab stop for the whole group (the selected role, or the first), arrows move between roles.
  const tabStop = roles.some((r) => r.id === selected) ? selected : roles[0]?.id
  return (
    <div className="mx-auto max-w-4xl">
      <PageTitle title={t('role.title')} subtitle={t('role.subtitle')} />
      <Field id="role-q" label={t('role.search')}>
        <AssameseInput id="role-q" value={q} onChange={setQ} translitDefault={false} />
      </Field>
      {live?.refreshed_at && (
        <p className="mt-2 text-sm text-muted">{t('role.live_note', { time: new Date(live.refreshed_at).toLocaleTimeString(i18n.language === 'as' ? 'as-IN' : 'en-IN', { hour: '2-digit', minute: '2-digit' }) })}{live.stale && ` · ${t('role.live_stale')}`}</p>
      )}
      <div className="mt-4">
        {loading ? <Loading /> : error ? <ErrorBox error={error} onRetry={reload} /> : !roles.length ? <Empty>{t('role.none')}</Empty> : (
          <ul className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label={t('role.title')} onKeyDown={(e) => arrowKeys(e, (el) => setSelected(el.dataset.role))}>
            {roles.map((r) => (
              <li key={r.id} role="none">
                <button type="button" role="radio" data-role={r.id} aria-checked={selected === r.id} tabIndex={r.id === tabStop ? 0 : -1} onClick={() => setSelected(r.id)}
                  className={`flex h-full w-full flex-col items-start rounded-xl border-2 p-4 text-left shadow-card transition-colors ${selected === r.id ? 'border-accent bg-accent-soft' : 'border-line bg-surface hover:border-line-strong'}`}>
                  <span className="flex w-full items-start justify-between gap-2">
                    <span className="block text-xl font-semibold text-fg">{i18n.language === 'as' ? r.title_as : r.title_en}</span>
                    {selected === r.id && (
                      <svg viewBox="0 0 24 24" className="h-6 w-6 shrink-0 text-accent" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 13l4 4L19 7" /></svg>
                    )}
                  </span>
                  <span className="mt-1 block text-sm text-muted">{i18n.language === 'as' ? r.title_en : r.title_as}</span>
                  <span className="mt-2 inline-block"><Badge tone="slate">{t(`role.families.${r.role_family}`)}</Badge></span>
                  {live?.roles?.[r.id] && (
                    <span className="mt-2 block text-sm text-muted">
                      <span className="font-semibold tabular-nums text-fg">{t('role.live_openings', { n: live.roles[r.id].openings })}</span>
                      {live.roles[r.id].top_locations.length > 0 && <> · {live.roles[r.id].top_locations.join(', ')}</>}
                      {live.roles[r.id].top_skills.length > 0 && <span className="block">{live.roles[r.id].top_skills.slice(0, 4).join(', ')}</span>}
                    </span>
                  )}
                  {selected === r.id && (r.notes_en || r.notes_as) && (
                    <span className="mt-2 block text-sm text-fg">{i18n.language === 'as' ? r.notes_as : r.notes_en}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="sticky bottom-0 mt-6 space-y-3 border-t border-line bg-canvas/95 py-3">
        <ErrorBox error={err} />
        {busy && <ScoreCalculating />}
        <Button busy={busy} disabled={!selected} className="w-full" onClick={go}>{t('role.score_me')}</Button>
      </div>
    </div>
  )
}

export { inputClass }
