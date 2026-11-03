// Skill levels (strong / intermediate / beginner / missing) with gap priority (high / medium / low), computed in code.
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Badge, cx } from './ui'

const LEVEL_TONE = { strong: 'tea', intermediate: 'ink', beginner: 'muga', missing: 'gamosa' }
const PRIO_TONE = { high: 'gamosa', medium: 'muga', low: 'slate' }
const LEVEL_FILL = { strong: 4, intermediate: 3, beginner: 2, missing: 0 }

export default function SkillLevels({ data, compact = false }) {
  const { t } = useTranslation()
  const [all, setAll] = useState(false)
  if (!data?.skills?.length) return null
  const rows = all || !compact ? data.skills : data.skills.slice(0, 6)
  return (
    <div>
      <ul className="mb-4 flex flex-wrap gap-2" aria-label={t('levels.summary')}>
        {['strong', 'intermediate', 'beginner', 'missing'].map((l) => (
          <li key={l}><Badge tone={LEVEL_TONE[l]}>{t(`levels.${l}`)} <span className="tnum">{data.levels[l]}</span></Badge></li>
        ))}
      </ul>
      <ul className="divide-y divide-line">
        {rows.map((r) => (
          <li key={r.skill_id} className="py-2.5">
            <div className="flex items-center gap-3">
              <span className="min-w-0 flex-1 font-medium">{r.name_en}{r.must_have && <span className="ml-1.5 text-xs font-normal text-muted">· {t('score.must')}</span>}</span>
              <span className="flex shrink-0 gap-0.5" aria-hidden="true">
                {[1, 2, 3, 4].map((i) => <span key={i} className={cx('h-1.5 w-4 rounded-full', i <= LEVEL_FILL[r.level] ? (r.level === 'strong' ? 'bg-tea-500' : 'bg-ink-700') : 'bg-ink-50 ring-1 ring-inset ring-line')} />)}
              </span>
            </div>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              <Badge tone={LEVEL_TONE[r.level]} className="!text-xs">{t(`levels.${r.level}`)}</Badge>
              <Badge tone={PRIO_TONE[r.priority]} className="!text-xs">{t(`levels.p_${r.priority}`)}</Badge>
            </div>
          </li>
        ))}
      </ul>
      {compact && data.skills.length > 6 && (
        <button type="button" onClick={() => setAll((a) => !a)} className="mt-2 min-h-[36px] text-sm font-semibold text-ink-800 underline-offset-2 hover:underline">
          {all ? t('levels.less') : t('levels.more', { n: data.skills.length - 6 })}
        </button>
      )}
      <p className="mt-3 text-xs text-muted">{t('levels.how')}</p>
    </div>
  )
}
