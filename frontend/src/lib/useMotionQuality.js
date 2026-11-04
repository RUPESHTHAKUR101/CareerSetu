import { useReducedMotion } from 'framer-motion'

// How much motion this device should get:
//   "reduced"  the visitor asked for reduced motion: opacity fades only (MotionConfig reducedMotion="user" drops
//              transforms), no scroll-linked movement
//   "lite"     a low-end device or data saver: movement without blur, no scroll-linked parallax
//   "full"     everything
function lowEnd() {
  if (typeof navigator === 'undefined') return false
  const cores = navigator.hardwareConcurrency || 8
  const memory = navigator.deviceMemory || 8
  const saveData = navigator.connection?.saveData === true
  return saveData || cores < 4 || memory < 4
}

const LITE = lowEnd()

export function useMotionQuality() {
  const reduce = useReducedMotion()
  if (reduce) return 'reduced'
  return LITE ? 'lite' : 'full'
}
