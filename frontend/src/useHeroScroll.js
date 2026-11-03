import { useState } from 'react'
import { useMotionValue, useMotionValueEvent, useReducedMotion, useScroll, useTransform } from 'framer-motion'
import { useMedia } from './hooks'

// All the hero's scroll-linked values in one place, driven by how far the next section has come up over it:
// 0 when its top reaches the bottom of the screen, 1 when it reaches the top. These belong on an outer layer: the
// elements inside keep their entrance animations, so the two never fight over the same property.
export function useHeroScroll(nextRef) {
  const reduce = useReducedMotion()
  const wide = useMedia('(min-width: 768px)')
  const { scrollYProgress } = useScroll({ target: nextRef, offset: ['start end', 'start start'] })
  const still = useMotionValue(0)
  // With reduced motion the value never moves, so every effect below rests at its starting point.
  const progress = reduce ? still : scrollYProgress
  // True once the page has left the top: the hero's looping animations rest then, so scrolling has the machine to itself.
  const { scrollY } = useScroll()
  const [quiet, setQuiet] = useState(false)
  useMotionValueEvent(scrollY, 'change', (y) => setQuiet(y > 1))
  // True once the next section has fully covered the hero, when nothing here is moving any more.
  const [covered, setCovered] = useState(false)
  useMotionValueEvent(scrollYProgress, 'change', (p) => setCovered(p >= 1))
  // Phones get half the movement.
  const far = wide ? 1 : 0.5

  const move = (range, to) => useTransform(progress, range, [0, to * far])
  const fade = (range) => useTransform(progress, range, [1, 0])

  return {
    progress,
    reduce,
    quiet,
    covered,
    background: { scale: useTransform(progress, [0, 1], [1, 1.12]), y: useTransform(progress, [0, 1], ['0%', `${8 * far}%`]) },
    shade: { opacity: useTransform(progress, [0, 1], [0, 0.55]) },
    // Text only moves and fades: blurring or scaling it made it look soft as soon as the page moved.
    column: { y: move([0, 1], -80) },
    badge: { opacity: fade([0, 0.25]) },
    line1: { y: move([0.05, 0.45], -60), opacity: fade([0.05, 0.45]) },
    line2: { y: move([0.1, 0.5], -30), opacity: fade([0.1, 0.5]) },
    subtitle: { opacity: fade([0.15, 0.5]) },
    actions: {
      y: move([0.25, 0.6], -20),
      opacity: fade([0.25, 0.6]),
      pointerEvents: useTransform(progress, (p) => (p > 0.55 ? 'none' : 'auto')),
    },
    // The first thing to leave: the note and the sign-in link under the buttons.
    note: {
      y: move([0, 0.2], 24),
      opacity: fade([0, 0.2]),
      pointerEvents: useTransform(progress, (p) => (p > 0.18 ? 'none' : 'auto')),
    },
    scene: { y: move([0, 1], -60), opacity: fade([0.1, 0.6]) },
    indicator: {
      opacity: fade([0, 0.08]),
      pointerEvents: useTransform(progress, (p) => (p > 0.07 ? 'none' : 'auto')),
    },
    // The section itself settles into place as it covers the hero.
    card: {
      scale: useTransform(progress, [0, 1], [0.96, 1]),
      borderTopLeftRadius: useTransform(progress, [0, 1], ['2.5rem', '1.5rem']),
      borderTopRightRadius: useTransform(progress, [0, 1], ['2.5rem', '1.5rem']),
    },
  }
}
