// Colours resolve to the CSS variables in src/index.css, which change with the theme. `colors` replaces Tailwind's
// palette on purpose: a class like bg-slate-100 generates nothing, so hard-coded colours cannot creep back in.
const token = (name) => `rgb(var(--color-${name}) / <alpha-value>)`

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      canvas: token('bg'),
      surface: token('surface'),
      subtle: token('subtle'),
      line: { DEFAULT: token('border'), strong: token('border-strong') },
      fg: token('text-primary'),
      muted: token('text-secondary'),
      accent: { DEFAULT: token('accent'), hover: token('accent-hover'), soft: token('accent-soft') },
      'on-accent': token('on-accent'),
      success: { DEFAULT: token('success'), soft: token('success-soft') },
      warning: { DEFAULT: token('warning'), soft: token('warning-soft') },
      danger: { DEFAULT: token('danger'), hover: token('danger-hover'), soft: token('danger-soft') },
      'on-danger': token('on-danger'),
      info: { DEFAULT: token('info'), soft: token('info-soft') },
    },
    // Fixed type scale. Sizes only: line height comes from index.css, because Assamese needs more than English.
    fontSize: { xs: '0.75rem', sm: '0.875rem', base: '1rem', xl: '1.25rem', '2xl': '1.5rem', '3xl': '2rem' },
    // The three weights main.jsx loads.
    fontWeight: { normal: '400', semibold: '600', bold: '700' },
    extend: {
      fontFamily: {
        sans: ['"Noto Sans"', '"Noto Sans Bengali"', 'system-ui', 'sans-serif'],
        as: ['"Noto Sans Bengali"', '"Noto Sans"', 'system-ui', 'sans-serif'],
      },
      boxShadow: { card: 'var(--shadow-card)', pop: 'var(--shadow-pop)' },
    },
  },
  plugins: [],
}
