// Every duration and easing comes from here, so the app moves in one rhythm.
export const DURATION = { fast: 120, base: 200, slow: 320, long: 600, score: 1400 }
export const EASE = { out: [0.22, 1, 0.36, 1], inOut: [0.65, 0, 0.35, 1] }

// Shared motion variants. Entrances only animate opacity, transform and a one-time blur that is removed at rest
// (transitionEnd: filter none), so text is crisp once it lands. Scroll-linked movement always goes on an outer wrapper
// and entrance variants on the element inside it, so the two never animate the same property on the same element.

const spring = (duration) => ({ type: 'spring', duration, bounce: 0 })

// ── Footer ──────────────────────────────────────────────────────────────────
// Wraps the top area: children enter one after another.
export const staggerContainer = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { staggerChildren: 0.09, delayChildren: 0.05 } },
}

// The brand block and each link column.
export const riseItem = {
  hidden: { opacity: 0, y: 18, filter: 'blur(6px)' },
  visible: { opacity: 1, y: 0, filter: 'blur(0px)', transition: spring(0.6), transitionEnd: { filter: 'none' } },
}

// The call to action, inside the brand block.
export const ctaVariant = {
  hidden: { opacity: 0, y: 10, filter: 'blur(4px)' },
  visible: { opacity: 1, y: 0, filter: 'blur(0px)', transition: spring(0.5), transitionEnd: { filter: 'none' } },
}

// The grid of columns.
export const navStagger = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { staggerChildren: 0.07, delayChildren: 0.02 } },
}

// Each column's list, and each link in it.
export const linkStagger = { hidden: {}, visible: { transition: { staggerChildren: 0.04 } } }
export const linkItem = {
  hidden: { opacity: 0, y: 5 },
  visible: { opacity: 1, y: 0, transition: spring(0.4) },
}

// The copyright row.
export const bottomBar = {
  hidden: { opacity: 0, y: 8 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1], delay: 0.3 } },
}

// The giant wordmark: last in the sequence, rising and sharpening.
export const heroBrandVariant = {
  hidden: { opacity: 0, y: 40, filter: 'blur(12px)' },
  visible: { opacity: 1, y: 0, filter: 'blur(0px)', transition: spring(1.1), transitionEnd: { filter: 'none' } },
}

// "lite" quality: the same movement without the blur (blur is the expensive part on low-end phones).
export function withoutBlur(variants) {
  const strip = (state) => {
    if (!state || typeof state !== 'object') return state
    const { filter, transitionEnd, ...rest } = state // eslint-disable-line no-unused-vars
    return rest
  }
  return Object.fromEntries(Object.entries(variants).map(([k, v]) => [k, strip(v)]))
}
