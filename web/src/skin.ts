import type { Me } from './api'

// Appearance preferences beyond the old light/dark toggle, stored on this device only. The business's own look (applyBrand, below) is what a person starts with.
//   transparency  "reduce" swaps the frosted glass for solid panels (the device setting prefers-reduced-transparency does it too)
//   lite          stops the moving background and the grain, and halves the blur (for slow phones)
// glass.css reads three attributes on <html>: data-theme, data-transparency="reduce", data-lite. The background also pauses (data-hidden) in a hidden tab.

const get = (k: string) => { try { return localStorage.getItem(k) } catch { return null } }
const put = (k: string, v: string | null) => { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v) } catch { /* storage blocked: lasts for this visit */ } }
const root = () => document.documentElement

// Dark mode is off: the owner's reference design has one light look. The dark styles stay in the CSS, unused, so it can come back.
export function applyTheme(): boolean { root().dataset.theme = 'light'; dispatchEvent(new Event('laris:theme')); return false }

export const reduceTransparency = () => get('laris.transparency') === 'reduce'
export function setReduceTransparency(on: boolean) { put('laris.transparency', on ? 'reduce' : null); applySkin() }
// Not chosen yet: a weak computer (4 cores or fewer, or 4 GB or less) gets the light look by itself. public/skin.js does the same on the server pages.
const weak = () => typeof navigator !== 'undefined' && ((navigator.hardwareConcurrency || 8) <= 4 || ((navigator as { deviceMemory?: number }).deviceMemory ?? 8) <= 4)
export const liteVisuals = () => (get('laris.lite') ?? (weak() ? '1' : '0')) === '1'
export function setLiteVisuals(on: boolean) { put('laris.lite', on ? '1' : '0'); applySkin() }

export const BACKDROPS = ['ocean', 'aurora', 'graphite', 'sand', 'sunset', 'brand'] as const  // brand: made from the business's colour
export const GLASSES = ['clear', 'white', 'grey', 'smoke', 'champagne', 'ice', 'rose'] as const
export type Backdrop = typeof BACKDROPS[number]
export type Glass = typeof GLASSES[number]
let org: Partial<Me['org']> = {}, saved = org, trying = false  // trying: Settings shows the owner the business's look, whatever they chose for themselves
const pickOf = <T extends string>(list: readonly T[], own: string | null, shop: string | undefined, std: T): T => list.find(x => x === (trying ? null : own)) ?? list.find(x => x === shop) ?? std
export const hasBrand = () => HEX.test(org.brand_color ?? '')
export const backdrop = (): Backdrop => { const b = pickOf(BACKDROPS, get('laris.bg'), org.app_backdrop, 'ocean'); return b === 'brand' && !hasBrand() ? 'ocean' : b }
export const glass = (): Glass => pickOf(GLASSES, get('laris.glass'), org.app_glass, 'white')
export function setBackdrop(b: Backdrop | null) { put('laris.bg', b); applySkin() }   // null: back to the business's
export function setGlass(g: Glass | null) { put('laris.glass', g); applySkin() }
export const ownLook = () => !!(get('laris.bg') || get('laris.glass'))

// ---- the business's colour
const HEX = /^#[0-9a-f]{6}$/i
/** How light a colour is (WCAG relative luminance, 0 to 1), and its parts in linear light. */
const linear = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
const lum = ([r, g, b]: number[]) => 0.2126 * r + 0.7152 * g + 0.0722 * b
export const lightness = (hex: string) => lum(linear(hex))
/** The same hue exactly this light. Text that reads on the standard colour of that lightness reads on this one too, so any brand colour is safe. */
export function tone(hex: string, light: number): number[] {
  const c = linear(hex), l = lum(c)
  const out = light <= l ? c.map(v => v * light / l) : c.map(v => v + (1 - v) * (light - l) / (1 - l))
  return out.map(v => Math.round(255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055)))
}
/** The colours ocean.css and theme.css use in place of the standard ones. The numbers are the lightness of what each one replaces. */
export function brandVars(hex: string): Record<string, string> {
  const css = (l: number) => `rgb(${tone(hex, l).join(' ')})`, ink = (l: number) => (l > 0.179 ? '#06140f' : '#ffffff'), l = lightness(hex)
  return { '--brand': hex, '--brand-hover': `color-mix(in srgb, ${hex} 80%, black)`, '--on-brand': ink(l),
    '--brand-lit': css(Math.max(l, 0.16)), '--on-brand-lit': ink(Math.max(l, 0.16)),   // the open page in the dark menu: never as dark as the menu
    '--brand-soft': css(0.53), '--brand-chrome': tone(hex, 0.044).join(' '),
    '--brand-bg-1': css(0.38), '--brand-bg-2': css(0.127), '--brand-bg-3': css(0.54), '--brand-bg-4': css(0.61), '--brand-bg-0': css(0.0075) }
}
const NAMES = Object.keys(brandVars('#000000'))

/** The business's colour, background, glass and browser icon. Nothing given (signed out) brings the standard look back. Only a strict #rrggbb ever reaches CSS. */
export function applyBrand(now?: Partial<Me['org']>) {
  org = saved = now ?? {}; trying = false
  try { sessionStorage.setItem('laris.look', JSON.stringify({ brand_color: org.brand_color, app_backdrop: org.app_backdrop, app_glass: org.app_glass })) } catch { /* storage blocked: the look comes a moment after the page */ }
  paint()
}
/** Shows a look that is not saved yet; `tryBrand()` puts the saved one back. */
export function tryBrand(look?: Partial<Me['org']>) { org = { ...saved, ...look }; trying = !!look; paint() }

function paint() {
  const vars = hasBrand() ? brandVars(org.brand_color!) : {}, st = root().style
  for (const k of NAMES) if (vars[k]) st.setProperty(k, vars[k]); else st.removeProperty(k)
  applySkin()
  // Favicon from the logo (data URLs only); the stock icon comes back when there is none.
  const link = document.querySelector<HTMLLinkElement>('link[rel~="icon"]') ?? document.head.appendChild(Object.assign(document.createElement('link'), { rel: 'icon' }))
  link.dataset.orig ??= link.getAttribute('href') ?? ''
  if (org.logo_url?.startsWith('data:image/')) link.href = org.logo_url; else if (link.dataset.orig) link.href = link.dataset.orig; else link.removeAttribute('href')
}

function applySkin() {
  const r = root()
  r.dataset.bg = backdrop(); r.dataset.glass = glass()
  if (reduceTransparency() || liteVisuals()) r.dataset.transparency = 'reduce'; else delete r.dataset.transparency
  if (liteVisuals()) r.dataset.lite = ''; else delete r.dataset.lite
}

let started = false
export function initSkin() {
  if (started || typeof document === 'undefined') return
  started = true
  let last = {}
  try { last = JSON.parse(sessionStorage.getItem('laris.look') ?? '{}') ?? {} } catch { /* damaged or blocked */ }
  applyBrand(last)  // what this tab showed before a reload, so the background does not jump
  addEventListener('pointermove', e => {  // feeds the card glow (ocean.css)
    if (root().dataset.lite !== undefined) return
    const c = (e.target as Element).closest?.<HTMLElement>('.card, .oc-card')
    if (c) { const r = c.getBoundingClientRect(); c.style.setProperty('--mx', `${e.clientX - r.left}px`); c.style.setProperty('--my', `${e.clientY - r.top}px`) }
  }, { passive: true })
  const vis = () => { if (document.hidden) root().dataset.hidden = ''; else delete root().dataset.hidden }
  document.addEventListener('visibilitychange', vis); vis()
}
