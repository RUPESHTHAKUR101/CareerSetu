// Charts on the design tokens. Every chart has a text alternative (aria-label or a visually hidden table).
import { useTranslation } from 'react-i18next'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { motion } from 'framer-motion'
import { cx } from './ui'

const C = {
  ink: 'rgb(var(--ink-700))', ink5: 'rgb(var(--ink-500))', muga: 'rgb(var(--muga-500))', tea: 'rgb(var(--tea-500))', gamosa: 'rgb(var(--gamosa-500))',
  line: 'rgb(var(--line))', muted: 'rgb(var(--muted))',
}
const tip = { contentStyle: { borderRadius: 10, border: '1px solid rgb(var(--line))', fontSize: 13, background: 'rgb(var(--surface))', color: 'rgb(var(--body))' }, cursor: { fill: 'rgb(var(--ink-50))' } }

export function SrTable({ caption, rows }) {
  return (
    <table className="sr-only"><caption>{caption}</caption>
      <tbody>{rows.map(([a, b]) => <tr key={a}><th scope="row">{a}</th><td>{b}</td></tr>)}</tbody></table>
  )
}

export function SkillRadar({ data, label, youLabel, roleLabel }) {
  const { t } = useTranslation()
  if (!data?.length) return null
  const rows = data.map((d) => ({ ...d, name: t(`categories.${d.category}`, { defaultValue: d.category }) }))
  return (
    <figure>
      <div className="h-64" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart data={rows} outerRadius="72%">
            <PolarGrid stroke={C.line} />
            <PolarAngleAxis dataKey="name" tick={{ fontSize: 12, fill: C.muted }} />
            <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
            <Radar name={roleLabel} dataKey="role" stroke={C.line} fill={C.ink5} fillOpacity={0.06} />
            <Radar name={youLabel} dataKey="you" stroke={C.muga} fill={C.muga} fillOpacity={0.35} />
            <Tooltip {...tip} />
          </RadarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="flex justify-center gap-4 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-muga-500" />{youLabel}</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border border-line bg-ink-50" />{roleLabel}</span>
      </figcaption>
      <SrTable caption={label} rows={rows.map((r) => [r.name, `${r.you}%`])} />
    </figure>
  )
}

export function Sparkline({ data, label, height = 56 }) {
  if (!data?.length) return null
  return (
    <div style={{ height }} role="img" aria-label={`${label}: ${data.map((d) => d.total).join(', ')}`}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 4, right: 2, bottom: 0, left: 2 }}>
          <defs><linearGradient id="spark" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={C.muga} stopOpacity={0.35} /><stop offset="100%" stopColor={C.muga} stopOpacity={0} /></linearGradient></defs>
          <YAxis hide domain={[0, 100]} />
          <Area type="monotone" dataKey="total" stroke={C.muga} strokeWidth={2} fill="url(#spark)" isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

// Horizontal bars with labels outside the SVG (wrap well for Assamese).
export function BarList({ items, max = 100, tone = 'ink', valueFmt = (v) => v, label }) {
  const tones = { ink: 'bg-ink-700', muga: 'bg-muga-500', tea: 'bg-tea-500', gamosa: 'bg-gamosa-500' }
  return (
    <ul className="space-y-3" aria-label={label}>
      {items.map((it, i) => (
        <li key={it.key ?? it.label}>
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="min-w-0 text-body">{it.label}</span>
            <span className="tnum shrink-0 text-muted">{valueFmt(it.value, it)}</span>
          </div>
          <div className="mt-1 h-2 overflow-hidden rounded-full bg-ink-50 ring-1 ring-inset ring-line">
            <motion.div className={cx('h-full rounded-full', tones[it.tone || tone])} initial={{ width: 0 }}
              animate={{ width: `${Math.max(1.5, (100 * (it.value || 0)) / (max || 1))}%` }} transition={{ duration: 0.5, delay: i * 0.04 }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function ColumnChart({ data, xKey, yKey, label, color = C.ink, height = 220 }) {
  return (
    <figure>
      <div style={{ height }} aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
            <CartesianGrid vertical={false} stroke={C.line} />
            <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: C.muted }} tickLine={false} axisLine={{ stroke: C.line }} />
            <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: C.muted }} tickLine={false} axisLine={false} />
            <Tooltip {...tip} />
            <Bar dataKey={yKey} fill={color} radius={[6, 6, 0, 0]} maxBarSize={44} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <SrTable caption={label} rows={data.map((d) => [d[xKey], d[yKey]])} />
    </figure>
  )
}

export function Funnel({ steps, label }) {
  const max = Math.max(1, ...steps.map((s) => s.value))
  return (
    <ol className="space-y-2" aria-label={label}>
      {steps.map((s, i) => (
        <li key={s.key} className="flex items-center gap-3 text-sm">
          <span className="w-24 shrink-0 truncate text-muted sm:w-28">{s.label}</span>
          <div className="h-7 flex-1 overflow-hidden rounded-lg bg-ink-50">
            <motion.div className="flex h-full items-center rounded-lg bg-ink-700/85 px-2 text-xs font-semibold text-white"
              initial={{ width: 0 }} animate={{ width: `${Math.max(s.value ? 12 : 0, (100 * s.value) / max)}%` }}
              transition={{ duration: 0.5, delay: i * 0.05 }}>
              {s.value > 0 && <span className="tnum">{s.value}</span>}
            </motion.div>
          </div>
          {s.value === 0 && <span className="tnum w-4 text-muted">0</span>}
        </li>
      ))}
    </ol>
  )
}
