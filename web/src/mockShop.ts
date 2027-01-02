// Mock mode for the online shop (src/api/customer.py). SAMPLE products and drawings only; the rules are tested against the real API.
import type { ShopData } from './ShopStudio'
import type { ShopLook } from './shopLogic'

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
let shop: ShopData = {
  enabled: true, path: '/#/shop/sample-signs', slug: 'sample-signs', items: products.length, web_form: true, banner: null, categories: ['Banners', 'Print', 'Signs'], business: 'SAMPLE Signage Workshop', logo_url: '/brand/laris-mark.png', contact, products,
  qr: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#fff"/><path d="M1 1h3v3H1zM6 1h3v3H6zM1 6h3v3H1zM6 6h1v1H6zM8 8h1v1H8z"/></svg>',
  page: { show_logo: false, colors: null, tagline: 'Signs and banners made in Johor Bahru', notice: '', search: true, look, blocks: [
    { type: 'products', title: 'Our products', category: null, items: [] },
    { type: 'faq', title: 'Questions customers ask', items: [{ q: 'Do you install signboards?', a: 'Yes, inside Johor Bahru. Tell us the address when you ask for a price.' }, { q: 'What file do you need?', a: 'A PDF or a clear photo of your design.' }] },
    { type: 'button', text: 'Chat with us on WhatsApp', action: 'whatsapp' }, { type: 'contact', ...contact, hours: 'Mon to Sat, 9 am to 6 pm' }] },
  designs: [D('fresh', 'Fresh', 'Segar', '清新', '#ffffff', '#14211b', '#0b6b4a'), D('harbour', 'Harbour', 'Pelabuhan', '海港', '#f5f9fc', '#12263a', '#0b5cad', { header: 'centre' }), D('clay', 'Clay', 'Tanah liat', '陶土', '#fffaf3', '#33231a', '#a3400f', { corners: 'round', products: 'large' }),
    D('heritage', 'Heritage', 'Warisan', '传统', '#fbf8f1', '#2a2620', '#7a2e2e', { font: 'classic', corners: 'square', header: 'centre' }), D('bright', 'Bright', 'Ceria', '明亮', '#ffffff', '#1f1633', '#b3246b', { corners: 'round' }), D('night', 'Night', 'Malam', '夜色', '#14181b', '#f2f5f4', '#5fd0a0'), D('plain', 'Plain', 'Ringkas', '简约', '#ffffff', '#111111', '#111111', { corners: 'square', products: 'list' })],
  templates: [{ id: 'catalogue', name: T('Product catalogue', 'Katalog produk', '产品目录'), blocks: [list, { type: 'contact', ...contact }] }, { id: 'services', name: T('Services and past work', 'Servis dan hasil kerja', '服务与作品'), blocks: [...about, gallery, faq, { type: 'contact', ...contact }] },
    { id: 'full', name: T('Full page', 'Halaman penuh', '完整页面'), blocks: [...about, list, gallery, faq, { type: 'contact', ...contact }] }],
}
let n = 0
let site: object | null = null
export function mockShop(method: string, p: string, body: Record<string, unknown>): unknown {
  if (p.startsWith('/shop/site')) {
    if (method === 'PUT' || p.endsWith('/live')) site = { live: p.endsWith('/live') && !!body.live, shop_open: shop.enabled, preview: '#sample-preview', address: '/shop/sample-signs/', files: 12, bytes: 820_000, uploaded_at: new Date().toISOString(), notes: { left_out: ['contact.php'], outside: ['fonts.example.com'], no_enquiry: true } }
    if (method === 'DELETE') site = null
    return { site, pages: new URLSearchParams(location.search).get('licence') === 'free' ? 1 : null }
  }
  if (p.startsWith('/public/shop/')) return { business: shop.business, items: products.map(x => ({ ...x, picture: false })), enquiry_url: '#', logo_url: shop.page.show_logo ? shop.logo_url : null, banner: shop.banner, ...shop.page }
  if (p === '/shop/pictures') return { id: `mock-${++n}` }
  if (p === '/settings/shop') shop = { ...shop, enabled: !!body.enabled, path: body.enabled ? `/#/shop/${shop.slug}` : null }
  if (p === '/settings/shop-page' && method === 'PUT') { const { slug, banner, ...page } = body as unknown as ShopData['page'] & { slug: string | null; banner?: string | null }; shop = { ...shop, slug, page, ...(banner === undefined ? {} : { banner }) } }
  return shop
}
