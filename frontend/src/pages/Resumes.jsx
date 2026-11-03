// Resume library: several resumes per student, one active. Jobs, the counsellor, the roadmap and the mock interview
// read the active one; any resume can be scored against any role and compared.
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  CheckCircle2, ChevronRight, EyeOff, FileCheck2, FileText, Layers, ListChecks, PenLine, Pencil, Plus, Star, Target,
  Trash2, TriangleAlert,
} from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks'
import { fmtScore, resumeName } from '../format'
import { BarList } from '../components/charts'
import {
  Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Modal, Page, PageSkeleton, PageTitle, Select, WorkingPanel, cx,
  listItem, scoreTone, useToast,
} from '../components/ui'

const TONE_TEXT = { tea: 'text-tea-700', muga: 'text-muga-700', gamosa: 'text-gamosa-700' }
const day = (iso, lang) => (iso ? new Date(iso).toLocaleDateString(lang === 'as' ? 'as-IN' : 'en-IN', { dateStyle: 'medium' }) : '')

function ScoreModal({ resume, open, onClose }) {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const lang = i18n.language
  const { data: roles } = useLoad(() => (open ? api('/roles') : Promise.resolve(null)), [open])
  const [roleId, setRoleId] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const go = async () => {
    setBusy(true); setErr(null)
    try {
      const s = await api('/scores', { method: 'POST', body: { role_id: roleId, resume_id: resume.id, lang } })
      nav(`/score/${s.id}`)
    } catch (ex) { setErr(ex); setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={t('resumes.score_title', { name: resumeName(resume, t) })}
      footer={<div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button icon={Target} busy={busy} disabled={!roleId} onClick={go}>{t('role.score_me')}</Button>
      </div>}>
      <div className="space-y-4">
        <Field id="score-role" label={t('resumes.pick_role')}>
          <Select id="score-role" value={roleId} onChange={(e) => setRoleId(e.target.value)}>
            <option value="">{t('resumes.choose')}</option>
            {(roles || []).map((r) => <option key={r.id} value={r.id}>{lang === 'as' ? r.title_as : r.title_en}</option>)}
          </Select>
        </Field>
        {busy && <WorkingPanel title={t('role.scoring')} steps={[t('role.st_match'), t('role.st_rubric'), t('role.st_total')]} />}
        <ErrorBox error={err} />
      </div>
    </Modal>
  )
}

function RenameModal({ resume, open, onClose, onSaved }) {
  const { t } = useTranslation()
  const [label, setLabel] = useState(resume?.label || '')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const save = async (e) => {
    e?.preventDefault()
    setBusy(true); setErr(null)
    try { onSaved(await api(`/resumes/${resume.id}`, { method: 'PATCH', body: { label } })) } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={t('resumes.rename')}
      footer={<div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button busy={busy} onClick={save}>{t('common.save')}</Button>
      </div>}>
      <form onSubmit={save} className="space-y-3">
        <Field id="resume-label" label={t('resumes.name_label')} hint={t('resumes.name_hint')}>
          <Input id="resume-label" value={label} maxLength={80} autoFocus onChange={(e) => setLabel(e.target.value)}
            placeholder={t('resumes.name_placeholder')} aria-describedby="resume-label-hint" />
        </Field>
        <ErrorBox error={err} />
      </form>
    </Modal>
  )
}

function DeleteModal({ resume, open, onClose, onDeleted }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const del = async () => {
    setBusy(true); setErr(null)
    try { onDeleted(await api(`/resumes/${resume.id}`, { method: 'DELETE' })) } catch (ex) { setErr(ex); setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={t('resumes.delete_title')}
      footer={<div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button variant="danger" icon={Trash2} busy={busy} onClick={del}>{t('resumes.delete')}</Button>
      </div>}>
      <div className="space-y-3">
        <p>{t('resumes.delete_body', { name: resumeName(resume, t) })}</p>
        {resume?.is_current && <p className="text-sm text-muted">{t('resumes.delete_active')}</p>}
        <ErrorBox error={err} />
      </div>
    </Modal>
  )
}

function ResumeCard({ r, i, onActivate, onScore, onRename, onDelete, busy }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const Icon = r.source === 'text' ? PenLine : FileText
  const best = r.scores.reduce((b, s) => (!b || s.total > b.total ? s : b), null)
  const meta = [
    r.source === 'text' ? t('resumes.written') : r.file_type?.toUpperCase(),
    r.page_count && r.source !== 'text' ? t('resumes.pages', { count: r.page_count }) : null,
    day(r.created_at, lang),
  ].filter(Boolean)
  return (
    <motion.li variants={listItem} initial="hidden" animate="show" custom={i}
      className={cx('flex min-w-0 flex-col rounded-card border bg-surface shadow-card transition',
        r.is_current ? 'border-tea-500/50 ring-1 ring-tea-500/30' : 'border-line hover:border-ink-500/30')}>
      <div className="flex items-start gap-3 p-4 sm:p-5">
        <span className={cx('flex h-11 w-11 shrink-0 items-center justify-center rounded-xl',
          r.is_current ? 'bg-tea-100 text-tea-700' : 'bg-ink-50 text-ink-700')} aria-hidden="true"><Icon className="h-5 w-5" /></span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="min-w-0 truncate text-lg font-semibold" title={resumeName(r, t)}>{resumeName(r, t)}</h2>
            {r.is_current && <Badge tone="tea" icon={Star}>{t('resumes.active')}</Badge>}
          </div>
          <p className="mt-0.5 break-words text-sm text-muted">
            {r.file_name && r.file_name !== r.label ? <span title={r.file_name}>{r.file_name} · </span> : null}{meta.join(' · ')}
          </p>
        </div>
        <div className="flex shrink-0 gap-0.5">
          <button type="button" onClick={onRename} aria-label={`${t('resumes.rename')}: ${resumeName(r, t)}`} title={t('resumes.rename')}
            className="inline-flex h-10 w-10 items-center justify-center rounded-ctl text-muted hover:bg-ink-50 hover:text-ink-900"><Pencil className="h-4 w-4" aria-hidden="true" /></button>
          <button type="button" onClick={onDelete} aria-label={`${t('resumes.delete')}: ${resumeName(r, t)}`} title={t('resumes.delete')}
            className="inline-flex h-10 w-10 items-center justify-center rounded-ctl text-muted hover:bg-gamosa-100 hover:text-gamosa-700"><Trash2 className="h-4 w-4" aria-hidden="true" /></button>
        </div>
      </div>

      {r.preview && <p className="line-clamp-2 break-words px-4 text-sm text-muted [overflow-wrap:anywhere] sm:px-5" lang={r.detected_lang || undefined}>{r.preview}</p>}

      <dl className="mx-4 mt-4 grid grid-cols-2 gap-2 sm:mx-5">
        <div className="rounded-ctl bg-ink-50/70 px-3 py-2">
          <dt className="text-xs text-muted">{t('resumes.skills')}</dt>
          <dd className="tnum text-xl font-semibold">{r.skill_count}</dd>
        </div>
        <div className="rounded-ctl bg-ink-50/70 px-3 py-2">
          <dt className="text-xs text-muted">{t('resumes.best_score')}</dt>
          <dd className="flex items-baseline gap-1.5">
            {best ? <><span className={cx('tnum text-xl font-semibold', TONE_TEXT[scoreTone(best.total)])}>{fmtScore(best.total)}</span>
              <span className="truncate text-xs text-muted" title={best.role}>{best.role}</span></> : <span className="text-sm text-muted">{t('resumes.not_scored')}</span>}
          </dd>
        </div>
      </dl>

      <div className="mx-4 mt-3 flex flex-wrap gap-1.5 sm:mx-5">
        {r.source !== 'text' && <Badge tone={r.text_layer_ok ? 'tea' : 'gamosa'} icon={r.text_layer_ok ? FileCheck2 : TriangleAlert} className="text-xs">
          {t(r.text_layer_ok ? 'confirm.q_text_ok' : 'confirm.q_text_bad')}</Badge>}
        {r.hidden_text_removed && <Badge tone="muga" icon={EyeOff} className="text-xs">{t('resumes.hidden_removed')}</Badge>}
        {r.sections?.length > 0 && <Badge tone="slate" icon={Layers} className="text-xs">{t('confirm.q_sections', { count: r.sections.length, n: r.sections.length })}</Badge>}
      </div>

      {r.scores.length > 0 && (
        <ul className="mx-4 mt-4 divide-y divide-line/70 rounded-ctl border border-line sm:mx-5" aria-label={t('resumes.scores_for', { name: resumeName(r, t) })}>
          {r.scores.slice(0, 3).map((s) => (
            <li key={s.score_id}>
              <Link to={`/score/${s.score_id}`} className="flex min-h-[44px] items-center gap-3 px-3 py-2 text-sm hover:bg-ink-50/70">
                <span className="min-w-0 flex-1 truncate">{s.role}</span>
                <Badge tone={scoreTone(s.total)} className="tnum">{fmtScore(s.total)}</Badge>
                <ChevronRight className="h-4 w-4 text-muted" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-auto flex flex-wrap gap-2 p-4 pt-4 sm:p-5">
        {!r.is_current && <Button size="sm" icon={CheckCircle2} busy={busy} onClick={onActivate}>{t('resumes.make_active')}</Button>}
        <Button size="sm" variant="secondary" icon={Target} onClick={onScore}>{t('resumes.score')}</Button>
        <Button size="sm" variant="ghost" icon={ListChecks} as={Link} to={`/confirm?resume=${r.id}`}>{t('resumes.review_skills')}</Button>
      </div>
    </motion.li>
  )
}

function Compare({ items }) {
  const { t } = useTranslation()
  // roles that at least two resumes were scored for
  const roles = useMemo(() => {
    const by = {}
    for (const r of items) for (const s of r.scores) (by[s.role_id] ||= { role: s.role, rows: [] }).rows.push({ r, s })
    return Object.entries(by).filter(([, v]) => v.rows.length > 1).map(([id, v]) => ({ id, ...v }))
  }, [items])
  const [pick, setPick] = useState('')
  if (!roles.length) return null
  const sel = roles.find((x) => x.id === pick) || roles[0]
  const rows = [...sel.rows].sort((a, b) => b.s.total - a.s.total)
  return (
    <Card title={t('resumes.compare')} action={roles.length > 1 && (
      <div className="w-40 shrink-0 sm:w-64"><Select aria-label={t('resumes.pick_role')} value={sel.id} onChange={(e) => setPick(e.target.value)}>
        {roles.map((x) => <option key={x.id} value={x.id}>{x.role}</option>)}</Select></div>)}>
      <p className="mb-4 text-sm text-muted">{t('resumes.compare_body', { role: sel.role })}</p>
      <BarList label={t('resumes.compare')} items={rows.map(({ r, s }, i) => ({
        key: s.score_id, value: s.total, tone: i === 0 ? 'tea' : 'ink',
        label: <span className="flex items-center gap-2">{resumeName(r, t)}{i === 0 && <Badge tone="tea" className="text-xs">{t('resumes.best')}</Badge>}</span>,
      }))} valueFmt={(v) => fmtScore(v)} />
    </Card>
  )
}

export function Resumes() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const toast = useToast()
  const { data, error, loading, reload, setData } = useLoad(() => api(`/resumes?lang=${lang}`), [lang])
  const [scoreFor, setScoreFor] = useState(null)
  const [renameFor, setRenameFor] = useState(null)
  const [deleteFor, setDeleteFor] = useState(null)
  const [activating, setActivating] = useState(null)
  const [err, setErr] = useState(null)
  if (loading && !data) return <PageSkeleton />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  const items = data.items
  const full = items.length >= data.limit
  const activate = async (r) => {
    setActivating(r.id); setErr(null)
    try {
      await api(`/resumes/${r.id}/activate`, { method: 'POST' })
      setData({ ...data, items: items.map((x) => ({ ...x, is_current: x.id === r.id })).sort((a, b) => b.is_current - a.is_current) })
      toast(t('resumes.activated', { name: resumeName(r, t) }))
    } catch (ex) { setErr(ex) } finally { setActivating(null) }
  }
  const add = (
    <Button as={full ? 'button' : Link} to={full ? undefined : '/onboarding'} icon={Plus} disabled={full}
      title={full ? t('resumes.full', { n: data.limit }) : undefined}>{t('resumes.add')}</Button>
  )
  return (
    <Page className="space-y-6">
      <PageTitle eyebrow={t('resumes.eyebrow')} title={t('resumes.title')} subtitle={t('resumes.subtitle')} actions={items.length > 0 && add} />
      <ErrorBox error={err} />
      {!items.length ? (
        <EmptyState icon={FileText} title={t('resumes.empty')} body={t('resumes.empty_body')} action={add} />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
            <span className="tnum">{t('resumes.count', { n: items.length, max: data.limit })}</span>
            {full && <span className="text-muga-700">{t('resumes.full', { n: data.limit })}</span>}
          </div>
          <ul className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {items.map((r, i) => (
              <ResumeCard key={r.id} r={r} i={i} busy={activating === r.id} onActivate={() => activate(r)}
                onScore={() => setScoreFor(r)} onRename={() => setRenameFor(r)} onDelete={() => setDeleteFor(r)} />
            ))}
          </ul>
          <Compare items={items} />
        </>
      )}
      {scoreFor && <ScoreModal open resume={scoreFor} onClose={() => setScoreFor(null)} />}
      {renameFor && <RenameModal open resume={renameFor} onClose={() => setRenameFor(null)} onSaved={(v) => {
        setData({ ...data, items: items.map((x) => (x.id === v.id ? { ...x, label: v.label } : x)) })
        setRenameFor(null); toast(t('resumes.renamed'))
      }} />}
      {deleteFor && <DeleteModal open resume={deleteFor} onClose={() => setDeleteFor(null)} onDeleted={() => {
        setDeleteFor(null); toast(t('resumes.deleted')); reload()
      }} />}
    </Page>
  )
}
