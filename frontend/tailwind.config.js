// Colours resolve to the CSS variables in src/index.css, which change with the theme. `colors` replaces Tailwind's
// palette on purpose: a class like bg-slate-100 generates nothing, so hard-coded colours cannot creep back in.
// color-mix keeps opacity modifiers working (bg-pill/95) now the variables hold plain hex values.
const token = (name) => `color-mix(in srgb, var(--${name}) calc(<alpha-value> * 100%), transparent)`

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ['class', '[data-theme="dark"]'],
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      // The palette's own names.
      'disha-gold': '#C9973B',
      bg: token('bg'),
      surface: token('surface'),
      'surface-alt': token('surface-alt'),
      border: token('border'),
      'border-strong': token('border-strong'),
      text: token('text'),
      muted: token('text-muted'),
      subtle: token('surface-alt'),
      'text-subtle': token('text-subtle'),
      primary: token('primary'),
      'primary-hover': token('primary-hover'),
      'on-primary': token('on-primary'),
      tint: token('tint'),
      'on-tint': token('on-tint'),
      error: token('error'),
      'error-bg': token('error-bg'),
      // The names the components already use, pointed at the palette.
      canvas: token('bg'),
      line: { DEFAULT: token('border'), strong: token('border-strong') },
      fg: token('text'),
      accent: { DEFAULT: token('primary'), hover: token('primary-hover'), soft: token('tint') },
      'on-accent': token('on-primary'),
      // One brand colour: success, warning and info all use it. Only errors look different.
      success: { DEFAULT: token('primary'), soft: token('tint') },
      warning: { DEFAULT: token('primary'), soft: token('tint') },
      info: { DEFAULT: token('primary'), soft: token('tint') },
      danger: { DEFAULT: token('error'), hover: 'color-mix(in srgb, var(--error) 85%, var(--text))', soft: token('error-bg') },
      'on-danger': token('on-primary'),
      pill: { DEFAULT: token('surface'), line: token('border-strong') },
      'on-pill': { DEFAULT: token('text'), muted: token('text-muted'), icon: token('text-muted') },
      'nav-accent': token('primary'),
      'on-nav-accent': token('on-primary'),
      'hero-shade': token('shade'),
      // The footer's inverse surface.
      'inverse-bg': token('inverse-bg'),
      'inverse-text': token('inverse-text'),
      'inverse-muted': token('inverse-muted'),
      'inverse-border': 'var(--inverse-border)',
      'inverse-cta-bg': token('inverse-cta-bg'),
      'inverse-cta-text': token('inverse-cta-text'),
      'inverse-cta-icon-bg': token('inverse-cta-icon-bg'),
      'inverse-cta-icon': token('inverse-cta-icon'),
    },
    // Fixed type scale. Sizes only: line height comes from index.css, because Assamese needs more than English.
    fontSize: { xs: '0.75rem', sm: '0.875rem', base: '1rem', xl: '1.25rem', '2xl': '1.5rem', '3xl': '2rem' },
    // The three weights main.jsx loads. Deliberately one step lighter than the names suggest, so text is never heavy.
    // light (300) is used only by the footer's links and description.
    fontWeight: { light: '300', normal: '400', semibold: '500', bold: '600' },
    extend: {
      fontFamily: {
        sans: ['"Inter Variable"', '"Noto Sans Bengali"', 'system-ui', 'sans-serif'],
        as: ['"Noto Sans Bengali"', '"Inter Variable"', 'system-ui', 'sans-serif'],
      },
      boxShadow: { card: 'var(--shadow-card)', pop: 'var(--shadow-pop)', nav: 'var(--shadow-nav)', stack: 'var(--shadow-stack)' },
    },
  },
  plugins: [],
}
