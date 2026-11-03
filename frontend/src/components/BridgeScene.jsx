import { useTranslation } from 'react-i18next'
import { CountUp } from './ui'

const ARCH = 'M40 300 Q280 20 520 300'
const DECK = 'M40 300H520'
const HANGERS = [[136, 210], [208, 173], [280, 160], [352, 173], [424, 210]]

const chip = 'rounded-full border border-line bg-surface px-3 py-1 text-sm font-semibold text-body shadow-pop'

// A positioned box around a floating one, because both would otherwise need the transform property.
function Floating({ className, delay = 0, children }) {
  return (
    <div className={`absolute ${className}`}>
      <div className="scene-pop" style={{ '--d': `${900 + delay}ms` }}>
        <div className="scene-float" style={{ '--d': `-${delay * 3}ms` }}>{children}</div>
      </div>
    </div>
  )
}

// The landing hero's motion graphic: skills cross the bridge ("setu") over the Brahmaputra to jobs. It sits on the
// always-dark hero. Decorative, so hidden from screen readers, and the numbers are labelled as an example.
export default function BridgeScene() {
  const { t } = useTranslation()
  return (
    <div className="relative mx-auto aspect-[4/3] w-full max-w-xl" aria-hidden="true">
      <svg viewBox="0 0 560 420" className="absolute inset-0 h-full w-full" fill="none" strokeLinecap="round">
        <g strokeWidth="3">
          <path className="scene-wave stroke-muga-300/40" d="M-60 352q30-14 60 0t60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0" />
          <path className="scene-wave scene-wave-slow stroke-white/25" d="M-60 382q30-14 60 0t60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0" />
        </g>
        <path d="M140 300v62M420 300v62" className="scene-draw stroke-white/40" strokeWidth="8" pathLength="100" />
        {HANGERS.map(([x, y], i) => (
          <path key={x} d={`M${x} ${y}V300`} className="scene-draw stroke-white/40" strokeWidth="3" pathLength="100" style={{ '--d': `${500 + i * 90}ms` }} />
        ))}
        <path d={ARCH} className="scene-draw stroke-muga-500" strokeWidth="8" pathLength="100" />
        <path d={DECK} className="scene-draw stroke-white" strokeWidth="8" pathLength="100" />
        <path d={ARCH} className="scene-run stroke-muga-300" strokeWidth="12" pathLength="100" />
        <path d={DECK} className="scene-run scene-run-late stroke-muga-500" strokeWidth="12" pathLength="100" />
        {[40, 520].map((x, i) => (
          <g key={x}>
            <circle cx={x} cy="300" r="20" className="scene-ping fill-muga-500/30" style={{ '--d': `${i * 1.4}s` }} />
            <circle cx={x} cy="300" r="9" className="fill-muga-500" />
          </g>
        ))}
      </svg>

      <div className="absolute left-1/2 top-0 -translate-x-1/2">
        <div className="scene-pop" style={{ '--d': '200ms' }}>
          <div className="flex items-center gap-3 rounded-card border border-line bg-surface px-3 py-2 shadow-pop">
            <svg viewBox="0 0 44 44" className="h-11 w-11 -rotate-90 sm:h-14 sm:w-14" fill="none">
              <circle cx="22" cy="22" r="18" strokeWidth="5" className="stroke-ink-50" />
              <circle cx="22" cy="22" r="18" strokeWidth="5" strokeLinecap="round" pathLength="100" className="scene-ring stroke-muga-500" />
            </svg>
            <div className="whitespace-nowrap">
              <p className="font-display text-2xl font-semibold leading-tight text-body sm:text-3xl"><CountUp value={82} /><span className="font-sans text-sm font-semibold text-muted">/100</span></p>
              <p className="text-xs text-muted sm:text-sm">{t('landing.scene_score')}</p>
            </div>
          </div>
        </div>
      </div>

      <Floating className="left-0 top-[39%]" delay={0}><span className={chip}>Python</span></Floating>
      <Floating className="left-[17%] top-[51%] hidden sm:block" delay={260}><span className={chip} lang="as">অসমীয়া</span></Floating>
      <Floating className="left-[2%] top-[56%]" delay={420}><span className={chip}>SQL</span></Floating>

      <Floating className="right-0 top-[37%]" delay={140}>
        <div className="rounded-ctl border border-line bg-surface px-3 py-2 shadow-pop">
          <p className="whitespace-nowrap text-sm font-semibold text-body">Data Analyst</p>
          <p className="whitespace-nowrap text-xs font-semibold text-tea-700 sm:text-sm">{t('jobs.fit', { n: 86 })}</p>
        </div>
      </Floating>
      <Floating className="right-[3%] top-[56%] hidden sm:block" delay={560}><span className={chip}>APSC</span></Floating>
    </div>
  )
}
