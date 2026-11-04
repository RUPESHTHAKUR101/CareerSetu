import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  CheckCircle2, ChevronDown, Compass, FileCheck2, FileText, PenLine, Plus, Search, ShieldAlert, Upload, X,
} from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import FileDrop from '../components/FileDrop'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Notice, Page, PageSkeleton, PageTitle, Stepper, Tabs,
  WorkingPanel, cx, listItem,
} from '../components/ui'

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
  const steps = mode === 'upload'
    ? [t('onboarding.st_upload'), t('onboarding.st_text_layer'), t('onboarding.st_hidden'), t('onboarding.st_skills')]
    : [t('onboarding.st_language'), t('onboarding.st_read'), t('onboarding.st_skills')]
  return (
    <Page className="mx-auto max-w-3xl">
      <FlowSteps current={1} />
      <PageTitle title={t('onboarding.title')} subtitle={t('onboarding.subtitle')} />
      <Tabs label={t('onboarding.title')} value={mode} onChange={setMode} className="mb-4"
        tabs={[{ id: 'text', label: t('onboarding.text_title'), icon: PenLine }, { id: 'upload', label: t('onboarding.upload_title'), icon: Upload }]} />
      <Card>
        <div id="onboarding-panel" role="tabpanel" aria-labelledby={`tab-${mode}`}>
          {mode === 'upload' ? (
            <div className="space-y-3">
              <p className="text-muted">{t('onboarding.upload_body')}</p>
              <FileDrop id="resume" file={file} onFile={setFile} />
            </div>
          </div>
        )}
        <div className="mt-6 space-y-3">
          <ErrorBox error={err} />
          {busy && <WorkingPanel title={t('onboarding.processing')} steps={steps} />}
          <Button busy={busy} size="lg" className="w-full" disabled={mode === 'upload' ? !file : text.trim().length < 5} onClick={submit}>
            {mode === 'upload' ? t('file.upload') : t('onboarding.continue')}
          </Button>
        </div>
      </Card>
    </Page>
  )
}

function SkillChip({ s, removed, onToggle, lang, manual }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const conf = manual ? 'manual' : s.evidence_line ? 'high' : 'medium'
  return (
    <li className={cx('rounded-card border bg-surface transition', removed ? 'border-dashed border-line opacity-60' : 'border-line')}>
      <div className="flex items-center gap-2 p-2.5 pl-3">
        <span className={cx('h-2 w-2 shrink-0 rounded-full', conf === 'high' ? 'bg-tea-500' : conf === 'medium' ? 'bg-muga-500' : 'bg-ink-500')}
          title={t(`confirm.conf_${conf}`)} aria-hidden="true" />
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
          className="flex min-w-0 flex-1 items-center gap-1.5 text-left">
          <span className={cx('font-semibold', removed && 'line-through')}>{s.name_en}</span>
          {lang === 'as' && s.name_as && <span lang="as" className="truncate text-sm text-muted">· {s.name_as}</span>}
          <ChevronDown className={cx('ml-auto h-4 w-4 shrink-0 text-muted transition-transform', open && 'rotate-180')} aria-hidden="true" />
        </button>
        <button type="button" onClick={onToggle} aria-label={`${removed ? t('confirm.undo') : t('confirm.remove')}: ${s.name_en}`}
          className="inline-flex h-9 min-w-[36px] items-center justify-center rounded-lg px-2 text-sm font-medium text-muted hover:bg-ink-50 hover:text-ink-900">
          {removed ? t('confirm.undo') : <X className="h-4 w-4" aria-hidden="true" />}
        </button>
      </div>
      {open && (
        <div className="border-t border-line px-3 py-2 text-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{t('confirm.evidence')} · {t(`confirm.conf_${conf}`)}</p>
          <p className="mt-0.5">{s.evidence_line ? `"${s.evidence_line}"` : manual ? t('confirm.added_by_you') : t('confirm.no_evidence')}</p>
        </div>
      )}
    </li>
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
  const groups = useMemo(() => {
    const g = {}
    for (const s of data?.skills || []) (g[s.category || 'other'] ||= []).push(s)
    return Object.entries(g).sort((a, b) => b[1].length - a[1].length)
  }, [data])
  if (loading) return <PageSkeleton />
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
    <Page className="mx-auto max-w-4xl">
      <FlowSteps current={2} />
      <PageTitle title={t('confirm.title')} subtitle={t('confirm.subtitle')} />
      <div className="mb-4 space-y-2">
        {warnings.map((w) => <Notice key={w.code} icon={ShieldAlert}>{lang === 'as' ? w.message_as : w.message_en}</Notice>)}
        {data.source !== 'text' && (
          <div className="flex flex-wrap gap-2 text-sm">
            <Badge tone={qa.text_layer_ok ? 'tea' : 'gamosa'} icon={FileCheck2}>{t(qa.text_layer_ok ? 'confirm.q_text_ok' : 'confirm.q_text_bad')}</Badge>
            {qa.hidden_text_removed && <Badge tone="muga" icon={ShieldAlert}>{t('confirm.warning_hidden')}</Badge>}
            {qa.sections?.length > 0 && <Badge tone="ink" icon={FileText}>{t('confirm.q_sections', { n: qa.sections.length })}</Badge>}
          </div>
        )}
        {last?.converted_text && (
          <Card><p className="text-sm text-muted">{t('confirm.converted')}</p><p lang="as" className="mt-1 text-lg">{last.converted_text}</p></Card>
        )}
      </div>
      <div className="grid gap-5 lg:grid-cols-[1fr_300px]">
        <Card title={t('confirm.found', { count: kept })}>
          {!data.skills.length && !added.length && <EmptyState icon={Search} title={t('confirm.none')} />}
          <div className="space-y-5">
            {groups.map(([cat, list]) => (
              <section key={cat}>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">{t(`categories.${cat}`, { defaultValue: cat })}</h3>
                <ul className="grid gap-2 sm:grid-cols-2">
                  {list.map((s) => <SkillChip key={s.skill_id} s={s} lang={lang} removed={removed.has(s.skill_id)} onToggle={() => toggle(s.skill_id)} />)}
                </ul>
              </section>
            ))}
            {added.length > 0 && (
              <section>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">{t('confirm.added')}</h3>
                <ul className="grid gap-2 sm:grid-cols-2">
                  {added.map((s) => <SkillChip key={s.skill_id} s={s} lang={lang} manual onToggle={() => setAdded((a) => a.filter((x) => x.skill_id !== s.skill_id))} />)}
                </ul>
              </section>
            )}
          </div>
        </Card>
        <div className="space-y-4">
          <Card title={t('confirm.add_label')}>
            <Field id="add-skill" label={t('confirm.add_search')}>
              <AssameseInput id="add-skill" value={q} onChange={setQ} placeholder={t('confirm.add_placeholder')} translitDefault={false} />
            </Field>
            {hits.length > 0 && (
              <ul className="mt-3 space-y-1.5" aria-live="polite">
                {hits.map((h) => (
                  <li key={h.skill_id}>
                    <button type="button" className="flex min-h-[40px] w-full items-center gap-2 rounded-ctl border border-line px-3 text-left hover:bg-ink-50"
                      onClick={() => { if (!added.some((a) => a.skill_id === h.skill_id) && !data.skills.some((s) => s.skill_id === h.skill_id)) setAdded((a) => [...a, h]); setQ('') }}>
                      <Plus className="h-4 w-4 text-tea-500" aria-hidden="true" />
                      <span className="font-medium">{h.name_en}</span>{lang === 'as' && h.name_as && <span lang="as" className="text-sm text-muted">{h.name_as}</span>}
                      <span className="sr-only">{t('confirm.add')}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card>
            <p className="mb-2 text-sm font-semibold">{t('confirm.legend')}</p>
            <ul className="space-y-1 text-sm text-muted">
              {[['bg-tea-500', 'high'], ['bg-muga-500', 'medium'], ['bg-ink-500', 'manual']].map(([c, k]) => (
                <li key={k} className="flex items-center gap-2"><span className={cx('h-2 w-2 rounded-full', c)} />{t(`confirm.conf_${k}`)}</li>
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
      const s = await api('/scores', { method: 'POST', body: { role_id: selected, lang } })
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
        {busy && <BusyNote>{t('role.scoring')}</BusyNote>}
        <Button busy={busy} disabled={!selected} className="w-full" onClick={go}>{t('role.score_me')}</Button>
      </div>
    </div>
  )
}

export { inputClass }
