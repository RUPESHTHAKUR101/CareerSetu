import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  CheckCircle2, ChevronDown, Compass, FileCheck2, FileText, Info, Layers, PenLine, Plus, Search, ShieldAlert, Upload, X,
} from 'lucide-react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import AssameseInput from '../components/AssameseInput'
import FileDrop from '../components/FileDrop'
import { resumeName } from '../format'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Notice, Page, PageSkeleton, PageTitle, Stepper, Tabs,
  WorkingPanel, cx, listItem, useToast,
} from '../components/ui'

const LAST_RESULT = 'cs_last_result'
export const remember = (v) => { try { sessionStorage.setItem(LAST_RESULT, JSON.stringify(v)) } catch { /* ignore */ } }
export const recall = () => { try { return JSON.parse(sessionStorage.getItem(LAST_RESULT) || 'null') } catch { return null } }

// Old entry point: everything now starts from the dashboard.
export function Start() {
  return <Navigate to="/dashboard" replace />
}

function FlowSteps({ current }) {
  const { t } = useTranslation()
  return (
    <div className="mb-6 rounded-card border border-line bg-surface px-4 py-3">
      <Stepper current={current} steps={[t('flow.step_profile'), t('flow.step_resume'), t('flow.step_skills'), t('flow.step_role')]} />
    </div>
  )
}

export function Onboarding() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const [mode, setMode] = useState('text')
  const [file, setFile] = useState(null)
  const [text, setText] = useState('')
  const [label, setLabel] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const toast = useToast()
  const { data: lib } = useLoad(() => api('/resumes').catch(() => null), [])
  const submit = async () => {
    setBusy(true); setErr(null)
    try {
      let res
      if (mode === 'upload') {
        const form = new FormData()
        form.append('file', file)
        if (label.trim()) form.append('label', label.trim())
        res = await api('/resumes', { method: 'POST', form })
      } else {
        res = await api('/profile/from-text', { method: 'POST', body: { text, lang: i18n.language, label: label.trim() || undefined } })
      }
      remember(res)
      if (res.duplicate) toast(t('resumes.duplicate'))
      nav(`/confirm?resume=${res.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const count = lib?.items?.length || 0
  const steps = mode === 'upload'
    ? [t('onboarding.st_upload'), t('onboarding.st_text_layer'), t('onboarding.st_hidden'), t('onboarding.st_skills')]
    : [t('onboarding.st_language'), t('onboarding.st_read'), t('onboarding.st_skills')]
  return (
    <Page className="mx-auto max-w-3xl">
      <FlowSteps current={1} />
      <PageTitle title={t('onboarding.title')} subtitle={t('onboarding.subtitle')}
        actions={count > 0 && <Button as={Link} to="/resumes" variant="secondary" icon={Layers}>{t('resumes.manage')} · {count}</Button>} />
      <Tabs label={t('onboarding.title')} value={mode} onChange={setMode} className="mb-4"
        tabs={[{ id: 'text', label: t('onboarding.text_title'), icon: PenLine }, { id: 'upload', label: t('onboarding.upload_title'), icon: Upload }]} />
      <Card>
        {mode === 'upload' ? (
          <div className="space-y-4">
            <p className="text-muted">{t('onboarding.upload_body')}</p>
            <FileDrop id="resume" file={file} onFile={setFile} />
            <Notice tone="ink" icon={ShieldAlert}>{t('onboarding.upload_privacy')}</Notice>
          </div>
        ) : (
          <div className="space-y-3">
            <Field id="about" label={t('onboarding.text_title')} hint={t('onboarding.text_body')}>
              <AssameseInput id="about" multiline rows={6} value={text} onChange={setText} placeholder={t('onboarding.text_placeholder')} describedBy="about-hint" />
            </Field>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-muted">{t('onboarding.examples')}:</span>
              {['ex_as', 'ex_en', 'ex_rom'].map((k) => (
                <button key={k} type="button" onClick={() => setText(t(`onboarding.${k}`))}
                  className="min-h-[36px] rounded-full border border-line bg-surface px-3 font-medium text-ink-800 hover:bg-ink-50">
                  {t(`onboarding.${k}_label`)}
                </button>
              ))}
            </div>
          </div>
        )}
        <Field id="resume-name" className="mt-5" label={t('resumes.name_label')} hint={t('resumes.name_hint')}>
          <Input id="resume-name" value={label} maxLength={80} onChange={(e) => setLabel(e.target.value)}
            placeholder={t('resumes.name_placeholder')} aria-describedby="resume-name-hint" />
        </Field>
        <div className="mt-6 space-y-3">
          <ErrorBox error={err} />
          {err?.code === 'resume_limit' && <Button as={Link} to="/resumes" variant="secondary" icon={Layers}>{t('resumes.manage')}</Button>}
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
          <span className="min-w-0 flex-1">
            <span className={cx('block font-semibold leading-snug', removed && 'line-through')}>{s.name_en}</span>
            {lang === 'as' && s.name_as && <span lang="as" className="block truncate text-sm text-muted" title={s.name_as}>{s.name_as}</span>}
          </span>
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
          <p className="mt-0.5">{s.evidence_line ? `“${s.evidence_line}”` : manual ? t('confirm.added_by_you') : t('confirm.no_evidence')}</p>
        </div>
      )}
    </li>
  )
}

export function ConfirmSkills() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const { refreshMe } = useAuth()
  const [params] = useSearchParams()
  const rid = params.get('resume')
  const recalled = recall()
  const { data, error, loading, reload } = useLoad(() => api(rid ? `/resumes/${rid}` : '/resumes/current'), [rid])
  // the onboarding result (warnings, converted text) belongs to one resume only
  const last = recalled && data && recalled.id === data.id ? recalled : null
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
  if (error?.code === 'no_resume' || (rid && error?.code === 'not_found')) return <Navigate to={rid ? '/resumes' : '/onboarding'} replace />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const lang = i18n.language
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
      nav(`/role?resume=${data.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const warnings = last?.warnings || []
  const qa = data.quality || {}
  const kept = data.skills.length - removed.size + added.length
  return (
    <Page className="mx-auto max-w-4xl">
      <FlowSteps current={2} />
      <PageTitle title={t('confirm.title')} subtitle={t('confirm.subtitle')}
        actions={<Button as={Link} to="/resumes" variant="secondary" icon={Layers}>{t('resumes.switch')}</Button>} />
      <div className="mb-4 space-y-2">
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <FileText className="h-4 w-4 text-muted" aria-hidden="true" />
          <span className="font-semibold">{t('resumes.viewing', { name: resumeName(data, t) })}</span>
          {data.is_current && <Badge tone="tea" className="text-xs">{t('resumes.active')}</Badge>}
        </p>
        {!data.is_current && <Notice tone="ink" icon={Info}>{t('resumes.not_active_note')}</Notice>}
        {warnings.map((w) => <Notice key={w.code} icon={ShieldAlert}>{lang === 'as' ? w.message_as : w.message_en}</Notice>)}
        {data.source !== 'text' && (
          <div className="flex flex-wrap gap-2 text-sm">
            <Badge tone={qa.text_layer_ok ? 'tea' : 'gamosa'} icon={FileCheck2}>{t(qa.text_layer_ok ? 'confirm.q_text_ok' : 'confirm.q_text_bad')}</Badge>
            {qa.hidden_text_removed && <Badge tone="muga" icon={ShieldAlert}>{t('confirm.warning_hidden')}</Badge>}
            {qa.sections?.length > 0 && <Badge tone="ink" icon={FileText}>{t('confirm.q_sections', { count: qa.sections.length, n: qa.sections.length })}</Badge>}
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
          </Card>
        </div>
      </div>
      <div className="sticky bottom-[72px] z-10 mt-6 space-y-3 rounded-card border border-line bg-surface/95 p-3 shadow-lift backdrop-blur lg:bottom-4">
        <ErrorBox error={err} />
        <Button busy={busy} size="lg" className="w-full" onClick={save}>{t('confirm.confirm')}</Button>
      </div>
    </Page>
  )
}

export function PickRole() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const { user, refreshMe } = useAuth()
  const [params] = useSearchParams()
  const resumeId = params.get('resume')
  const [q, setQ] = useState('')
  const [fam, setFam] = useState('all')
  const [debounced, setDebounced] = useState('')
  useEffect(() => { const id = setTimeout(() => setDebounced(q), 250); return () => clearTimeout(id) }, [q])
  const { data, error, loading, reload } = useLoad(() => api(`/roles${debounced.trim() ? `?q=${encodeURIComponent(debounced.trim())}` : ''}`), [debounced])
  const [selected, setSelected] = useState(user?.profile?.target_role_ids?.[0] || null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const roles = useMemo(() => data || [], [data])
  const families = useMemo(() => ['all', ...new Set(roles.map((r) => r.role_family))], [roles])
  const shown = roles.filter((r) => fam === 'all' || r.role_family === fam)
  const lang = i18n.language
  const go = async () => {
    setBusy(true); setErr(null)
    try {
      await api('/me', { method: 'PATCH', body: { target_role_ids: [selected] } })
      refreshMe().catch(() => {})
      const s = await api('/scores', { method: 'POST', body: { role_id: selected, lang, resume_id: resumeId || undefined } })
      nav(`/score/${s.id}`)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <Page className="mx-auto max-w-5xl">
      <FlowSteps current={3} />
      <PageTitle title={t('role.title')} subtitle={t('role.subtitle')}
        actions={<Button as={Link} to="/explore" variant="secondary" icon={Compass}>{t('role.not_sure')}</Button>} />
      <div className="grid gap-3 md:grid-cols-[1fr_auto] md:items-end">
        <Field id="role-q" label={t('role.search')}>
          <AssameseInput id="role-q" value={q} onChange={setQ} translitDefault={false} />
        </Field>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label={t('role.filter')}>
        {families.map((f) => (
          <button key={f} type="button" aria-pressed={fam === f} onClick={() => setFam(f)}
            className={cx('min-h-[36px] rounded-full border px-3 text-sm font-medium', fam === f ? 'border-ink-800 bg-ink-800 text-white' : 'border-line bg-surface text-ink-800 hover:bg-ink-50')}>
            {f === 'all' ? t('role.all') : t(`role.families.${f}`)}
          </button>
        ))}
      </div>
      <div className="mt-4">
        {loading ? <PageSkeleton rows={1} /> : error ? <ErrorBox error={error} onRetry={reload} /> : !shown.length ? <EmptyState title={t('role.none')} /> : (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup" aria-label={t('role.title')}>
            {shown.map((r, i) => (
              <motion.li key={r.id} variants={listItem} initial="hidden" animate="show" custom={i}>
                <button type="button" role="radio" aria-checked={selected === r.id} onClick={() => setSelected(r.id)}
                  className={cx('flex h-full w-full flex-col rounded-card border bg-surface p-4 text-left shadow-card transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-muga-500',
                    selected === r.id ? 'border-ink-800 ring-2 ring-ink-800' : 'border-line hover:border-ink-500/40')}>
                  <span className="flex items-start justify-between gap-2">
                    <span className="text-lg font-semibold">{lang === 'as' ? r.title_as : r.title_en}</span>
                    {selected === r.id && <CheckCircle2 className="h-5 w-5 shrink-0 text-tea-500" aria-hidden="true" />}
                  </span>
                  <span className="mt-0.5 block text-sm text-muted">{lang === 'as' ? r.title_en : r.title_as}</span>
                  <span className="mt-2"><Badge tone="ink">{t(`role.families.${r.role_family}`)}</Badge></span>
                  {selected === r.id && (r.notes_en || r.notes_as) && (
                    <span className="mt-2 block text-sm">{lang === 'as' ? r.notes_as : r.notes_en}</span>
                  )}
                </button>
              </motion.li>
            ))}
          </ul>
        )}
      </div>
      <div className="sticky bottom-[72px] z-10 mt-6 space-y-3 rounded-card border border-line bg-surface/95 p-3 shadow-lift backdrop-blur lg:bottom-4">
        <ErrorBox error={err} />
        {busy && <WorkingPanel title={t('role.scoring')} steps={[t('role.st_match'), t('role.st_rubric'), t('role.st_total'), t('role.st_explain')]} />}
        <Button busy={busy} disabled={!selected} size="lg" className="w-full" onClick={go}>{t('role.score_me')}</Button>
      </div>
    </Page>
  )
}

