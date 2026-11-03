/** @type {import('tailwindcss').Config} */
// Career Setu design tokens: "Setu", the bridge, rooted in Assam.
// ink = Brahmaputra deep blue, muga = Muga silk gold (signature accent), tea = success/progress,
// gamosa = must-have gaps and errors (used sparingly). Values live as CSS variables in index.css.
// text-* gets its own variables because the dark theme needs them to differ: bg-ink-800 stays a dark blue while
// text-ink-800 turns light. text-ink-100 and text-ink-50 sit on the always-dark hero and sidebar, so they never change.
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`

export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter Variable"', '"Noto Sans Bengali"', 'system-ui', 'sans-serif'],
        display: ['"Fraunces Variable"', '"Noto Serif Bengali"', 'Georgia', 'serif'],
        as: ['"Noto Sans Bengali"', '"Inter Variable"', 'system-ui', 'sans-serif'],
      },
      colors: {
        ink: { 900: v('ink-900'), 800: v('ink-800'), 700: v('ink-700'), 500: v('ink-500'), 100: v('ink-100'), 50: v('ink-50') },
        muga: { 700: v('muga-700'), 600: v('muga-600'), 500: v('muga-500'), 300: v('muga-300'), 100: v('muga-100') },
        tea: { 700: v('tea-700'), 500: v('tea-500'), 100: v('tea-100') },
        gamosa: { 700: v('gamosa-700'), 500: v('gamosa-500'), 100: v('gamosa-100') },
        page: v('page'),
        surface: v('surface'),
        line: v('line'),
        muted: v('muted'),
        body: v('body'),
        'on-gold': v('on-gold'),
      },
      textColor: {
        ink: { 900: v('text-ink-900'), 800: v('text-ink-800'), 700: v('text-ink-700'), 500: v('text-ink-500'), 100: v('on-dark-100'), 50: v('on-dark-50') },
        muga: { 700: v('text-muga-700'), 600: v('text-muga-600') },
        tea: { 700: v('text-tea-700'), 500: v('text-tea-500') },
        gamosa: { 700: v('text-gamosa-700'), 500: v('text-gamosa-500') },
      },
      borderRadius: { ctl: '10px', card: '14px' },
      boxShadow: {
        card: '0 1px 2px rgb(20 33 61 / 0.04), 0 1px 3px rgb(20 33 61 / 0.06)',
        lift: '0 2px 4px rgb(20 33 61 / 0.04), 0 8px 24px -6px rgb(20 33 61 / 0.12)',
        pop: '0 12px 40px -8px rgb(11 37 69 / 0.28)',
      },
      maxWidth: { content: '72rem' },
      keyframes: {
        shimmer: { '100%': { transform: 'translateX(100%)' } },
        blink: { '0%, 80%, 100%': { opacity: 0.25 }, '40%': { opacity: 1 } },
      },
      animation: { shimmer: 'shimmer 1.4s infinite', blink: 'blink 1.2s infinite both' },
    },
  },
  plugins: [],
}
