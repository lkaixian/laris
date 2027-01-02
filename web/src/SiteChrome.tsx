import { useRef, useState } from 'react'
import { getAccount, getToken, logout } from './api'
import { Brand } from './ui'
import './landing.css'
import { OWN } from './own'
import { Icon } from './icons'
import type { IconName } from './icons'
import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { SALES, useDesk } from './ContactUs'

// Header and footer shared by the public pages (homepage, pricing, service status).
const C = {
  menu: { en: 'Menu', ms: 'Menu', zh: '菜单', ta: 'பட்டி' },
  sections: { en: 'Sections', ms: 'Bahagian', zh: '页面导航', ta: 'பிரிவுகள்' },
  signIn: { en: 'Sign in', ms: 'Log masuk', zh: '登录', ta: 'உள்நுழை' },
  start: { en: 'Get started', ms: 'Mula sekarang', zh: '开始使用', ta: 'தொடங்குங்கள்' },
  signOut: { en: 'Sign out', ms: 'Log keluar', zh: '退出登录', ta: 'வெளியேறு' },
  open: { en: 'Open LARIS', ms: 'Buka LARIS', zh: '打开 LARIS', ta: 'LARIS ஐத் திற' },
  account: { en: 'Account menu', ms: 'Menu akaun', zh: '账户菜单', ta: 'கணக்கு மெனு' },
  pricing: { en: 'Pricing', ms: 'Harga', zh: '价格', ta: 'விலை' },
  homeL: { en: 'LARIS, home page', ms: 'LARIS, laman utama', zh: 'LARIS，主页', ta: 'LARIS, முகப்புப் பக்கம்' },
  products: { en: 'Our products', ms: 'Produk kami', zh: '我们的产品', ta: 'எங்கள் தயாரிப்புகள்' },
  langL: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  foot: { en: 'LARIS by Solventure Technologies', ms: 'LARIS oleh Solventure Technologies', zh: 'LARIS · Solventure Technologies' },
  footL: { en: 'Footer', ms: 'Pengaki', zh: '页脚', ta: 'அடிக்குறிப்பு' },
  what: { en: 'Quotes, orders, deliveries and payments for small businesses, in one place.', ms: 'Sebut harga, pesanan, penghantaran dan bayaran untuk perniagaan kecil, di satu tempat.', zh: '小企业的报价、订单、送货和收款，集中在一处。', ta: 'சிறு வணிகங்களுக்கான மேற்கோள், ஆர்டர், விநியோகம், கட்டணம், அனைத்தும் ஒரே இடத்தில்.' },
  status: { en: 'Service status', ms: 'Status perkhidmatan', zh: '服务状态', ta: 'சேவை நிலை' },
}

export interface NavItem { id: string; label: Text; href: string }

// Signed in: the username with Open LARIS and Sign out. Signed out: the Sign in button.
function Account() {
  useLang()
  if (!getToken()) return OWN ? <a className="sc-cta" href="#/login">{t(C.signIn)}</a> : <><a className="sc-link" href="#/login">{t(C.signIn)}</a><a className="sc-cta" href="#/register">{t(C.start)}</a></>
  const name = getAccount() ?? 'Account'
  return (
    <details className="relative">
      <summary aria-label={`${t(C.account)}: ${name}`} className="sc-acct cursor-pointer list-none gap-2 [&::-webkit-details-marker]:hidden">
        <span aria-hidden className="grid size-7 place-items-center rounded-full bg-tint text-xs font-bold text-accent">{name[0]?.toUpperCase()}</span>
        <Icon name="down" className="size-4 opacity-70" />
      </summary>
      <div className="card absolute right-0 top-full z-50 mt-1 w-56 p-2 shadow-2">
        <p className="truncate px-3 py-2 text-md font-semibold">{name}</p>
        <a className="sidelink" href="#/home"><Icon name="home" />{t(C.open)}</a>
        {!OWN && <a className="sidelink" href="#/pricing"><Icon name="revenue" />{t(C.pricing)}</a>}
        <button type="button" className="sidelink w-full text-left" onClick={() => { void logout() }}><Icon name="logout" />{t(C.signOut)}</button>
      </div>
    </details>
  )
}

const SOLD = ['#/welcome', '#/pricing', '#/enterprise', '#/developers', '#/community', '#/security', 'https://github.com/larisniaga', '/terms', '/data-deletion']  // not on a business's own server; the same list is in src/sitepage.py
export const kept = (href: string) => !(OWN && SOLD.includes(href))
// Five places. The logo goes to the home page; Product and Community open a panel of tiles; privacy, terms and the rest stay in the footer. NAV in src/sitepage.py is the same list: change both together.
const BAR: NavItem[] = [
  { id: 'home', label: { en: 'Product', ms: 'Produk', zh: '产品', ta: 'தயாரிப்பு' }, href: '#/welcome' },
  { id: 'support', label: { en: 'Community', ms: 'Komuniti', zh: '社区', ta: 'சமூகம்' }, href: '#/support' },
  { id: 'developers', label: { en: 'Developers', ms: 'Pembangun', zh: '开发者', ta: 'உருவாக்குநர்கள்' }, href: '#/developers' },
  { id: 'download', label: { en: 'Downloads', ms: 'Muat turun', zh: '下载', ta: 'பதிவிறக்கு' }, href: '/download' },
  { id: 'pricing', label: C.pricing, href: '#/pricing' },
]
// A business's own server has nothing to sell and no community of its own.
const OWN_BAR: NavItem[] = [
  { id: 'download', label: { en: 'Downloads', ms: 'Muat turun', zh: '下载', ta: 'பதிவிறக்கு' }, href: '/download' },
  { id: 'status', label: { en: 'Status', ms: 'Status', zh: '服务状态', ta: 'நிலை' }, href: '/status' },
  { id: 'help', label: { en: 'Support', ms: 'Sokongan', zh: '支持', ta: 'ஆதரவு' }, href: '#/support' },
]
export const SITE_NAV = OWN ? OWN_BAR : BAR

// What the Product button opens. The same list, in English, is PRODUCTS in src/sitepage.py: change both together.
interface Tile { icon: IconName; to: string; name: Text; line: Text }
export const PRODUCTS: Tile[] = [
  { icon: 'globe', to: '#/product/web', name: { en: 'LARIS on the web', ms: 'LARIS di web', zh: 'LARIS 网页版', ta: 'இணையத்தில் LARIS' }, line: { en: 'Quotes, orders, invoices and payments in your browser', ms: 'Sebut harga, pesanan, invois dan bayaran dalam pelayar anda', zh: '在浏览器中处理报价、订单、发票和付款', ta: 'மேற்கோள், ஆர்டர், விலைப்பட்டியல், கட்டணம்: உங்கள் உலாவியில்' } },
  { icon: 'pencil', to: '#/product/builder', name: { en: 'LARIS Builder', ms: 'LARIS Builder', zh: 'LARIS Builder', ta: 'LARIS Builder' }, line: { en: 'Your website and your forms, made in one place', ms: 'Laman web dan borang anda, dibuat di satu tempat', zh: '在一处制作您的网站和表单', ta: 'உங்கள் இணையதளமும் படிவங்களும், ஒரே இடத்தில்' } },
  { icon: 'store', to: '#/product/shop', name: { en: 'LARIS Websites', ms: 'LARIS Websites', zh: 'LARIS Websites', ta: 'LARIS Websites' }, line: { en: 'Pages with your products, where customers ask for a price', ms: 'Halaman dengan produk anda, tempat pelanggan bertanya harga', zh: '展示您产品的页面，顾客可在此询价', ta: 'உங்கள் பொருட்களுடன் பக்கங்கள்; வாடிக்கையாளர்கள் விலை கேட்கலாம்' } },
  { icon: 'tracker', to: '#/product/forms', name: { en: 'LARIS Forms', ms: 'LARIS Forms', zh: 'LARIS Forms', ta: 'LARIS Forms' }, line: { en: 'Forms for customers; their picks become a quote', ms: 'Borang untuk pelanggan; pilihan mereka menjadi sebut harga', zh: '给顾客填写的表单，所选产品变成报价', ta: 'வாடிக்கையாளர் படிவங்கள்; தேர்வுகள் விலைக்கூறலாகும்' } },
  { icon: 'monitor', to: '#/product/desktop', name: { en: 'LARIS Desktop', ms: 'LARIS Desktop', zh: 'LARIS 桌面版', ta: 'LARIS Desktop' }, line: { en: 'The app for Windows and Linux', ms: 'Aplikasi untuk Windows dan Linux', zh: '适用于 Windows 和 Linux 的应用', ta: 'Windows, Linux க்கான செயலி' } },
  { icon: 'phone', to: '#/product/android', name: { en: 'LARIS for Android', ms: 'LARIS untuk Android', zh: 'LARIS 安卓版', ta: 'Android க்கான LARIS' }, line: { en: 'Jobs, deliveries and customers on your phone', ms: 'Kerja, penghantaran dan pelanggan di telefon anda', zh: '在手机上处理工作、送货和客户', ta: 'வேலைகள், விநியோகம், வாடிக்கையாளர்கள்: உங்கள் தொலைபேசியில்' } },
  { icon: 'server', to: '#/enterprise', name: { en: 'LARIS Enterprise', ms: 'LARIS Enterprise', zh: 'LARIS 企业版', ta: 'LARIS Enterprise' }, line: { en: 'All of LARIS on a server you own', ms: 'Seluruh LARIS pada pelayan milik anda', zh: '在您自己的服务器上运行完整的 LARIS', ta: 'உங்கள் சொந்த சர்வரில் முழு LARIS' } },
  { icon: 'assistant', to: '#/product/ai', name: { en: 'AI tools and API', ms: 'Alat AI dan API', zh: 'AI 工具和 API', ta: 'AI கருவிகள், API' }, line: { en: 'Connect Claude, ChatGPT or your own program', ms: 'Sambungkan Claude, ChatGPT atau program anda sendiri', zh: '连接 Claude、ChatGPT 或您自己的程序', ta: 'Claude, ChatGPT அல்லது உங்கள் சொந்த நிரலை இணைக்கவும்' } },
]

// What the Community button opens. The same list, in English, is COMMUNITY in src/sitepage.py: change both together.
const COMMUNITY: Tile[] = [
  { icon: 'ask', to: '#/forum', name: { en: 'Forum', ms: 'Forum', zh: '论坛', ta: 'மன்றம்' }, line: { en: 'Ask other shops and our team', ms: 'Tanya kedai lain dan pasukan kami', zh: '向其他商家和我们的团队提问', ta: 'மற்ற கடைகளிடமும் எங்கள் குழுவிடமும் கேளுங்கள்' } },
  { icon: 'book', to: '#/support', name: { en: 'Learn', ms: 'Belajar', zh: '学习', ta: 'கற்றுக்கொள்ளுங்கள்' }, line: { en: 'Guides with pictures, and the first steps', ms: 'Panduan bergambar, dan langkah pertama', zh: '图文指南和入门步骤', ta: 'படங்களுடன் வழிகாட்டிகள், முதல் படிகள்' } },
  { icon: 'search', to: '#/problems', name: { en: 'Problems and fixes', ms: 'Masalah dan penyelesaian', zh: '问题与解决方法', ta: 'சிக்கல்களும் தீர்வுகளும்' }, line: { en: 'What a message means and what to do about it', ms: 'Maksud sesuatu mesej dan apa yang perlu dibuat', zh: '各种提示的含义和处理方法', ta: 'ஒரு செய்தியின் பொருளும் என்ன செய்ய வேண்டும் என்பதும்' } },
  { icon: 'team', to: '#/community', name: { en: 'Community Edition', ms: 'Edisi Komuniti', zh: '社区版', ta: 'சமூகப் பதிப்பு' }, line: { en: 'LARIS on your own computer, with the plan you have', ms: 'LARIS pada komputer anda sendiri, dengan pelan yang anda ada', zh: '用现有套餐，在自己的电脑上运行 LARIS', ta: 'உங்கள் திட்டத்துடன், உங்கள் சொந்தக் கணினியில் LARIS' } },
  { icon: 'warn', to: '#/report', name: { en: 'Report a bug', ms: 'Lapor pepijat', zh: '报告错误', ta: 'பிழையைத் தெரிவிக்கவும்' }, line: { en: 'Tell our team. You need no account', ms: 'Beritahu pasukan kami. Tidak perlu akaun', zh: '告诉我们的团队，无需账户', ta: 'எங்கள் குழுவிடம் சொல்லுங்கள். கணக்கு தேவையில்லை' } },
  { icon: 'lock', to: '#/security', name: { en: 'Security reports', ms: 'Laporan keselamatan', zh: '安全报告', ta: 'பாதுகாப்பு அறிக்கைகள்' }, line: { en: 'Found a weakness? Tell us privately', ms: 'Jumpa kelemahan? Beritahu kami secara peribadi', zh: '发现漏洞？请私下告诉我们', ta: 'பலவீனத்தைக் கண்டீர்களா? தனிப்பட்ட முறையில் சொல்லுங்கள்' } },
  { icon: 'activity', to: '/status', name: C.status, line: { en: 'What works right now, and the last 90 days', ms: 'Apa yang berfungsi sekarang, dan 90 hari lepas', zh: '当前运行情况和过去 90 天记录', ta: 'இப்போது எது இயங்குகிறது, கடந்த 90 நாட்கள்' } },
]
const TILES: Record<string, Tile[]> = { home: PRODUCTS, support: COMMUNITY }

// A button whose panel of tiles makes the bar grow: opens on hover with a mouse, on a press or Enter otherwise; Escape or leaving it closes it.
function MenuButton({ x, on, tiles }: { x: NavItem; on: boolean; tiles: Tile[] }) {
  const [open, setOpen] = useState(false), wait = useRef(0)
  const set = (o: boolean, late = 0) => { clearTimeout(wait.current); if (late) wait.current = window.setTimeout(setOpen, late, o); else setOpen(o) }
  return (
    <div className="sc-prod" data-open={open || undefined}
      onPointerEnter={e => { if (e.pointerType === 'mouse') set(true) }} onPointerLeave={e => { if (e.pointerType === 'mouse') set(false, 120) }}
      onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) set(false) }} onKeyDown={e => { if (e.key === 'Escape') set(false) }}>
      <button type="button" className="sc-link" aria-expanded={open} aria-controls={`sc-${x.id}`} aria-current={on ? 'true' : undefined}
        onClick={e => { e.currentTarget.focus(); set((e.nativeEvent as PointerEvent).pointerType === 'mouse' || !open) }}>
        <span>{t(x.label)}</span><Icon name="down" className="sc-chev size-4" /></button>
      <div id={`sc-${x.id}`} className="sc-panel"><div className="sc-grid">
        {tiles.map(p => (
          <a key={p.to} href={p.to} className="sc-item" onClick={() => { set(false); goTo(p.to) }}>
            <span className="sc-ico"><Icon name={p.icon} /></span><span><b>{t(p.name)}</b><small>{t(p.line)}</small></span></a>
        ))}
      </div></div>
    </div>
  )
}
// Pressing a link to the page that is already open changes nothing in the address, so the page is moved here.
export function goTo(href: string) {
  if (href !== location.hash) return
  const at = href.split('?at=')[1]
  if (at) document.getElementById(at)?.scrollIntoView(); else scrollTo(0, 0)
}

export function LangSelect() {
  const [lang] = useLang()
  return (
    <label className="sc-lang"><span className="sr-only">{t(C.langL)}</span>
      <select value={lang} onChange={e => setLang(e.target.value as typeof lang)}>
        {LANGS.map(([l, n]) => <option key={l} value={l} lang={l}>{n}</option>)}
      </select>
    </label>
  )
}

const shut = (el: HTMLElement) => el.closest('.sc-menu')?.removeAttribute('open')

// Floating bar on the ocean. The server pages (/status, /privacy, ...) have the same markup in src/sitepage.py: change both together. The styles of both are web/public/bar.css.
// `active` is the nav id to highlight (aria-current). `onNav` lets the homepage scroll to a section instead of following the link.
export function SiteHeader({ items, active, onNav }: { dark?: boolean; setDark?: (d: boolean) => void; items: NavItem[]; active?: string; onNav?: (id: string) => void }) {
  useLang()
  const link = (x: NavItem, cls: string, icon?: boolean) => (
    <a key={x.id} href={x.href} aria-current={active === x.id ? 'page' : undefined} className={cls}
      onClick={e => { shut(e.currentTarget); if (onNav && x.href.startsWith('#') && !x.href.startsWith('#/')) { e.preventDefault(); onNav(x.id) } }}>
      <span>{t(x.label)}</span>{icon && <Icon name="right" className="size-4 opacity-50" />}</a>
  )
  return (
    <header className="sc-head">
      <div className="sc-bar">
        <a href="#/welcome" aria-label={t(C.homeL)} className="sc-logo" onClick={() => scrollTo(0, 0)}><Brand dark={false} /></a>
        <nav aria-label={t(C.sections)} className="sc-nav">{items.map(x => TILES[x.id] ? <MenuButton key={x.id} x={x} on={active === x.id} tiles={TILES[x.id]} /> : link(x, 'sc-link'))}</nav>
        <div className="sc-right"><LangSelect /><Account /></div>
        <details className="sc-menu">
          <summary aria-label={t(C.menu)}><Icon name="menu" className="sc-open size-5" /><Icon name="close" className="sc-shut size-5" /><span>{t(C.menu)}</span></summary>
          <div className="sc-sheet">
            <nav aria-label={t(C.sections)}>{items.map(x => !TILES[x.id] ? link(x, 'sc-row', true) : (
              <details key={x.id} className="sc-group"><summary>{t(x.label)}<Icon name="down" className="sc-chev size-4" /></summary>
                {TILES[x.id].map(p => <a key={p.to} href={p.to} className="sc-item" onClick={e => { shut(e.currentTarget); goTo(p.to) }}><span className="sc-ico"><Icon name={p.icon} /></span><b>{t(p.name)}</b></a>)}
              </details>
            ))}</nav>
            <div className="sc-sheet-foot"><LangSelect /><Account /></div>
          </div>
        </details>
      </div>
    </header>
  )
}

// Three columns beside the products. The server pages have the same ones, in English, in src/sitepage.py: change both together.
const FOOT: [Text, [string, Text][]][] = [
  [{ en: 'Resources', ms: 'Sumber', zh: '资源', ta: 'வளங்கள்' }, [
    ['#/pricing', C.pricing],
    ['/download', { en: 'Downloads', ms: 'Muat turun', zh: '下载', ta: 'பதிவிறக்கு' }],
    ['#/developers', { en: 'Developers', ms: 'Pembangun', zh: '开发者', ta: 'உருவாக்குநர்கள்' }],
    ['#/community', { en: 'Community Edition', ms: 'Edisi Komuniti', zh: '社区版', ta: 'சமூகப் பதிப்பு' }],
    ['https://github.com/larisniaga', { en: 'GitHub', ms: 'GitHub' }],
    ['#/login', C.signIn],
  ]],
  [{ en: 'Help', ms: 'Bantuan', zh: '帮助', ta: 'உதவி' }, [
    ['#/support', { en: 'Support', ms: 'Sokongan', zh: '支持', ta: 'ஆதரவு' }],
    ['#/problems', { en: 'Problems and fixes', ms: 'Masalah dan penyelesaian', zh: '问题与解决方法', ta: 'சிக்கல்களும் தீர்வுகளும்' }],
    ['#/report', { en: 'Report a problem', ms: 'Lapor masalah', zh: '报告问题', ta: 'சிக்கலைத் தெரிவிக்கவும்' }],
    ['#/security', { en: 'Security reports', ms: 'Laporan keselamatan', zh: '安全报告', ta: 'பாதுகாப்பு அறிக்கைகள்' }],
    ['/status', C.status],
  ]],
  [{ en: 'Legal', ms: 'Undang-undang', zh: '法律', ta: 'சட்டம்' }, [
    ['/privacy', { en: 'Privacy', ms: 'Privasi', zh: '隐私', ta: 'தனியுரிமை' }],
    ['/terms', { en: 'Terms', ms: 'Terma', zh: '条款', ta: 'விதிமுறைகள்' }],
    ['/data-deletion', { en: 'Delete my data', ms: 'Padam data saya', zh: '删除我的数据', ta: 'என் தரவை நீக்கு' }],
  ]],
]

// How to reach us, in small links; the hours are on the Support page. Not on a business's own server: its people ask their own team first.
function FootContact() {
  useLang()
  const d = useDesk()
  return (
    <ul className="sc-foot-contact">
      {d?.telegram && <li><a href={`https://t.me/${d.telegram}?start=support`} target="_blank" rel="noreferrer">Telegram @{d.telegram}</a></li>}
      {d?.whatsapp && <li><a href={`https://wa.me/${d.whatsapp}`} target="_blank" rel="noreferrer">WhatsApp</a></li>}
      <li><a href={`mailto:${SALES}`}>{SALES}</a></li>
    </ul>
  )
}

export function SiteFooter(_: { dark?: boolean }) {
  useLang()
  const cols: [Text, [string, Text][]][] = [...(OWN ? [] : [[C.products, PRODUCTS.map(p => [p.to, p.name])] as [Text, [string, Text][]]]),
    ...FOOT.map(([h, l]) => [h, l.filter(([x]) => kept(x) && !(x === '#/login' && getToken()))] as [Text, [string, Text][]])]
  return (
    <footer className="sc-foot">
      <div className="sc-foot-in">
        <div className="sc-foot-top">
          <div className="sc-foot-brand">
            <a href="#/welcome" aria-label={t(C.homeL)} onClick={() => scrollTo(0, 0)}><img src="/brand/laris-logo-dark.png" alt="LARIS" width={131} height={28} className="h-7 w-auto" /></a>
            <p>{t(C.what)}</p>
            {!OWN && <FootContact />}
          </div>
          <nav aria-label={t(C.footL)} className="sc-foot-cols">
            {cols.map(([h, l]) => <div key={h.en}><h2>{t(h)}</h2><ul>{l.map(([x, n]) => <li key={x}><a href={x} onClick={() => goTo(x)}>{t(n)}</a></li>)}</ul></div>)}
          </nav>
        </div>
        <div className="sc-foot-end"><p>{t(C.foot)} · Johor, Malaysia</p><LangSelect /></div>
      </div>
    </footer>
  )
}
