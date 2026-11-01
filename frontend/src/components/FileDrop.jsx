import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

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
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); setOver(true) }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files?.[0]) }}
        className={`flex flex-col items-center gap-2 rounded-2xl border-2 border-dashed p-6 text-center ${over ? 'border-brand-600 bg-brand-50' : 'border-slate-300'}`}
      >
        <svg viewBox="0 0 24 24" className="h-10 w-10 text-brand-700" aria-hidden="true">
          <path d="M12 16V4m0 0l-4 4m4-4l4 4M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <button type="button" onClick={() => input.current?.click()}
          className="rounded-xl bg-brand-700 px-4 py-2 font-semibold text-white hover:bg-brand-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-500">
          {t('file.choose')}
        </button>
        <span className="text-sm text-slate-600">{t('file.drop')}</span>
        <input id={id} ref={input} type="file" accept={ACCEPT.join(',')} className="sr-only" tabIndex={-1}
          onChange={(e) => take(e.target.files?.[0])} />
        {file && <p className="text-sm font-medium text-brand-800">{t('file.selected', { name: file.name })}</p>}
      </div>
      {reason && <p className="mt-2 text-sm text-red-700" role="alert">{t(`file.${reason}`)}</p>}
    </div>
  )
}
