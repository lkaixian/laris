// Mock mode for the website (src/api/websites.py). SAMPLE products and drawings only; the rules are tested against the real API.
import type { ShopInfo } from './OnlineShop'
import type { SiteData } from './builder/SiteParts'
import { linkName } from './shopLogic'
import type { ShopLook, SiteDraft, SitePage } from './shopLogic'

const art = (label: string, c: string) => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"><rect width="400" height="300" fill="#f1f1ee"/><rect x="60" y="70" width="280" height="160" rx="10" fill="${c}"/><text x="200" y="162" font-family="sans-serif" font-size="30" font-weight="700" fill="#fff" text-anchor="middle">${label}</text></svg>`)}`
const P = (id: string, description: string, category: string, sizes: string[], c: string | null) => ({ id, description, category, sizes, image: c && art(description.split(' ')[1], c) })
const products = [
  P('s1', 'Vinyl banner', 'Banners', ['3x6 ft', '4x8 ft'], '#1f6f8b'), P('s2', 'Mesh banner', 'Banners', ['4x8 ft'], '#99582a'), P('s3', 'Acrylic signboard', 'Signs', ['2x4 ft'], '#3a5a40'),
  P('s4', 'Lightbox sign', 'Signs', ['2x3 ft', '3x4 ft'], '#7b2d43'), P('s5', 'Name cards', 'Print', ['90x54 mm'], '#33415c'), P('s6', 'Sticker sheet', 'Print', ['A3', 'A4'], '#8a5a00'), P('s7', 'T-shirt printing', 'Print', ['S', 'M', 'L', 'XL'], null),
]
const look: ShopLook = { font: 'modern', corners: 'soft', products: 'grid', header: 'left' }
const D = (id: string, en: string, ms: string, zh: string, background: string, text: string, accent: string, l: Partial<ShopLook> = {}) => ({ id, name: { en, ms, zh }, colors: { background, text, accent }, look: { ...look, ...l } })
const contact = { phone: '012-345 6789', email: 'hello@example.test', address: '12 Jalan Contoh, 81100 Johor Bahru', hours: '' }
const T = (en: string, ms: string, zh: string) => ({ en, ms, zh })
const about = [{ type: 'heading', text: T('About us', 'Tentang kami', '关于我们') }, { type: 'text', text: '' }]
const gallery = { type: 'gallery', title: T('Our work', 'Hasil kerja kami', '我们的作品'), pictures: [] }
const faq = { type: 'faq', title: T('Questions customers ask', 'Soalan pelanggan', '常见问题'), items: [{ q: '', a: '' }] }
const list = { type: 'products', title: T('Our products', 'Produk kami', '我们的产品'), category: null, items: [] }
const page = (id: string, name: unknown, address: string, blocks: unknown[]) => ({ id, name, address, place: 'menu', description: '', blocks }) as unknown as SitePage
const first: SiteDraft = {
  show_logo: false, colors: null, tagline: 'Signs and banners made in Johor Bahru', notice: '', search: true, look, cover: null, description: '', footer: '', blocks: [
    { type: 'products', title: 'Our products', category: null, items: [] },
    { type: 'columns', title: 'Why customers choose us', items: [{ picture: '', title: 'Made here', text: 'We print and weld in our own workshop.' }, { picture: '', title: 'Ready in 3 days', text: 'Most banners leave us within three working days.' }, { picture: '', title: 'We install', text: 'Inside Johor Bahru, by our own team.' }] },
    { type: 'button', text: 'Chat with us on WhatsApp', action: 'whatsapp' }],
  pages: [page('about123', 'About us', 'about', [{ type: 'text', text: 'A small workshop that makes signs for shops.' }, { type: 'faq', title: 'Questions customers ask', items: [{ q: 'Do you install signboards?', a: 'Yes, inside Johor Bahru. Tell us the address when you ask for a price.' }, { q: 'What file do you need?', a: 'A PDF or a clear photo of your design.' }] }]),
    page('contact1', 'Contact', 'contact', [{ type: 'contact', ...contact }, { type: 'hours', title: 'Opening hours', items: [{ days: 'Monday to Saturday', time: '9 am to 6 pm' }], note: 'Closed on public holidays.' }])],
}
let live: SiteDraft | null = first
let points: { number: number; name: string; at: string; by: string; draft: SiteDraft }[] = [{ number: 1, name: '', at: new Date(Date.now() - 86_400_000).toISOString(), by: 'SAMPLE Owner', draft: first }]
const QR = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#fff"/><path d="M1 1h3v3H1zM6 1h3v3H6zM1 6h3v3H1zM6 6h1v1H6zM8 8h1v1H8z"/></svg>'
const free = () => new URLSearchParams(location.search).get('licence') === 'free'
let shop: Omit<SiteData, 'changed' | 'published' | 'most_pages' | 'own_site'> = {
  open: true, address: null, slug: 'sample-signs', qr: null, preview: null, updated_at: null, web_form: true, banner: null, categories: ['Banners', 'Print', 'Signs'], business: 'SAMPLE Signage Workshop', logo_url: '/brand/laris-mark.png', contact, products, draft: first,
  forms: [{ id: 'f1', title: 'SAMPLE Banner order', ready: true }, { id: 'f2', title: 'SAMPLE Feedback', ready: false }],
  websites: [{ id: 'shop', name: T('Shop, three pages', 'Kedai, tiga halaman', '店铺（三页）'), blocks: [list, { type: 'button', text: T('Ask for a price', 'Minta harga', '询价'), action: 'page', page: 'contact1' }], pages: [page('about123', T('About us', 'Tentang kami', '关于我们'), 'about', [{ type: 'text', text: '' }]), page('contact1', T('Contact', 'Hubungi', '联系我们'), 'contact', [{ type: 'contact', ...contact }])] }],
  designs: [D('fresh', 'Fresh', 'Segar', '清新', '#ffffff', '#14211b', '#0b6b4a'), D('harbour', 'Harbour', 'Pelabuhan', '海港', '#f5f9fc', '#12263a', '#0b5cad', { header: 'centre' }), D('clay', 'Clay', 'Tanah liat', '陶土', '#fffaf3', '#33231a', '#a3400f', { corners: 'round', products: 'large' }),
    D('heritage', 'Heritage', 'Warisan', '传统', '#fbf8f1', '#2a2620', '#7a2e2e', { font: 'classic', corners: 'square', header: 'centre' }), D('bright', 'Bright', 'Ceria', '明亮', '#ffffff', '#1f1633', '#b3246b', { corners: 'round' }), D('night', 'Night', 'Malam', '夜色', '#14181b', '#f2f5f4', '#5fd0a0'), D('plain', 'Plain', 'Ringkas', '简约', '#ffffff', '#111111', '#111111', { corners: 'square', products: 'list' })],
  templates: [{ id: 'catalogue', name: T('Product catalogue', 'Katalog produk', '产品目录'), blocks: [list, { type: 'contact', ...contact }] }, { id: 'services', name: T('Services and past work', 'Servis dan hasil kerja', '服务与作品'), blocks: [...about, gallery, faq, { type: 'contact', ...contact }] },
    { id: 'full', name: T('Full page', 'Halaman penuh', '完整页面'), blocks: [...about, list, gallery, faq, { type: 'contact', ...contact }] }],
}
let n = 0
let site: object | null = null
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
const info = (): ShopInfo => ({ enabled: shop.open, items: products.length, slug: shop.slug, web_form: shop.web_form })
const state = () => ({ ...shop, address: shop.open ? `${location.origin}/shop/${shop.slug ?? 'kJ3x9'}/` : null, qr: shop.open ? QR : null, changed: !same(shop.draft, live), published: !!live, most_pages: free() ? 1 : null, own_site: !!(site as { live?: boolean } | null)?.live })
const names = (d: SiteDraft) => new Map([['home', { name: '', is: d.blocks as unknown }], ...d.pages.map(p => [p.id, { name: p.name, is: p as unknown }] as const)])
const versions = () => ({ current: [...points].reverse().find(x => same(x.draft, shop.draft))?.number ?? null, versions: points.map((x, i) => {
  const [was, now] = [points[i - 1] && names(points[i - 1].draft), names(x.draft)]
  return { number: x.number, name: x.name, at: x.at, by: x.by, published_at: same(x.draft, live) ? x.at : null, live: same(x.draft, live), added: was ? [...now].filter(([k]) => !was.has(k)).map(([, v]) => v.name) : [], removed: was ? [...was].filter(([k]) => !now.has(k)).map(([, v]) => v.name) : [],
    changed: was ? [...now].filter(([k, v]) => was.has(k) && !same(was.get(k)!.is, v.is)).map(([, v]) => v.name) : [], moved: false, other: false }
}).reverse() })
const point = (name: string) => { const last = points.at(-1); if (last && same(last.draft, shop.draft)) { if (name) last.name = name } else points.push({ number: (last?.number ?? 0) + 1, name, at: new Date().toISOString(), by: 'SAMPLE Owner', draft: shop.draft }) }
function website(method: string, p: string, body: Record<string, unknown>): unknown {
  if (p.startsWith('/website/versions')) {
    const n = Number(p.split('/')[3])
    if (method === 'GET' && n) return { draft: points.find(x => x.number === n)!.draft }
    if (method === 'POST') point(String(body.name))
    if (method === 'DELETE') points = points.filter(x => x.number !== n)
    return versions()
  }
  if (p === '/website/publish') { point(''); live = shop.draft }
  else if (p === '/website/preview') shop = { ...shop, preview: body.on ? `${location.origin}/shop/p-sample-draft/` : null }
  else if (p === '/website/address') shop = { ...shop, slug: body.slug as string | null }
  else if (method === 'PUT') shop = { ...shop, draft: body.draft as SiteDraft }
  return state()
}
/** What the public page gets: the website as it is published. */
function shown(address: string) {
  const d = live ?? { ...first, blocks: [], pages: [] }, page = d.pages.find(x => x.address === address) ?? null, all = [d.blocks, ...d.pages.map(x => x.blocks)].flat(), who = all.find(x => x.type === 'contact')
  return { ...d, business: shop.business, items: products.map(x => ({ ...x, picture: false })), enquiry_url: '#', logo_url: d.show_logo ? shop.logo_url : null, banner: null, page, phone: who?.type === 'contact' ? who.phone : '',
    blocks: (page?.blocks ?? d.blocks).filter(b => b.type !== 'form').map(b => b.type === 'links' ? { ...b, links: b.links.map(url => ({ url, name: linkName(url) ?? url })) } : b) }
}
export function mockShop(method: string, p: string, body: Record<string, unknown>): unknown {
  if (p.startsWith('/website')) return website(method, p, body)
  if (p.startsWith('/shop/site')) {
    if (method === 'PUT' || p.endsWith('/live')) site = { live: p.endsWith('/live') && !!body.live, shop_open: shop.open, preview: '#sample-preview', address: '/shop/sample-signs/', files: 12, bytes: 820_000, uploaded_at: new Date().toISOString(), notes: { left_out: ['contact.php'], outside: ['fonts.example.com'], no_enquiry: true } }
    if (method === 'DELETE') site = null
    return { site, pages: free() ? 1 : null }
  }
  if (p.startsWith('/public/shop/')) return shown('')
  if (p === '/shop/pictures') return { id: `mock-${++n}` }
  if (p === '/settings/shop') shop = { ...shop, open: !!body.enabled }
  return info()
}
