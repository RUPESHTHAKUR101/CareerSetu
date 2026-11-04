import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'

// The one way through the app. Finished steps stay clickable, so nobody gets stuck on a page.
const STEPS = [
  { key: 'profile', to: '/profile', on: ['profile', 'onboarding', 'confirm'] },
  { key: 'roles', to: '/explore', on: ['explore', 'role'] },
  { key: 'score', to: '/score', on: ['score', 'gap'] },
  { key: 'roadmap', to: '/roadmap', on: ['roadmap'] },
  { key: 'jobs', to: '/jobs', on: ['jobs'] },
  { key: 'counsellor', to: '/chat', on: ['chat'] },
  { key: 'dashboard', to: '/dashboard', on: ['dashboard'] },
]

export default function Stepper() {
  const { t } = useTranslation()
  const { pathname } = useLocation()
  const first = pathname.split('/')[1]
  const current = STEPS.findIndex((s) => s.on.includes(first))
  if (current < 0) return null
  return (
    <nav aria-label={t('flow.label')} className="mb-5 overflow-x-auto">
      <ol className="flex min-w-max items-center gap-1 text-xs sm:text-sm">
        {STEPS.map((s, i) => (
          <li key={s.key} className="flex items-center gap-1">
            {i > 0 && <span aria-hidden="true" className={`h-px w-3 sm:w-5 ${i <= current ? 'bg-accent' : 'bg-line'}`} />}
            <Link to={s.to} aria-current={i === current ? 'step' : undefined}
              className={`inline-flex min-h-[32px] items-center gap-1.5 rounded-full px-2.5 font-semibold transition-colors ${i === current ? 'bg-accent text-on-accent' : i < current ? 'text-accent hover:bg-subtle' : 'text-muted hover:bg-subtle hover:text-fg'}`}>
              <span aria-hidden="true" className="tabular-nums">{i + 1}</span>{t(`flow.${s.key}`)}
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  )
}
