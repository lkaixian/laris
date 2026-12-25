import { getAccount, getToken, logout } from './api'
import { Brand } from './ui'
import './landing.css'
import { OWN } from './own'
import { Icon } from './icons'
import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'

// Header and footer shared by the public pages (homepage, pricing, service status).
const C = {
  menu: { en: 'Menu', ms: 'Menu', zh: '菜单', ta: 'பட்டி' },
  sections: { en: 'Sections', ms: 'Bahagian', zh: '页面导航', ta: 'பிரிவுகள்' },
  signIn: { en: 'Sign in', ms: 'Log masuk', zh: '登录', ta: 'உள்நுழை' },
  signOut: { en: 'Sign out', ms: 'Log keluar', zh: '退出登录', ta: 'வெளியேறு' },
  open: { en: 'Open LARIS', ms: 'Buka LARIS', zh: '打开 LARIS', ta: 'LARIS ஐத் திற' },
  account: { en: 'Account menu', ms: 'Menu akaun', zh: '账户菜单' },
  pricing: { en: 'Pricing', ms: 'Harga', zh: '价格', ta: 'விலை' },
  langL: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  foot: { en: 'LARIS by SPARK SURGE', ms: 'LARIS oleh SPARK SURGE', zh: 'LARIS · SPARK SURGE 团队' },
  status: { en: 'Service status', ms: 'Status perkhidmatan', zh: '服务状态', ta: 'சேவை நிலை' },
}

export interface NavItem { id: string; label: Text; href: string }

// Signed in: the username with Open LARIS and Sign out. Signed out: the Sign in button.
function Account() {
  useLang()
  if (!getToken()) return <a className="sc-cta" href="#/login">{t(C.signIn)}</a>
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

const SOLD = ['#/welcome', '#/pricing', '#/enterprise', '#/developers', '/terms', '/data-deletion']  // not on a business's own server; the same list is in src/sitepage.py
const kept = (href: string) => !(OWN && SOLD.includes(href))
export const SITE_NAV: NavItem[] = [
  { id: 'home', label: { en: 'Home', ms: 'Utama', zh: '首页', ta: 'முகப்பு' }, href: '#/welcome' },
  { id: 'pricing', label: C.pricing, href: '#/pricing' },
  { id: 'enterprise', label: { en: 'Enterprise', ms: 'Enterprise' }, href: '#/enterprise' },
  { id: 'status', label: { en: 'Status', ms: 'Status', zh: '状态', ta: 'நிலை' }, href: '/status' },
  { id: 'download', label: { en: 'Downloads', ms: 'Muat turun', zh: '下载', ta: 'பதிவிறக்கு' }, href: '/download' },
  { id: 'developers', label: { en: 'Developers', ms: 'Pembangun', zh: '开发者', ta: 'உருவாக்குநர்கள்' }, href: '#/developers' },
  { id: 'support', label: { en: 'Support', ms: 'Sokongan', zh: '支持', ta: 'ஆதரவு' }, href: '#/support' },
  { id: 'privacy', label: { en: 'Privacy', ms: 'Privasi', zh: '隐私', ta: 'தனியுரிமை' }, href: '/privacy' },
].filter(x => kept(x.href))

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

// Floating glass bar on the ocean. The server pages (/status, /privacy, ...) copy this layout in src/sitepage.py: change both together.
// `active` is the nav id to highlight (aria-current). `onNav` lets the homepage scroll to a section instead of following the link.
export function SiteHeader({ items, active, onNav }: { dark?: boolean; setDark?: (d: boolean) => void; items: NavItem[]; active?: string; onNav?: (id: string) => void }) {
  useLang()
  const link = (x: NavItem, cls: string, icon?: boolean) => (
    <a key={x.id} href={x.href} aria-current={active === x.id ? 'page' : undefined} className={cls}
      onClick={e => { e.currentTarget.closest('details')?.removeAttribute('open'); if (onNav && x.href.startsWith('#') && !x.href.startsWith('#/')) { e.preventDefault(); onNav(x.id) } }}>
      <span>{t(x.label)}</span>{icon && <Icon name="right" className="size-4 opacity-50" />}</a>
  )
  return (
    <header className="sc-head">
      <div className="sc-bar">
        <a href="#/welcome" aria-label="LARIS" className="sc-logo"><Brand dark={false} /></a>
        <nav aria-label={t(C.sections)} className="sc-nav">{items.map(x => link(x, 'sc-link'))}</nav>
        <div className="sc-right"><LangSelect /><Account /></div>
        <details className="sc-menu">
          <summary aria-label={t(C.menu)}><Icon name="menu" className="sc-open size-5" /><Icon name="close" className="sc-shut size-5" /><span>{t(C.menu)}</span></summary>
          <div className="sc-sheet">
            <nav aria-label={t(C.sections)}>{items.map(x => link(x, 'sc-row', true))}</nav>
            <div className="sc-sheet-foot"><LangSelect /><Account /></div>
          </div>
        </details>
      </div>
    </header>
  )
}

const FOOT = ([
  ['#/pricing', C.pricing],
  ['#/enterprise', { en: 'Enterprise', ms: 'Enterprise' }],
  ['/status', C.status],
  ['/download', { en: 'Download', ms: 'Muat turun', zh: '下载', ta: 'பதிவிறக்கு' }],
  ['#/support', { en: 'Support', ms: 'Sokongan', zh: '支持', ta: 'ஆதரவு' }],
  ['#/developers', { en: 'Developers', ms: 'Pembangun', zh: '开发者', ta: 'உருவாக்குநர்கள்' }],
  ['#/report', { en: 'Report a problem', ms: 'Lapor masalah', zh: '报告问题', ta: 'சிக்கலைத் தெரிவிக்கவும்' }],
  ['/privacy', { en: 'Privacy', ms: 'Privasi', zh: '隐私', ta: 'தனியுரிமை' }],
  ['/terms', { en: 'Terms', ms: 'Terma', zh: '条款', ta: 'விதிமுறைகள்' }],
  ['/data-deletion', { en: 'Delete my data', ms: 'Padam data saya', zh: '删除我的数据', ta: 'என் தரவை நீக்கு' }],
] as [string, Text][]).filter(([h]) => kept(h))

export function SiteFooter(_: { dark?: boolean }) {
  useLang()
  return (
    <footer className="sc-foot">
      <div className="sc-foot-in">
        <a href="#/welcome" aria-label="LARIS" className="sc-logo"><img src="/brand/laris-logo-dark.png" alt="LARIS" width={131} height={28} className="h-7 w-auto" /></a>
        <nav aria-label="Footer" className="sc-foot-links">
          {FOOT.map(([h, l]) => <a key={h} href={h}>{t(l)}</a>)}
          {!getToken() && <a href="#/login">{t(C.signIn)}</a>}
        </nav>
        <p className="sc-small">{t(C.foot)} · Johor, Malaysia</p>
      </div>
    </footer>
  )
}
