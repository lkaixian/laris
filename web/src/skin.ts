// Appearance preferences beyond the old light/dark toggle, all stored on this device only:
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

export const BACKDROPS = ['ocean', 'aurora', 'graphite', 'sand', 'sunset'] as const
export const GLASSES = ['clear', 'white', 'grey', 'smoke', 'champagne', 'ice', 'rose'] as const
export type Backdrop = typeof BACKDROPS[number]
export type Glass = typeof GLASSES[number]
export const backdrop = (): Backdrop => BACKDROPS.find(b => b === get('laris.bg')) ?? 'ocean'
export const glass = (): Glass => GLASSES.find(g => g === get('laris.glass')) ?? 'white'
export function setBackdrop(b: Backdrop) { put('laris.bg', b === 'ocean' ? null : b); applySkin() }
export function setGlass(g: Glass) { put('laris.glass', g === 'white' ? null : g); applySkin() }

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
  applySkin()
  addEventListener('pointermove', e => {  // feeds the card glow (ocean.css)
    if (root().dataset.lite !== undefined) return
    const c = (e.target as Element).closest?.<HTMLElement>('.card, .oc-card')
    if (c) { const r = c.getBoundingClientRect(); c.style.setProperty('--mx', `${e.clientX - r.left}px`); c.style.setProperty('--my', `${e.clientY - r.top}px`) }
  }, { passive: true })
  const vis = () => { if (document.hidden) root().dataset.hidden = ''; else delete root().dataset.hidden }
  document.addEventListener('visibilitychange', vis); vis()
}
