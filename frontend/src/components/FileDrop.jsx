import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button, Notice } from './ui'

// ADAPTED from ResumeDOG src/components/ui/dropzone.tsx (accept list + reason-per-rejection), without react-dropzone.
export const MAX_MB = 5
const ACCEPT = ['.pdf', '.docx']

export function rejectReason(file) {
  const name = file.name.toLowerCase()
  if (!ACCEPT.some((ext) => name.endsWith(ext))) return 'wrong_type'
  if (file.size > MAX_MB * 1024 * 1024) return 'too_big'
  return null
}

export default function FileDrop({ id, onFile, file }) {
  const { t } = useTranslation()
  const [over, setOver] = useState(false)
  const [reason, setReason] = useState(null)
  const input = useRef(null)
  const take = (f) => {
    if (!f) return
    const r = rejectReason(f)
    setReason(r)
    onFile(r ? null : f)
  }
  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => { e.preventDefault(); setOver(true) }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files?.[0]) }}
        className={`flex flex-col items-center gap-2 rounded-xl border-2 border-dashed p-6 text-center transition-colors ${over ? 'border-accent bg-accent-soft' : 'border-line-strong'}`}
      >
        <svg viewBox="0 0 24 24" className="h-10 w-10 text-muted" aria-hidden="true">
          <path d="M12 16V4m0 0l-4 4m4-4l4 4M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <Button variant="secondary" type="button" onClick={() => input.current?.click()}>{t('file.choose')}</Button>
        <span className="text-sm text-muted">{t('file.drop')}</span>
        <input id={id} ref={input} type="file" accept={ACCEPT.join(',')} className="sr-only" tabIndex={-1} aria-label={t('file.choose')}
          onChange={(e) => take(e.target.files?.[0])} />
      </div>
      {file && <Notice tone="success" className="text-sm">{t('file.selected', { name: file.name })}</Notice>}
      {reason && <Notice tone="danger" className="text-sm">{t(`file.${reason}`)}</Notice>}
    </div>
  )
}
