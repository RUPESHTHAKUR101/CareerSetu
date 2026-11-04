import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import FileDrop from '../components/FileDrop'
import {
  arrowKeys, Badge, BusyNote, Button, Card, checkboxClass, ErrorBox, Field, inputClass, linkClass, Loading, Meter, Notice, PageTitle,
  Segmented, TagInput,
} from '../components/ui'

const TECH = ['programming_languages', 'technical_skills', 'frameworks', 'tools', 'platforms', 'domains', 'interests']
const PREFS = ['preferred_roles', 'industries', 'companies', 'work_locations']
const ITEMS = {
  projects: [['title', 'text', true], ['description', 'textarea'], ['technologies', 'tags'], ['link', 'text']],
  internships: [['organization', 'text', true], ['role', 'text'], ['duration', 'text'], ['description', 'textarea']],
  experience: [['organization', 'text', true], ['role', 'text'], ['duration', 'text'], ['description', 'textarea']],
  certifications: [['name', 'text', true], ['issuer', 'text'], ['year', 'number']],
  hackathons: [['name', 'text', true], ['result', 'text'], ['year', 'number']],
}
const SCALAR = ['full_name', 'phone', 'location', 'university', 'degree', 'branch', 'current_semester', 'grad_year', 'cgpa',
  'cgpa_scale', 'backlogs', 'job_type', 'preferred_lang', 'institution_id']
const TABS = ['personal', 'academic', 'technical', 'professional', 'career']

function ItemList({ kind, items = [], onChange }) {
  const { t } = useTranslation()
  const fields = ITEMS[kind]
  const blank = Object.fromEntries(fields.map(([k, type]) => [k, type === 'tags' ? [] : '']))
  const set = (i, k, v) => onChange(items.map((it, j) => (j === i ? { ...it, [k]: v } : it)))
  return (
    <div className="space-y-3">
      {items.map((it, i) => (
        <div key={i} className="rounded-lg border border-line p-3">
          <div className="grid gap-3 sm:grid-cols-2">
            {fields.map(([k, type, req]) => {
              const id = `${kind}-${i}-${k}`
              return (
                <div key={k} className={type === 'textarea' || type === 'tags' ? 'sm:col-span-2' : ''}>
                  <Field id={id} label={t(`pf.f_${k}`)} required={req}>
                    {type === 'textarea' ? <textarea id={id} rows={2} className={inputClass} value={it[k] || ''} onChange={(e) => set(i, k, e.target.value)} />
                      : type === 'tags' ? <TagInput id={id} value={it[k] || []} onChange={(v) => set(i, k, v)} />
                        : <input id={id} type={type === 'number' ? 'number' : 'text'} className={inputClass} value={it[k] ?? ''}
                            onChange={(e) => set(i, k, type === 'number' ? (e.target.value ? Number(e.target.value) : null) : e.target.value)} />}
                  </Field>
                </div>
              )
            })}
          </div>
          <div className="mt-2 text-right">
            <Button variant="ghost" onClick={() => onChange(items.filter((_, j) => j !== i))}>{t('pf.remove')}</Button>
          </div>
        </div>
      ))}
      <Button variant="secondary" onClick={() => onChange([...items, blank])}>{t(`pf.add_${kind}`)}</Button>
    </div>
  )
}

const show = (v, t) => {
  if (v === null || v === undefined || v === '') return t('pf.empty_value')
  if (Array.isArray(v)) return v.length ? v.map((x) => (typeof x === 'object' ? (x.title || x.name || x.organization) : x)).join(', ') : t('pf.empty_value')
  if (typeof v === 'object') return v.title || v.name || v.organization || v.text || ''
  return String(v)
}

// The review screen: nothing is saved until the student ticks what is right and confirms. Uncertain items and values
// that differ from the profile start unticked, so nothing is overwritten by accident.
export function AutofillReview({ data, profile, onApply, onCancel, busy }) {
  const { t } = useTranslation()
  const init = useMemo(() => {
    const pick = {}
    for (const f of data.fields) {
      if (Array.isArray(f.suggested)) f.suggested.forEach((it, i) => { pick[`${f.key}:${i}`] = !it.uncertain })
      else pick[f.key] = f.status === 'new' && !f.uncertain
    }
    return pick
  }, [data])
  const [pick, setPick] = useState(init)
  const toggle = (k) => setPick((p) => ({ ...p, [k]: !p[k] }))
  const apply = () => {
    const body = {}
    const verified = []
    for (const f of data.fields) {
      if (Array.isArray(f.suggested)) {
        const chosen = f.suggested.filter((_, i) => pick[`${f.key}:${i}`])
        if (!chosen.length) continue
        body[f.key] = [...(profile[f.key] || []), ...chosen.map((it) => it.value)]
        if (chosen.some((it) => it.uncertain)) verified.push(f.key)
      } else if (pick[f.key]) {
        body[f.key] = f.suggested
        if (f.uncertain) verified.push(f.key)
      }
    }
    if (verified.length) body.verified_fields = verified
    onApply(body)
  }
  const n = Object.values(pick).filter(Boolean).length
  const Flag = () => <Badge tone="red">{t('pf.check_this')}</Badge>
  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold">{t('pf.review_title')}</h2>
        <p className="mt-1 text-sm text-muted">{t('pf.review_body')}</p>
      </div>
      {data.ai_source && !['llm', 'cache', 'demo'].includes(data.ai_source) && <Notice tone="warning">{t('pf.review_offline')}</Notice>}
      {['personal', 'academic', 'technical', 'professional', 'career'].map((sec) => {
        const fields = data.fields.filter((f) => f.section === sec)
        if (!fields.length) return null
        return (
          <section key={sec}>
            <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">{t(`pf.sec_${sec}`)}</h3>
            <ul className="space-y-2">
              {fields.map((f) => (Array.isArray(f.suggested) ? (
                <li key={f.key} className="rounded-lg border border-line p-3">
                  <p className="mb-1 font-semibold">{t(`pf.f_${f.key}`)} <span className="font-normal text-muted">· {t('pf.adds')}</span></p>
                  <ul className="space-y-1">
                    {f.suggested.map((it, i) => (
                      <li key={i}>
                        <label className="flex cursor-pointer items-start gap-3 rounded-md px-1 py-1.5 hover:bg-subtle">
                          <input type="checkbox" className={`mt-0.5 ${checkboxClass}`} checked={!!pick[`${f.key}:${i}`]} onChange={() => toggle(`${f.key}:${i}`)} />
                          <span className="min-w-0 flex-1">
                            <span className="font-semibold">{show(it.value, t)}</span>{' '}
                            {it.proficiency && <Badge>{t(`pf.prof_${it.proficiency}`)}</Badge>}{' '}
                            {it.uncertain && <Flag />}
                            {it.evidence && <span className="mt-0.5 block text-xs text-muted [overflow-wrap:anywhere]" lang="en">“{it.evidence}”</span>}
                          </span>
                        </label>
                      </li>
                    ))}
                  </ul>
                </li>
              ) : (
                <li key={f.key}>
                  <label className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 hover:bg-subtle ${f.status === 'conflict' ? 'border-accent' : 'border-line'}`}>
                    <input type="checkbox" className={`mt-0.5 ${checkboxClass}`} checked={!!pick[f.key]} onChange={() => toggle(f.key)} />
                    <span className="min-w-0 flex-1">
                      <span className="font-semibold">{t(`pf.f_${f.key}`)}: </span>{show(f.suggested, t)}{' '}
                      {f.uncertain && <Flag />}
                      {f.status === 'conflict' && <span className="block text-sm text-muted">{t('pf.conflict', { current: show(f.current, t) })}</span>}
                      {f.evidence && <span className="mt-0.5 block text-xs text-muted [overflow-wrap:anywhere]" lang="en">“{f.evidence}”</span>}
                    </span>
                  </label>
                </li>
              )))}
            </ul>
          </section>
        )
      })}
      {!data.fields.length && <p className="text-muted">{t('pf.nothing_new')}</p>}
      {data.not_found?.length > 0 && <p className="text-sm text-muted">{t('pf.not_found', { list: data.not_found.map((k) => t(`pf.f_${k}`)).join(', ') })}</p>}
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} onClick={apply} disabled={!n}>{t('pf.apply', { n })}</Button>
        <Button variant="secondary" onClick={onCancel}>{t('common.cancel')}</Button>
      </div>
    </Card>
  )
}

function ResumeAutofill({ profile, onDone }) {
  const { t } = useTranslation()
  const [file, setFile] = useState(null)
  const [busy, setBusy] = useState(false)
  const [applying, setApplying] = useState(false)
  const [err, setErr] = useState(null)
  const [msg, setMsg] = useState(null)
  const [review, setReview] = useState(null)
  const run = async (upload) => {
    setBusy(true); setErr(null); setMsg(null)
    try {
      let rid
      if (upload) {
        const form = new FormData()
        form.append('file', file)
        rid = (await api('/resumes', { method: 'POST', form })).id
      }
      setReview(await api('/profile/autofill', { method: 'POST', body: rid ? { resume_id: rid } : {} }))
      setFile(null)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const apply = async (body) => {
    setApplying(true); setErr(null)
    try {
      await api('/profile', { method: 'PUT', body })
      setReview(null); setMsg(t('pf.applied'))
      onDone()
    } catch (ex) { setErr(ex) } finally { setApplying(false) }
  }
  if (review) return <div className="space-y-3"><AutofillReview data={review} profile={profile} onApply={apply} onCancel={() => setReview(null)} busy={applying} /><ErrorBox error={err} /></div>
  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold">{t('pf.ai_title')}</h2>
        <p className="mt-1 text-muted">{t('pf.ai_body')}</p>
      </div>
      <FileDrop id="profile-resume" file={file} onFile={setFile} />
      {busy && <BusyNote>{t('pf.ai_working')}</BusyNote>}
      {msg && <Notice tone="success">{msg} <Link to="/confirm" className={linkClass}>{t('pf.edit_skills')}</Link></Notice>}
      <ErrorBox error={err} />
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} disabled={!file} onClick={() => run(true)}>{t('pf.ai_upload')}</Button>
        {profile.has_resume && <Button variant="secondary" disabled={busy} onClick={() => run(false)}>{t('pf.ai_current')}</Button>}
      </div>
    </Card>
  )
}

export function Profile() {
  const { t, i18n } = useTranslation()
  const { refreshMe, setLang } = useAuth()
  const nav = useNavigate()
  const { data, error, loading, reload } = useLoad(() => api('/profile'), [])
  const roles = useLoad(() => api('/roles'), [])
  const insts = useLoad(() => api('/institutions'), [])
  const [f, setF] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [saved, setSaved] = useState(false)
  const [tab, setTab] = useState('personal')
  useEffect(() => { if (data) setF(data) }, [data])
  if (loading && !data) return <Loading />
  if (error) return <ErrorBox error={error} onRetry={reload} />
  if (!f) return <Loading />
  const lang = i18n.language
  const set = (k) => (v) => { setSaved(false); setF((s) => ({ ...s, [k]: v?.target ? v.target.value : v })) }
  const num = (k) => (e) => { setSaved(false); setF((s) => ({ ...s, [k]: e.target.value === '' ? null : Number(e.target.value) })) }
  const save = async (next) => {
    setBusy(true); setErr(null); setSaved(false)
    try {
      const body = {}
      for (const k of SCALAR) if (f[k] !== data[k]) body[k] = f[k] === '' ? null : f[k]
      for (const k of [...TECH, ...PREFS, 'achievements', ...Object.keys(ITEMS)]) {
        if (JSON.stringify(f[k]) !== JSON.stringify(data[k])) {
          body[k] = k in ITEMS ? f[k].filter((it) => String(it[ITEMS[k][0][0]] ?? '').trim()) : f[k]
        }
      }
      if (JSON.stringify(f.target_role_ids) !== JSON.stringify(data.target_role_ids)) body.target_role_ids = f.target_role_ids
      if (body.preferred_lang && body.preferred_lang !== lang) await setLang(body.preferred_lang)
      await api('/profile', { method: 'PUT', body })
      await refreshMe()
      setSaved(true)
      reload()
      if (next) nav(next)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const c = data.completeness
  const next = !data.has_resume ? null : (!data.target_role_ids.length ? '/role' : '/dashboard')
  const toggleRole = (id) => { setSaved(false); setF((s) => ({ ...s, target_role_ids: s.target_role_ids.includes(id)
    ? s.target_role_ids.filter((x) => x !== id) : [...s.target_role_ids, id].slice(0, 3) })) }
  const text = (k, extra = {}) => <input id={`p-${k}`} className={inputClass} value={f[k] || ''} onChange={set(k)} {...extra} />
  const number = (k, extra = {}) => <input id={`p-${k}`} type="number" className={inputClass} value={f[k] ?? ''} onChange={num(k)} {...extra} />
  return (
    <div className="space-y-5">
      <PageTitle title={t('pf.title')} subtitle={t('pf.subtitle')} />
      <Card className="space-y-3">
        <Meter value={c.percent} label={t('pf.completeness', { n: Math.round(c.percent) })} />
        <ul className="flex flex-wrap gap-2">
          {c.sections.map((s) => <li key={s.key}><Badge tone={s.complete ? 'red' : 'slate'}>{t(`pf.sec_${s.key}`)} {s.done}/{s.total}</Badge></li>)}
        </ul>
        <p className="text-sm text-muted">{t('pf.completeness_note')}</p>
      </Card>

      <ResumeAutofill profile={data} onDone={() => { reload(); refreshMe() }} />

      <div role="tablist" aria-label={t('pf.title')} className="flex gap-1 overflow-x-auto rounded-lg border border-line bg-surface p-1"
        onKeyDown={(e) => arrowKeys(e, (el) => setTab(el.dataset.tab))}>
        {TABS.map((k) => (
          <button key={k} type="button" role="tab" id={`tab-${k}`} aria-selected={tab === k} aria-controls="pf-panel" data-tab={k}
            tabIndex={tab === k ? 0 : -1} onClick={() => setTab(k)}
            className={`min-h-[40px] shrink-0 rounded-md px-3 text-sm font-semibold transition-colors ${tab === k ? 'bg-accent text-on-accent' : 'text-muted hover:bg-subtle hover:text-fg'}`}>
            {t(`pf.sec_${k}`)}
          </button>
        ))}
      </div>

      <Card id="pf-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {tab === 'personal' && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="p-full_name" label={t('auth.full_name')} required>{text('full_name', { autoComplete: 'name' })}</Field>
            <Field id="p-email" label={t('auth.email')}><input id="p-email" className={inputClass} value={f.email} disabled /></Field>
            <Field id="p-phone" label={t('pf.f_phone')}>{text('phone', { type: 'tel', autoComplete: 'tel', placeholder: '+91 98765 43210' })}</Field>
            <Field id="p-location" label={t('pf.f_location')}>{text('location', { placeholder: 'Jorhat, Assam' })}</Field>
            <div className="space-y-1.5 sm:col-span-2">
              <p className="font-semibold">{t('pf.f_preferred_lang')}</p>
              <Segmented label={t('pf.f_preferred_lang')} value={f.preferred_lang} onChange={set('preferred_lang')}
                options={[{ value: 'as', label: 'অসমীয়া' }, { value: 'en', label: 'English' }]} />
            </div>
          </div>
        )}
        {tab === 'academic' && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="p-inst" label={t('auth.institution')}>
              <select id="p-inst" className={inputClass} value={f.institution_id || ''} onChange={set('institution_id')}>
                <option value="">{t('auth.institution_none')}</option>
                {(insts.data || []).map((i) => <option key={i.id} value={i.id}>{lang === 'as' && i.name_as ? i.name_as : i.name_en}</option>)}
              </select>
            </Field>
            <Field id="p-university" label={t('pf.f_university')}>{text('university')}</Field>
            <Field id="p-degree" label={t('pf.f_degree')}>{text('degree', { placeholder: 'B.Tech' })}</Field>
            <Field id="p-branch" label={t('pf.f_branch')}>{text('branch', { placeholder: 'Computer Science' })}</Field>
            <Field id="p-current_semester" label={t('pf.f_current_semester')}>{number('current_semester', { min: 1, max: 12 })}</Field>
            <Field id="p-grad_year" label={t('pf.f_grad_year')}>{number('grad_year', { min: 2000, max: 2040 })}</Field>
            <Field id="p-cgpa" label={t('pf.f_cgpa')} hint={t('pf.cgpa_hint')}>
              <div className="flex gap-2">
                {number('cgpa', { step: '0.01', min: 0 })}
                <select aria-label={t('pf.f_cgpa_scale')} className={`${inputClass} !w-28`} value={f.cgpa_scale ?? 10}
                  onChange={(e) => { setSaved(false); setF((s) => ({ ...s, cgpa_scale: Number(e.target.value) })) }}>
                  {[10, 4, 5, 100].map((x) => <option key={x} value={x}>{x === 100 ? '%' : `/ ${x}`}</option>)}
                </select>
              </div>
            </Field>
            <Field id="p-backlogs" label={t('pf.f_backlogs')}>{number('backlogs', { min: 0 })}</Field>
          </div>
        )}
        {tab === 'technical' && (
          <div className="space-y-4">
            {data.resume_skills.length > 0 && (
              <div>
                <p className="mb-1.5 font-semibold">{t('pf.resume_skills')}</p>
                <ul className="flex flex-wrap gap-1.5">
                  {data.resume_skills.map((s) => <li key={s.skill_id}><Badge>{s.name_en} · {t(`pf.prof_${s.proficiency}`)}</Badge></li>)}
                </ul>
                <p className="mt-1.5 text-sm text-muted">{t('pf.prof_note')} <Link to="/confirm" className={linkClass}>{t('pf.edit_skills')}</Link></p>
              </div>
            )}
            {TECH.map((k) => <Field key={k} id={`p-${k}`} label={t(`pf.f_${k}`)}><TagInput id={`p-${k}`} value={f[k] || []} onChange={set(k)} /></Field>)}
          </div>
        )}
        {tab === 'professional' && (
          <div className="space-y-6">
            {Object.keys(ITEMS).map((k) => (
              <section key={k}>
                <h3 className="mb-2 font-semibold">{t(`pf.f_${k}`)}</h3>
                <ItemList kind={k} items={f[k] || []} onChange={set(k)} />
              </section>
            ))}
            <Field id="p-achievements" label={t('pf.f_achievements')}><TagInput id="p-achievements" value={f.achievements || []} onChange={set('achievements')} /></Field>
          </div>
        )}
        {tab === 'career' && (
          <div className="space-y-4">
            <fieldset>
              <legend className="mb-1.5 font-semibold">{t('pf.target_roles')}</legend>
              <ul className="flex flex-wrap gap-1.5">
                {(roles.data || []).map((r) => {
                  const on = f.target_role_ids.includes(r.id)
                  return (
                    <li key={r.id}>
                      <button type="button" aria-pressed={on} onClick={() => toggleRole(r.id)}
                        className={`min-h-[40px] rounded-full border px-3 text-sm font-semibold transition-colors ${on ? 'border-accent bg-accent text-on-accent' : 'border-line-strong bg-surface text-fg hover:border-accent'}`}>
                        {lang === 'as' ? r.title_as : r.title_en}
                      </button>
                    </li>
                  )
                })}
              </ul>
              <p className="mt-1 text-sm text-muted">{t('pf.target_hint')}</p>
            </fieldset>
            <div className="space-y-1.5">
              <p className="font-semibold">{t('pf.f_job_type')}</p>
              <Segmented label={t('pf.f_job_type')} value={f.job_type || 'both'} onChange={set('job_type')}
                options={['internship', 'full_time', 'both'].map((v) => ({ value: v, label: t(`pf.jt_${v}`) }))} />
            </div>
            {PREFS.map((k) => <Field key={k} id={`p-${k}`} label={t(`pf.f_${k}`)}><TagInput id={`p-${k}`} value={f[k] || []} onChange={set(k)} /></Field>)}
          </div>
        )}
      </Card>

      <ErrorBox error={err} />
      {saved && <Notice tone="success">{t('pf.saved')}</Notice>}
      <div className="flex flex-wrap items-center gap-3">
        <Button busy={busy} onClick={() => save()}>{t('pf.save')}</Button>
        {next
          ? <Button variant="secondary" disabled={busy} onClick={() => save(next)}>{t(next === '/role' ? 'pf.save_next_role' : 'pf.save_next_dash')}</Button>
          : <span className="text-sm text-muted">{t('pf.need_resume')}</span>}
      </div>
    </div>
  )
}
