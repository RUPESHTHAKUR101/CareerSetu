import Lenis from 'lenis'
import 'lenis/dist/lenis.css'

// Inertial page scrolling. It still moves the page itself, so useScroll, sticky and anchor positions all keep working.
// With reduced motion it never starts, and the helpers below fall back to plain browser scrolling.
let lenis = null

export function startSmoothScroll() {
  if (lenis || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return () => {}
  lenis = new Lenis({ duration: 1.1, easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)), allowNestedScroll: true })
  let frame
  const tick = (time) => { lenis.raf(time); frame = requestAnimationFrame(tick) }
  frame = requestAnimationFrame(tick)
  return () => { cancelAnimationFrame(frame); lenis.destroy(); lenis = null }
}

// Glides to a section. Lenis already honours the page's scroll-padding-top, which keeps it 90px clear of the nav.
export function scrollToId(id) {
  const target = document.getElementById(id)
  if (!target) return
  if (lenis) {
    lenis.resize() // arriving from another page, it may still hold that page's shorter height
    lenis.scrollTo(target)
  }
  else target.scrollIntoView()
}

export function jumpToTop() {
  if (lenis) lenis.scrollTo(0, { immediate: true, force: true })
  else window.scrollTo({ top: 0, behavior: 'instant' })
}

// Glides back to the top (the footer's "Back to top"). Without Lenis the browser scrolls smoothly, or instantly with reduced motion.
export function scrollToTop() {
  if (lenis) lenis.scrollTo(0)
  else window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
}

// Keeps the page still behind the phone menu.
export function lockScroll(locked) {
  if (locked) lenis?.stop()
  else lenis?.start()
}
