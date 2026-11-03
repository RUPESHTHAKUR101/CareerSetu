// Outreach writer: cover letter, cold email, LinkedIn note, referral request, follow-up, thank-you.
// Every claim in a draft quotes the resume line that supports it; unsupported claims are flagged in red.
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, Copy, Mail, PenLine, ShieldCheck, ShieldAlert } from 'lucide-react'
import { api } from '../api'
import { Badge, Button, Card, ErrorBox, Field, Input, Segmented, Select, SourceTag, Textarea, WorkingPanel, cx, useToast } from './ui'

export const DRAFT_TYPES = ['cover_letter', 'cold_email', 'linkedin_note', 'referral_request', 'follow_up', 'thank_you']

export function DraftView({ draft }) {
  const { t } = useTranslation()
  const [body, setBody] = useState(draft.body)
  const [subject, setSubject] = useState(draft.subject || '')
  const [copied, setCopied] = useState(false)
  const toast = useToast()
  const copy = () => {
    navigator.clipboard?.writeText(subject ? `${subject}\n\n${body}` : body)
    setCopied(true); toast(t('job.copied')); setTimeout(() => setCopied(false), 1500)
  }
  const mailto = `mailto:?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
      <Card title={<span className="flex flex-wrap items-center gap-2 font-semibold">{t('job.draft_title')}
        <Badge tone="ink">{t(`drafts.type_${draft.draft_type}`)}</Badge><SourceTag source={draft.source} /></span>}
        action={<div className="flex gap-1">
          {subject && <Button as="a" href={mailto} variant="ghost" size="sm" icon={Mail}>{t('drafts.mailto')}</Button>}
          <Button variant="ghost" size="sm" icon={copied ? Check : Copy} onClick={copy}>{copied ? t('job.copied') : t('job.copy')}</Button>
        </div>}>
        <p className="mb-3 text-sm text-muted">{t('job.review_note')}</p>
        {draft.subject !== null && draft.subject !== undefined && (
          <Field id={`subj-${draft.id}`} label={t('drafts.subject')} className="mb-3">
            <Input id={`subj-${draft.id}`} value={subject} onChange={(e) => setSubject(e.target.value)} lang={draft.lang} />
          </Field>
        )}
        <label htmlFor={`body-${draft.id}`} className="sr-only">{t('drafts.body')}</label>
        <Textarea id={`body-${draft.id}`} lang={draft.lang} rows={draft.draft_type === 'linkedin_note' ? 5 : 14} value={body}
          onChange={(e) => setBody(e.target.value)} />
        {draft.draft_type === 'linkedin_note' && <p className={cx('mt-1 text-right text-xs tnum', body.length > 300 ? 'text-gamosa-700' : 'text-muted')}>{body.length}/300</p>}
      </Card>
      <Card as="aside" title={t('job.claims')}>
        <p className={cx('mb-3 flex items-center gap-2 text-sm font-medium', draft.all_claims_supported ? 'text-tea-700' : 'text-gamosa-700')}>
          {draft.all_claims_supported ? <ShieldCheck className="h-4 w-4" aria-hidden="true" /> : <ShieldAlert className="h-4 w-4" aria-hidden="true" />}
          {t(draft.all_claims_supported ? 'drafts.all_supported' : 'drafts.some_unsupported')}
        </p>
        <ol className="space-y-2.5">
          {draft.claims.map((c, i) => (
            <li key={i} className={cx('rounded-ctl border p-3', c.unsupported ? 'border-gamosa-500/30 bg-gamosa-100/50' : 'border-tea-500/20 bg-tea-100/40')}>
              <p lang={draft.lang} className="font-medium">{c.claim}</p>
              <p className="mt-1 text-sm text-muted">{c.unsupported ? t('job.unsupported') : t('job.claim_line', { line: c.resume_line })}</p>
            </li>
          ))}
          {!draft.claims.length && <li className="text-sm text-muted">{t('drafts.no_claims')}</li>}
        </ol>
      </Card>
    </div>
  )
}

export function OutreachWriter({ job, onDraft }) {
  const { t, i18n } = useTranslation()
  const [f, setF] = useState({ draft_type: 'cover_letter', tone: 'formal', lang: i18n.language, recipient: '', company: '', title: '' })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [draft, setDraft] = useState(null)
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? v.target.value : v }))
  const write = async () => {
    setBusy(true); setErr(null)
    try {
      const body = { draft_type: f.draft_type, tone: f.tone, lang: f.lang, recipient: f.recipient || null }
      if (job) body.job_id = job.id
      else Object.assign(body, { company: f.company, title: f.title || null })
      const d = await api('/drafts', { method: 'POST', body })
      setDraft(d); onDraft?.(d)
    } catch (ex) { setErr(ex) } finally { setBusy(false) }
  }
  const label = f.draft_type === 'cover_letter' ? t('job.draft') : t('drafts.write')
  return (
    <div className="space-y-5">
      <Card title={<span className="flex items-center gap-2 font-semibold"><PenLine className="h-4 w-4 text-muga-600" aria-hidden="true" />{t('drafts.writer')}</span>}>
        <div className="grid gap-4 md:grid-cols-2">
          <Field id="d-type" label={t('drafts.type')}>
            <Select id="d-type" value={f.draft_type} onChange={set('draft_type')}>
              {DRAFT_TYPES.map((d) => <option key={d} value={d}>{t(`drafts.type_${d}`)}</option>)}
            </Select>
          </Field>
          <Field id="d-recipient" label={t('drafts.recipient')} hint={t('drafts.recipient_hint')}>
            <Input id="d-recipient" value={f.recipient} onChange={set('recipient')} />
          </Field>
          {!job && (<>
            <Field id="d-company" label={t('officer.company')} required><Input id="d-company" value={f.company} onChange={set('company')} /></Field>
            <Field id="d-title" label={t('drafts.target_title')}><Input id="d-title" value={f.title} onChange={set('title')} /></Field>
          </>)}
          <div className="space-y-1.5">
            <p className="text-sm font-semibold">{t('drafts.tone')}</p>
            <Segmented label={t('drafts.tone')} value={f.tone} onChange={set('tone')}
              options={['formal', 'warm', 'concise'].map((v) => ({ value: v, label: t(`drafts.tone_${v}`) }))} />
          </div>
          <div className="space-y-1.5">
            <p className="text-sm font-semibold">{t('drafts.language')}</p>
            <Segmented label={t('drafts.language')} value={f.lang} onChange={set('lang')}
              options={[{ value: 'as', label: 'অসমীয়া', lang: 'as' }, { value: 'en', label: 'English', lang: 'en' }]} />
          </div>
        </div>
        <div className="mt-5 space-y-3">
          <ErrorBox error={err} />
          {busy && <WorkingPanel title={t('job.drafting')} steps={[t('drafts.st_read'), t('drafts.st_write'), t('drafts.st_check')]} />}
          <Button busy={busy} onClick={write} disabled={!job && !f.company.trim()} icon={PenLine}>{label}</Button>
        </div>
      </Card>
      {draft && <DraftView key={draft.id} draft={draft} />}
    </div>
  )
}
