import { useMemo, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { motion, useScroll, useTransform } from 'framer-motion'
import { ArrowRight, ArrowUp } from 'lucide-react'
import {
  bottomBar, ctaVariant, heroBrandVariant, linkItem, linkStagger, navStagger, riseItem, staggerContainer, withoutBlur,
} from '../lib/motion'
import { useMotionQuality } from '../lib/useMotionQuality'
import { scrollToTop } from '../smoothScroll'

/**
 * @typedef {{ label: string, href: string }} FooterLink
 * @typedef {{ title: string, links: FooterLink[] }} FooterColumn
 * @typedef {{
 *   logoIcon?: import('react').ReactNode,
 *   brandName?: string,
 *   description?: string,
 *   ctaLabel?: string,
 *   ctaHref?: string,
 *   columns?: FooterColumn[],
 *   wordmark?: string,
 *   copyright?: string,
 * }} FooterProps
 */

// The site's own logo mark. The footer is dark in both themes, so it always uses the mark drawn for dark backgrounds.
function LogoMark() {
  return <img src="/logo-mark-dark.png" alt="" width="32" height="32" className="size-8 select-none text-inverse-muted" draggable="false" />
}

// One focus style for the footer: the shared soft ring plus an outline that shows on the inverse surface.
const focusRing = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-inverse-text'
const isExternal = (href) => /^https?:\/\//i.test(href)

function FooterLinkItem({ link }) {
  const cls = `inline-block rounded-sm text-sm font-light leading-5 text-inverse-muted transition-colors duration-200 hover:text-inverse-text ${focusRing}`
  // Internal routes go through the router; placeholders (#) and external links are plain anchors.
  if (link.href.startsWith('/')) return <Link to={link.href} className={cls}>{link.label}</Link>
  if (isExternal(link.href)) return <a href={link.href} target="_blank" rel="noopener noreferrer" className={cls}>{link.label}</a>
  return <a href={link.href} className={cls} onClick={(e) => { if (link.href === '#') e.preventDefault() }}>{link.label}</a>
}

/** @param {FooterProps} props */
export default function Footer({
  logoIcon,
  brandName = 'CareerSetu',
  description,
  ctaLabel,
  ctaHref = '/signup',
  columns,
  wordmark = 'CareerSetu',
  copyright,
}) {
  const { t } = useTranslation()
  const quality = useMotionQuality()
  const footerRef = useRef(null)

  // Defaults follow the chosen language; the brand name and wordmark stay "CareerSetu".
  const text = {
    description: description ?? t('footer.description'),
    ctaLabel: ctaLabel ?? t('footer.cta'),
    copyright: copyright ?? t('footer.copyright', { year: new Date().getFullYear() }),
  }
  const cols = columns ?? [
    { title: t('footer.platform'), links: [
      { label: t('footer.find_jobs'), href: '/jobs' },
      { label: t('footer.resume_builder'), href: '/profile' },
      { label: t('footer.mock_interviews'), href: '#' },
      { label: t('footer.roadmaps'), href: '/roadmap' },
    ] },
    { title: t('footer.company'), links: [
      { label: t('footer.about'), href: '#' },
      { label: t('footer.blog'), href: '#' },
      { label: t('footer.careers'), href: '#' },
      { label: t('footer.contact'), href: '#' },
    ] },
    { title: t('footer.social'), links: [
      { label: 'LinkedIn', href: '#' },
      { label: 'Instagram', href: '#' },
      { label: 'X', href: '#' },
      { label: 'YouTube', href: '#' },
    ] },
    { title: t('footer.legal'), links: [
      { label: t('footer.privacy'), href: '#' },
      { label: t('footer.terms'), href: '#' },
    ] },
  ]

  // "lite" drops the entrance blur; "reduced" keeps plain fades (MotionConfig removes the movement).
  const v = useMemo(() => {
    const all = { staggerContainer, riseItem, ctaVariant, navStagger, linkStagger, linkItem, bottomBar, heroBrandVariant }
    return quality === 'full' ? all : Object.fromEntries(Object.entries(all).map(([k, x]) => [k, withoutBlur(x)]))
  }, [quality])

  // The wordmark drifts up as the footer scrolls in: on its OUTER wrapper, transform only. Off in lite / reduced.
  const { scrollYProgress } = useScroll({ target: footerRef, offset: ['start end', 'end end'] })
  const drift = useTransform(scrollYProgress, [0, 1], [60, 0])
  const parallax = quality === 'full' ? { y: drift } : undefined
  const viewBoxWidth = Math.max(wordmark.length * 90, 400)

  return (
    <footer ref={footerRef} id="footer"
      className="relative z-30 -mt-10 w-full overflow-hidden rounded-t-[32px] border-t border-inverse-border bg-inverse-bg font-sans antialiased sm:rounded-t-[40px] md:rounded-t-[48px]">
      <motion.span aria-hidden="true" className="absolute inset-x-0 top-0 block h-px origin-left bg-inverse-text/40"
        initial={{ scaleX: quality === 'reduced' ? 1 : 0 }} whileInView={{ scaleX: 1 }} viewport={{ once: true }} transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }} />
      <motion.div variants={v.staggerContainer} initial="hidden" whileInView="visible" viewport={{ once: true, amount: 0.1 }}
        className="px-6 pt-12 sm:px-10 sm:pt-16 lg:px-14 lg:pt-16 xl:px-20">
        <div className="mx-auto flex max-w-[1440px] flex-col justify-between gap-10 lg:flex-row lg:gap-16 xl:gap-20">
          <motion.div variants={v.riseItem} className="flex flex-col gap-5 lg:max-w-[240px] xl:max-w-[264px]">
            <Link to="/" aria-label={brandName} className={`flex w-fit items-center gap-2 rounded-sm ${focusRing}`}>
              {logoIcon ?? <LogoMark />}
              <span className="select-none text-lg font-semibold uppercase tracking-wide text-inverse-text">{brandName}</span>
            </Link>
            <p className="whitespace-pre-line text-pretty text-sm font-light leading-6 text-inverse-muted">{text.description}</p>
            <motion.div variants={v.ctaVariant} className="w-fit">
              <motion.span whileTap={{ scale: 0.96 }} className="inline-block rounded-full">
                <Link to={ctaHref}
                  className={`group mt-1 inline-flex w-fit items-center gap-3 rounded-full bg-inverse-cta-bg py-1 pl-5 pr-1 shadow-sm transition-shadow duration-200 hover:shadow-md ${focusRing}`}>
                  <span className="text-sm font-semibold text-inverse-cta-text">{text.ctaLabel}</span>
                  <span className="grid size-10 place-items-center rounded-full bg-inverse-cta-icon-bg">
                    <ArrowRight className="size-4 text-inverse-cta-icon transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
                  </span>
                </Link>
              </motion.span>
            </motion.div>
          </motion.div>

          <motion.nav variants={v.navStagger} aria-label={t('footer.nav_label')} className="grid w-full max-w-[560px] grid-cols-2 gap-x-8 gap-y-10 sm:grid-cols-4">
            {cols.map((col) => (
              <motion.div key={col.title} variants={v.riseItem}>
                <h3 className="text-base font-normal leading-none tracking-wide text-inverse-text">{col.title}</h3>
                <motion.ul variants={v.linkStagger} className="mt-4 flex flex-col gap-3">
                  {col.links.map((link) => (
                    <motion.li key={link.label} variants={v.linkItem}><FooterLinkItem link={link} /></motion.li>
                  ))}
                </motion.ul>
              </motion.div>
            ))}
          </motion.nav>
        </div>

        <motion.div variants={v.bottomBar}
          className="mx-auto mt-12 flex max-w-[1440px] flex-col items-start justify-between gap-4 border-t border-inverse-border pt-6 text-[13px] text-inverse-muted sm:flex-row sm:items-center">
          <p>{text.copyright}</p>
          <button type="button" onClick={scrollToTop}
            className={`group inline-flex min-h-[44px] items-center gap-2 rounded-sm text-inverse-muted transition-colors duration-200 hover:text-inverse-text ${focusRing}`}>
            {t('footer.back_to_top')}
            <ArrowUp className="size-4 transition-transform duration-200 group-hover:-translate-y-0.5" aria-hidden="true" />
          </button>
        </motion.div>
      </motion.div>

      {/* Two layers: the scroll drift on the outer wrapper, the entrance on the svg inside it. The in-view trigger sits on
          this static, untransformed container: on the svg itself it would measure the shifted, clipped wordmark, which on
          narrow screens never reaches the threshold and would stay at opacity 0. */}
      <motion.div initial="hidden" whileInView="visible" viewport={{ once: true, amount: 0.15 }}
        className="relative flex items-end justify-center overflow-hidden px-4 pt-10 sm:px-6 sm:pt-14 md:pt-20">
        <motion.div style={parallax} className="w-full">
          <motion.svg variants={v.heroBrandVariant}
            className="h-auto w-full translate-y-2 select-none md:translate-y-6" viewBox={`0 0 ${viewBoxWidth} 110`}
            preserveAspectRatio="xMidYMid meet" role="img" aria-label={brandName}>
            <text x="50%" y="100%" dominantBaseline="alphabetic" textAnchor="middle" textLength="95%" lengthAdjust="spacing"
              fontSize="160" className="font-semibold" fill="var(--inverse-text)">{wordmark}</text>
          </motion.svg>
        </motion.div>
      </motion.div>
    </footer>
  )
}
