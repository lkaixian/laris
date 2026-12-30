// The storefront's data and the small decisions about it, without any screen code (tests: shopLogic.test.ts).
export interface ShopColors { background: string; text: string; accent: string }
export interface ShopLook { font: 'modern' | 'classic'; corners: 'square' | 'soft' | 'round'; products: 'grid' | 'list' | 'large'; header: 'left' | 'centre' | 'cover' }
export type ShopBlock =
  | { type: 'heading'; text: string } | { type: 'text'; text: string } | { type: 'banner' }
  | { type: 'products'; title: string; category: string | null; items?: string[] }
  | { type: 'image'; picture: string; title: string; text: string; side: 'left' | 'right' | 'full' }
  | { type: 'gallery'; title: string; pictures: string[] }
  | { type: 'faq'; title: string; items: { q: string; a: string }[] }
  | { type: 'button'; text: string; action: 'enquire' | 'whatsapp' | 'products' }
  | { type: 'contact'; phone: string; email: string; address: string; hours: string }
export interface ShopItem { id: string; description: string; sizes: string[]; category: string | null; picture: boolean }

export const DEFAULT_COLORS: ShopColors = { background: '#ffffff', text: '#14211b', accent: '#0b6b4a' }

/** A Malaysian number written any usual way, as WhatsApp wants it. */
export const waNumber = (phone: string) => phone.replace(/\D/g, '').replace(/^00/, '').replace(/^(60)?0/, '60')  // also 0060 12..., and +60 012... (the 0 is only for calls inside Malaysia)

/** The products a block shows: hand-picked ones in their own order, else one category, else all. */
export const blockItems = <T extends { id: string; category: string | null }>(items: T[], b: { category: string | null; items?: string[] }): T[] =>
  b.items?.length ? b.items.flatMap(id => items.find(x => x.id === id) ?? []) : items.filter(x => !b.category || x.category === b.category)

export const matching = <T extends { description: string; sizes: string[]; category: string | null }>(items: T[], word: string, category: string): T[] => {
  const w = word.trim().toLowerCase()
  return items.filter(x => (!category || x.category === category) && (!w || [x.description, x.category, ...x.sizes].some(v => v?.toLowerCase().includes(w))))
}

const rgb = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16))
const light = (hex: string) => { const [r, g, b] = rgb(hex).map(v => v / 255).map(v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b }
/** WCAG 2 contrast ratio of two #rrggbb colours, the same sum the server does. */
export const contrast = (a: string, b: string) => { const [lo, hi] = [light(a), light(b)].sort((x, y) => x - y); return (hi + 0.05) / (lo + 0.05) }
export const LEAST = 4.5
/** The same colour made darker or lighter, just enough to read on the background. */
export function readable(color: string, background: string): string {
  if (contrast(color, background) >= LEAST) return color
  const end = contrast('#000000', background) >= contrast('#ffffff', background) ? 0 : 255
  for (let k = 0.05; k < 1; k += 0.05) {
    const c = '#' + rgb(color).map(v => Math.round(v + (end - v) * k).toString(16).padStart(2, '0')).join('')
    if (contrast(c, background) >= LEAST) return c
  }
  return end ? '#ffffff' : '#000000'
}

/** What still has to be done before a section can be shown, or null. */
export type Missing = 'text' | 'picture' | 'pictures' | 'answers' | 'phone' | 'form' | null
export function missing(b: ShopBlock, all: ShopBlock[], has: { banner: boolean; form: boolean }): Missing {
  switch (b.type) {
    case 'heading': case 'text': return b.text.trim() ? null : 'text'
    case 'banner': return has.banner ? null : 'picture'
    case 'image': return b.picture ? null : 'picture'
    case 'gallery': return b.pictures.length ? null : 'pictures'
    case 'faq': return b.items.length && b.items.every(x => x.q.trim() && x.a.trim()) ? null : 'answers'
    case 'button':
      if (!b.text.trim()) return 'text'
      if (b.action === 'whatsapp' && !all.some(x => x.type === 'contact' && x.phone.trim())) return 'phone'
      return b.action === 'enquire' && !has.form ? 'form' : null
    default: return null
  }
}
/** Whether that stops the page from being saved (a button without its form is only left out of the page). */
/** Whether a customer finds any way to ask: the form, or a contact section with something in it. */
export const canReach = (form: boolean, blocks: ShopBlock[]) => form || blocks.some(b => b.type === 'contact' && !!(b.phone || b.email || b.address))

export const stopsSave = (m: Missing) => m !== null && m !== 'form'

/** Array.prototype.splice on a copy (toSpliced is missing from phones a few years old). */
export const spliced = <T,>(list: T[], at: number, del: number, ...add: T[]): T[] => { const n = list.slice(); n.splice(at, del, ...add); return n }
export const moved = <T,>(list: T[], from: number, to: number): T[] => spliced(spliced(list, from, 1), to, 0, list[from])

/** A starter page holds some texts in four languages: take one. */
export function inLanguage(v: unknown, pick: (x: { en: string; ms: string }) => string): unknown {
  if (Array.isArray(v)) return v.map(x => inLanguage(x, pick))
  if (!v || typeof v !== 'object') return v
  if ('en' in v && 'ms' in v) return pick(v as { en: string; ms: string })
  return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, inLanguage(x, pick)]))
}

export const cleanSlug = (v: string) => v.split('@')[0].toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-/, '').slice(0, 40)
export const slugOk = (v: string) => !v || /^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$/.test(v)
