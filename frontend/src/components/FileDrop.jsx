import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { FileText, UploadCloud, X } from 'lucide-react'
import { cx } from './ui'

// ADAPTED from ResumeDOG src/components/ui/dropzone.tsx (accept list + reason-per-rejection), without react-dropzone.
export const MAX_MB = 5
const ACCEPT = ['.pdf', '.docx']

export function rejectReason(file) {
  const name = file.name.toLowerCase()
  if (!ACCEPT.some((ext) => name.endsWith(ext))) return 'wrong_type'
  if (file.size > MAX_MB * 1024 * 1024) return 'too_big'
  return null
}

const size = (b) => (b > 1024 * 1024 ? `${(b / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`)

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
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); setOver(true) }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files?.[0]) }}
        className={cx('flex flex-col items-center gap-3 rounded-card border-2 border-dashed px-6 py-8 text-center transition-colors',
          over ? 'border-muga-500 bg-muga-100/40' : 'border-line bg-ink-50/40')}
      >
        <span className="flex h-12 w-12 items-center justify-center rounded-full bg-surface text-ink-700 shadow-card">
          <UploadCloud className="h-6 w-6" aria-hidden="true" />
        </span>
        <button type="button" onClick={() => input.current?.click()}
          className="min-h-[44px] rounded-ctl bg-ink-800 px-4 font-semibold text-white hover:bg-ink-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-muga-500">
          {t('file.choose')}
        </button>
        <span className="text-sm text-muted">{t('file.drop')} · PDF / DOCX · {MAX_MB} MB</span>
        <input id={id} ref={input} type="file" accept={ACCEPT.join(',')} className="sr-only" tabIndex={-1}
          onChange={(e) => take(e.target.files?.[0])} />
      </div>
      {file && (
        <div className="mt-3 flex items-center gap-3 rounded-ctl border border-line bg-surface p-3">
          <FileText className="h-8 w-8 shrink-0 text-ink-700" aria-hidden="true" />
          <div className="min-w-0 flex-1">
            <p className="truncate font-medium">{t('file.selected', { name: file.name })}</p>
            <p className="text-xs text-muted tnum">{size(file.size)}</p>
          </div>
          <button type="button" onClick={() => { onFile(null); if (input.current) input.current.value = '' }} aria-label={t('common.remove')}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-muted hover:bg-ink-50"><X className="h-4 w-4" aria-hidden="true" /></button>
        </div>
      )}
      {reason && <p className="mt-2 text-sm font-medium text-gamosa-700" role="alert">{t(`file.${reason}`)}</p>}
    </div>
  )
}
