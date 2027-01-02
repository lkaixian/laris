import { useLicense } from './Licence'
import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, ReactNode } from 'react'
import { MOCK, can, canOpen, getToken, issuerOn, logout, canUpload } from './api'
import { Palette } from './Palette'
import { LookPicker } from './LookPicker'
import { RoleMenu } from './RoleMenu'
import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { tx, txOr } from './strings'
import { hasGuide, startGuide } from './guideOpen'
import { useShowTutorialButton } from './helpPrefs'
import type { Me, Role } from './api'
import { Avatar, Brand, OrgMark, Skeleton, focusTop, useFetch } from './ui'
import { Icon } from './icons'
import { PlanBadge, planName } from './PlanBadge'
import type { IconName } from './icons'
import { useToast } from './Toast'
import { licenceOn } from './Licence'
import { articleForNav } from './help/articles'
import { startTour } from './Tour'
import { NAV_HINTS } from './navHints'
import { groupOf, isOpen, read as readFolds, save as saveFolds } from './navGroups'
import { OWN } from './own'
import type { Folds } from './navGroups'

const NEW_QUOTE: Text = { en: 'New quote', ms: 'Sebut harga baharu', zh: '新建报价', ta: 'புதிய மேற்கோள்' }

/*
  App shell: grouped sidebar (>= md, collapsible to icons), top bar + slide-over drawer (< md), header with org mark,
  global search, theme toggle, role picker (demo only) and user menu. Pages render as `children` inside <main id="main">.

  ADD A NAV ITEM: add { key, label, icon, when? } to a group in NAV below. `key` is the hash route (#/key); it must also
  exist in PAGES in App.tsx. Access follows canOpen(key, owner) from api.ts, so a user never sees what they cannot open.
  `when` is for extra rules that depend on /api/me (see 'catalog').
*/
const SH = {
  skip: { en: 'Skip to content', ms: 'Langkau ke kandungan', zh: '跳到正文', ta: 'உள்ளடக்கத்துக்குச் செல்' },
  sidebar: { en: 'Sidebar', ms: 'Bar sisi', zh: '侧边栏', ta: 'பக்கப்பட்டி' },
  home: { en: 'LARIS home', ms: 'Laman utama LARIS', zh: 'LARIS 首页', ta: 'LARIS முகப்பு' },
  expand: { en: 'Expand menu', ms: 'Kembangkan menu', zh: '展开菜单', ta: 'மெனுவை விரி' },
  collapse: { en: 'Collapse menu', ms: 'Kuncupkan menu', zh: '收起菜单', ta: 'மெனுவைச் சுருக்கு' },
  open: { en: 'Open menu', ms: 'Buka menu', zh: '打开菜单', ta: 'மெனுவைத் திற' },
  menu: { en: 'Menu', ms: 'Menu', zh: '菜单', ta: 'மெனு' },
  close: { en: 'Close menu', ms: 'Tutup menu', zh: '关闭菜单', ta: 'மெனுவை மூடு' },
  fold: { en: 'Fold {0}', ms: 'Lipat {0}', zh: '收起{0}', ta: '{0} ஐ மூடு' },
  unfold: { en: 'Show {0}', ms: 'Tunjuk {0}', zh: '展开{0}', ta: '{0} ஐக் காட்டு' },
} satisfies Record<string, Text>
export interface NavItem { key: string; label: string; icon: IconName; when?: (me?: Me) => boolean; badge?: 'review' | 'stale' | 'asking'; href?: string }
// Grouped by what an owner is looking for: today's work, selling, money, buying, then settings; rarely used pages are under Advanced.
// A badge counts what is waiting: Approvals = things a person must check or approve, Cost changes = quotes whose cost has moved, Enquiries = customers nobody has answered.
export const NAV: { label: string; items: NavItem[] }[] = [
  { label: 'Work', items: [
    { key: 'home', label: 'Home', icon: 'home' },
    { key: 'approvals', label: 'Approvals', icon: 'check', badge: 'review' },
    { key: 'inbox', label: 'Enquiries', icon: 'ask', badge: 'asking' },
    { key: 'jobs', label: 'Jobs', icon: 'jobs' },
    { key: 'track', label: 'Progress and delays', icon: 'pipeline' },
    { key: 'capacity', label: 'Bookings', icon: 'team' },
  ] },
  { label: 'Sales', items: [
    { key: 'customers', label: 'Customers', icon: 'contacts' },
    { key: 'tracker', label: 'Quotes and documents', icon: 'tracker' },
    { key: 'followups', label: 'Follow-ups', icon: 'clock' },
    { key: 'contacts', label: 'Address book', icon: 'contacts' },
  ] },
  { label: 'Shop', items: [
    { key: 'catalog', label: 'Catalog photos', icon: 'camera', when: canUpload },
    { key: 'online-shop', label: 'Online shop', icon: 'store' },
    { key: 'forms', label: 'Forms', icon: 'tracker', href: '/builder' },  // LARIS Forms, a page of its own
    { key: 'stl', label: '3D print quote', icon: 'upload', when: me => ['printing_3d', 'made_to_order'].includes(me?.trade ?? '') },
  ] },
  { label: 'Money', items: [
    { key: 'receivables', label: 'Money owed', icon: 'revenue' },
    { key: 'bills', label: 'Bills to pay', icon: 'quote' },
    { key: 'revenue', label: 'Revenue', icon: 'revenue' },
    { key: 'reports', label: 'Business report', icon: 'activity' },
    { key: 'performance', label: 'Performance', icon: 'gauge' },
    { key: 'government', label: 'Government', icon: 'globe' },
    { key: 'readiness', label: 'JS-SEZ readiness', icon: 'roles' },
  ] },
  { label: 'Suppliers', items: [
    { key: 'suppliers', label: 'Supplier directory', icon: 'book' },
    { key: 'ask', label: 'Request quotes', icon: 'ask' },
    { key: 'products', label: 'Compare prices', icon: 'pipeline' },
    { key: 'buying', label: 'Supplier orders', icon: 'truck' },
    { key: 'stock', label: 'Stock', icon: 'box' },
    { key: 'alerts', label: 'Cost changes', icon: 'alerts', badge: 'stale' },
    { key: 'contracts', label: 'Contracts', icon: 'tracker' },
  ] },
  // Ask Laris (the assistant) is the floating button on every page, so it has no sidebar entry; #/assistant still opens it full page.
  { label: 'Admin', items: [
    { key: 'settings', label: 'Settings', icon: 'settings' },
    { key: 'team', label: 'Team', icon: 'team' },
    { key: 'roles', label: 'Roles', icon: 'roles' },
    { key: 'templates', label: 'Document templates', icon: 'upload' },
    { key: 'privacy', label: 'Privacy and data', icon: 'lock' },
    { key: 'licence', label: 'Licence', icon: 'key', when: () => licenceOn() },
  ] },
  { label: 'Advanced', items: [
    { key: 'activity', label: 'Activity log', icon: 'activity' },
    { key: 'storage', label: 'Database and storage', icon: 'inbox' },
    { key: 'status', label: 'System status', icon: 'gauge' },
    { key: 'ai-settings', label: 'AI settings', icon: 'assistant' },
    { key: 'api-access', label: 'Connect to external platforms', icon: 'plug' },
    { key: 'issuer', label: 'Issue licences', icon: 'key', when: () => issuerOn() },
    { key: 'tickets', label: 'Help desk', icon: 'inbox', when: () => issuerOn() },
  ] },
]

// Routes that are children of a nav item: the parent stays marked while you are on them.
const PARENT: Record<string, string> = { deals: 'customers', supplier: 'suppliers', product: 'products', contract: 'contracts', doc: 'tracker', contact: 'contacts', purchase: 'licence' }

export const visibleNav = (me: Me | undefined, owner: boolean) =>
  NAV.map(g => ({ ...g, items: g.items.filter(i => canOpen(i.key, owner) && (i.when?.(me) ?? true)) })).filter(g => g.items.length)


// What is waiting, for the badges on Approvals and Stale costs. The counts come from /dashboard (already built for Home) and refresh when you move
// between pages, at most every 30 seconds. A role that may not see costs gets no stale count.
function useNavCounts(route: string) {
  const s = useFetch<{ needs_review?: number; drafts_waiting?: number; stale_quotes?: number; enquiries_waiting?: number }>('/dashboard')
  const last = useRef(Date.now())
  useEffect(() => { if (Date.now() - last.current > 30_000) { last.current = Date.now(); s.reload() } }, [route])  // eslint-disable-line react-hooks/exhaustive-deps
  return { review: (s.data?.needs_review ?? 0) + (s.data?.drafts_waiting ?? 0), stale: s.data?.stale_quotes ?? 0, asking: s.data?.enquiries_waiting ?? 0 }
}

// The bell opens the alerts page; the dot shows when something waits for you.
function Bell({ route }: { route: string }) {
  const c = useNavCounts(route)
  const label = txOr('nav.alerts', 'Alerts')
  return <a className="tool tool-bell" href="#/alerts" aria-label={label} title={label}><Icon name="bell" />{c.review + c.stale > 0 && <i aria-hidden="true" />}</a>
}

// Footer card, like the reference's plan card. Pro has no limit on people: the number in use, without a meter.
function SeatsCard() {
  const { lic } = useLicense()
  if (!lic?.seats && lic?.plan !== 'pro') return null
  return (
    <a href="#/licence" className="side-foot">
      <span><strong>{planName(lic.plan ?? '', lic.custom)}</strong><small>{lic.seats ? `${lic.seats_used} / ${lic.seats}` : t({ en: `${lic.seats_used} in use`, ms: `${lic.seats_used} digunakan`, zh: `已使用 ${lic.seats_used}`, ta: `${lic.seats_used} பயன்பாட்டில்` })}</small></span>
      {!!lic.seats && <span className="side-meter"><i style={{ width: `${Math.min(100, (lic.seats_used / lic.seats) * 100)}%` }} /></span>}
    </a>
  )
}

function NavList({ groups, route, collapsed, idp, onNavigate }: { groups: ReturnType<typeof visibleNav>; route: string; collapsed?: boolean; idp: string; onNavigate?: (href: string) => void }) {
  const here = PARENT[route] ?? route
  const counts = useNavCounts(route)
  const help = useShowTutorialButton()   // Settings > Help: off hides the "?" beside menu items (guides and help articles), like the Tutorial button on pages
  // A small pop-up beside the item you point at or tab to. It is fixed to the screen so the scrolling sidebar cannot cut it off.
  const [tip, setTip] = useState<{ key: string; top: number; left: number } | null>(null)
  const show = (key: string, el: HTMLElement) => { if (!collapsed) return; const r = el.getBoundingClientRect(); setTip({ key, top: r.top + r.height / 2, left: r.right + 10 }) }
  useEffect(() => { if (!tip) return; const k = (e: globalThis.KeyboardEvent) => { if (e.key === 'Escape') setTip(null) }, away = () => setTip(null); addEventListener('keydown', k); addEventListener('scroll', away, true); return () => { removeEventListener('keydown', k); removeEventListener('scroll', away, true) } }, [tip])
  const hint = tip ? NAV_HINTS[tip.key] : undefined
  // Folding: a group heading folds and unfolds its items (Suppliers shows Contacts, Request quotes, Catalog photos). Arriving on a page opens its group.
  const [folds, setFolds] = useState<Folds>(readFolds)
  const flip = (label: string) => setFolds(f => { const n = { ...f, [label]: !isOpen(f, label) }; saveFolds(n); return n })
  useEffect(() => { const g = groupOf(groups, here); if (g) setFolds(f => (isOpen(f, g) ? f : { ...f, [g]: true })) }, [here])  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <nav aria-label={tx('nav.main')} className="px-2 pb-2">
      {tip && hint && collapsed && <div id={`${idp}-tip`} role="tooltip" className="nav-tip" style={{ top: tip.top, left: tip.left }}>{t(hint)}</div>}
      <ul>
        {groups.map(g => (
          <li key={g.label} className={collapsed ? 'mt-2 border-t border-hairline pt-2 first:mt-0 first:border-0 first:pt-0' : ''}>
            {collapsed
              ? <p id={`${idp}-${g.label}`} className="sr-only">{txOr(`nav.group.${g.label}`, g.label)}</p>
              : (
                <button type="button" id={`${idp}-${g.label}`} className="sidegroup flex w-full items-center justify-between gap-2 text-left hover:text-ink" aria-expanded={isOpen(folds, g.label)} aria-controls={`${idp}-${g.label}-items`}
                  title={t(SH[isOpen(folds, g.label) ? 'fold' : 'unfold']).replace('{0}', txOr(`nav.group.${g.label}`, g.label))} onClick={() => flip(g.label)}>
                  <span>{txOr(`nav.group.${g.label}`, g.label)}</span>
                  <span className="flex items-center gap-1">
                    {!isOpen(folds, g.label) && <span className="rounded-full bg-tint px-1.5 text-[11px] font-semibold text-muted">{g.items.length}</span>}
                    <Icon name="down" className={`size-4 transition-transform duration-150 motion-reduce:transition-none ${isOpen(folds, g.label) ? '' : '-rotate-90'}`} />
                  </span>
                </button>
              )}
            <div id={`${idp}-${g.label}-items`} className={`grid transition-[grid-template-rows] duration-150 motion-reduce:transition-none ${collapsed || isOpen(folds, g.label) ? 'grid-rows-[1fr]' : 'grid-rows-[0fr] overflow-hidden'}`} inert={!collapsed && !isOpen(folds, g.label) ? true : undefined}>
            <ul aria-labelledby={`${idp}-${g.label}`} className="-m-1 grid min-h-0 gap-0.5 overflow-hidden p-1">
              {g.items.map(i => (
                <li key={i.key} className="group relative" onMouseEnter={e => show(i.key, e.currentTarget)} onMouseLeave={() => setTip(null)} onFocus={e => show(i.key, e.currentTarget)} onBlur={() => setTip(null)}>
                  <a className={`sidelink ${collapsed ? 'justify-center px-0' : help && (hasGuide(i.key) || articleForNav(i.key)) ? 'pr-10' : ''}`} href={i.href ?? `#/${i.key}`} target={i.href ? '_blank' : undefined} rel={i.href ? 'noopener' : undefined} aria-describedby={collapsed ? (tip?.key === i.key ? `${idp}-tip` : undefined) : NAV_HINTS[i.key] ? `${idp}-d-${i.key}` : undefined} aria-current={here === i.key ? 'page' : undefined} title={collapsed ? txOr(`nav.${i.key}`, i.label) : undefined} onClick={() => onNavigate?.(`#/${i.key}`)}>
                    <Icon name={i.icon} />
                    <span className={collapsed ? 'sr-only' : ''}>{txOr(`nav.${i.key}`, i.label)}</span>
                    {i.badge && counts[i.badge] > 0 && (collapsed
                      ? <><span aria-hidden="true" className="absolute right-2 top-2 size-2 rounded-full bg-warn" /><span className="sr-only">{counts[i.badge]}</span></>
                      : <span className="badge badge-warn ml-auto tabular-nums">{counts[i.badge]}</span>)}
                    {!collapsed && NAV_HINTS[i.key] && <span id={`${idp}-d-${i.key}`} className="sr-only">{t(NAV_HINTS[i.key])}</span>}
                  </a>
                  {!collapsed && help && (hasGuide(i.key) ? (
                    <button type="button" aria-label={tx('guide.open', txOr(`nav.${i.key}`, i.label))} onClick={() => { onNavigate?.(`#/${i.key}`); startGuide(i.key) }}
                      className="absolute right-1 top-1/2 grid size-8 -translate-y-1/2 place-items-center rounded-full text-sm font-bold text-muted opacity-0 hover:bg-tint hover:text-ink focus-visible:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100">
                      <span aria-hidden="true">?</span>
                    </button>
                  ) : (a => a && (
                    <a href={`#/support/${a.id}`} aria-label={tx('nav.help', txOr(`nav.${i.key}`, i.label))} onClick={() => onNavigate?.(`#/support/${a.id}`)}
                      className="absolute right-1 top-1/2 grid size-8 -translate-y-1/2 place-items-center rounded-full text-sm font-bold text-muted opacity-0 hover:bg-tint hover:text-ink focus-visible:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100">
                      <span aria-hidden="true">?</span>
                    </a>))(articleForNav(i.key)))}
                </li>
              ))}
            </ul>
            </div>
          </li>
        ))}
      </ul>
    </nav>
  )
}

function RolePicker({ role, onRole }: { role: Role; onRole: (r: Role) => void }) {
  return <RoleMenu role={role} onRole={onRole} />
}

// Avatar button + small panel (disclosure pattern): account link and sign out. Closes on Escape, outside click, focus leaving, route change.
function LangSwitch() {
  const [lang] = useLang()
  return (
    <div role="group" aria-label={`${tx('user.language')} / Language`} className="grid grid-cols-2 gap-1 px-2 py-1">
      {LANGS.map(([l, n]) => <button key={l} type="button" lang={l} className={`btn min-h-11 px-2 text-sm ${lang === l ? 'btn-primary' : ''}`} aria-pressed={lang === l} onClick={() => setLang(l)}>{n}</button>)}
    </div>
  )
}

function UserMenu({ me, signedIn, loc }: { me?: Me; signedIn: boolean; loc: string }) {
  const [open, setOpen] = useState(false)
  const btn = useRef<HTMLButtonElement>(null)
  const box = useRef<HTMLDivElement>(null)
  const toast = useToast()
  useEffect(() => setOpen(false), [loc])
  useEffect(() => {
    if (!open) return
    const down = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const key = (e: globalThis.KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus() } }
    addEventListener('mousedown', down); addEventListener('keydown', key)
    return () => { removeEventListener('mousedown', down); removeEventListener('keydown', key) }
  }, [open])
  if (!me || !(MOCK || signedIn)) return null
  return (
    <div ref={box} className="relative" onBlur={e => { if (e.relatedTarget && !box.current?.contains(e.relatedTarget as Node)) setOpen(false) }}>
      <button ref={btn} type="button" className="inline-flex min-h-(--control-h) items-center gap-2 rounded-ui px-1.5 hover:bg-surface-2" aria-expanded={open} aria-controls="user-panel" aria-label={tx('user.menu', me.name)} onClick={() => setOpen(!open)}>
        <Avatar name={me.name} photo={me.photo} />
        <span aria-hidden="true" className="me-name hidden max-w-60 xl:grid"><span className="flex min-w-0 items-center gap-1.5"><b className="truncate">{me.name}</b><PlanBadge look={me.plan_badge} /></span><small className="truncate">{me.role_name ?? me.role}</small></span>
        <Icon name="down" className="size-4 text-muted" />
      </button>
      {open && (
        <div id="user-panel" className="card absolute right-0 top-full z-50 mt-1 w-64 p-2 shadow-2">
          <p className="px-2 py-1"><span className="flex items-center gap-2"><span className="truncate font-semibold">{me.name}</span><PlanBadge look={me.plan_badge} /></span><span className="block text-sm text-muted">{me.role_name ?? me.role}</span></p>
          <a className="sidelink" href="#/account"><Icon name="user" />{tx('user.account')}</a>
          {!OWN && <><a className="sidelink" href="#/pricing"><Icon name="revenue" />{t({ en: 'Plans and pricing', ms: 'Pelan dan harga', zh: '套餐与价格', ta: 'திட்டங்களும் விலையும்' })}</a>
          <a className="sidelink" href="#/welcome"><Icon name="home" />{t({ en: 'Website', ms: 'Laman web', zh: '官网', ta: 'இணையதளம்' })}</a></>}
          <a className="sidelink" href="#/support"><Icon name="ask" />{tx('user.help')}</a>
          <a className="sidelink" href={`#/report${OWN && me.version ? `?app=enterprise&v=${encodeURIComponent(me.version)}` : ''}`}><Icon name="warn" />{t({ en: 'Report a problem', ms: 'Lapor masalah', zh: '报告问题', ta: 'சிக்கலைத் தெரிவிக்கவும்' })}</a>
          <button type="button" className="sidelink w-full text-left" onClick={() => { setOpen(false); startTour() }}><Icon name="check" />{tx('user.tour')}</button>
          <LangSwitch />
          {signedIn && <button type="button" className="sidelink w-full text-left" onClick={async () => { setOpen(false); await logout(); toast(tx('user.signedout')) }}><Icon name="logout" />{tx('user.signout')}</button>}
          {me.version && <p className="mt-1 select-all border-t border-hairline px-2 pb-1 pt-2 text-sm text-muted">LARIS {me.version}</p>}
        </div>
      )}
    </div>
  )
}

// Slide-over for narrow screens. Focus goes in (close button), Tab stays inside, Escape and the scrim close it, the page behind is locked.
function Drawer({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    box.current?.querySelector<HTMLElement>('button')?.focus()
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [])
  const keys = (e: KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); return onClose() }
    if (e.key !== 'Tab') return
    const f = [...box.current!.querySelectorAll<HTMLElement>('a[href],button,select,input')].filter(x => !x.hasAttribute('disabled'))
    const first = f[0], last = f[f.length - 1]
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
  }
  return (
    <div className="fixed inset-0 z-50 md:hidden" onKeyDown={keys}>
      <div aria-hidden="true" className="absolute inset-0 bg-ink/50" style={{ animation: 'fade-in 150ms ease-out' }} onClick={onClose} />
      <div ref={box} role="dialog" aria-modal="true" aria-label={t(SH.menu)} className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col glass-pane overflow-y-auto shadow-3" style={{ animation: 'drawer-in 160ms ease-out' }}>
        {children}
      </div>
    </div>
  )
}

export interface ShellProps {
  me?: Me; hash: string; route: string; dark: boolean; setDark: (d: boolean) => void
  owner: boolean; role: Role; onRole: (r: Role) => void; banner?: ReactNode; children: ReactNode
}

// White label: the business's own logo, else its name, where the LARIS mark would be.
function OwnBrand({ name, logo, small }: { name: string; logo: string | null; small?: boolean }) {
  return logo ? <img src={logo} alt={name} className={small ? 'size-8 object-contain' : 'h-7 w-auto max-w-40 object-contain'} />
    : <strong className="truncate text-lg font-semibold">{small ? name.slice(0, 1).toUpperCase() : name}</strong>
}

export function Shell({ me, hash, route, dark, owner, role, onRole, banner, children }: ShellProps) {
  const collapsed = false  // the icon-only sidebar was removed: the menu always shows its names
  const [drawer, setDrawer] = useState(false)
  const [pal, setPal] = useState(false)
  const [lang] = useLang()
  const toast = useToast()
  const menuBtn = useRef<HTMLButtonElement>(null)
  const signedIn = !!getToken()
  const groups = visibleNav(me, owner)

  const closeDrawer = () => { setDrawer(false); requestAnimationFrame(() => menuBtn.current?.focus()) }  // after the page behind stops being inert  // Escape, scrim, close button: focus goes back to the menu button
  useEffect(() => setDrawer(false), [hash])                                // route change: just close, the page heading takes focus
  useEffect(() => {                                                        // widening the window past md closes it too
    const m = matchMedia('(min-width: 768px)'), h = () => m.matches && setDrawer(false)
    m.addEventListener('change', h); return () => m.removeEventListener('change', h)
  }, [])
  useEffect(() => {  // "/" (not while typing) or Ctrl/Cmd+K opens the palette
    const k = (e: globalThis.KeyboardEvent) => {
      const el = e.target as HTMLElement
      if ((e.key === 'k' || e.key === 'K') && (e.ctrlKey || e.metaKey)) { e.preventDefault(); setPal(true) }
      else if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !el.isContentEditable && !/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) { e.preventDefault(); setPal(true) }
    }
    addEventListener('keydown', k); return () => removeEventListener('keydown', k)
  }, [])
  const act = async (a: 'theme' | 'signout' | 'tour') => {
    if (a === 'tour') return startTour()
    if (a === 'signout') { await logout(); toast('You have been signed out.') }
  }
  const mac = /Mac|iPhone|iPad/.test(navigator.platform)
  const picker = !signedIn && <RolePicker role={role} onRole={onRole} />

  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-[70] focus:bg-surface focus:p-3" onClick={e => { e.preventDefault(); document.getElementById('main')?.focus() }}>{t(SH.skip)}</a>
      <div className="md:flex">
        <div role="region" aria-label={t(SH.sidebar)} inert={pal || undefined} className={`glass-pane side-pane glass-open sticky top-0 hidden h-screen shrink-0 flex-col border-r transition-[width] duration-150 md:flex ${collapsed ? 'w-14' : 'w-58'}`}>
          <a href="#/home" className="side-brand" aria-label={t(SH.home)}>
            {me?.org.white_label ? <OwnBrand name={me.org.name} logo={me.org.logo_url} />
              : <><span className="side-mark"><img src="/brand/laris-mark.png" alt="" /></span><span className="min-w-0"><b>LARIS</b><small>{me?.org.name}</small></span></>}
          </a>
          <div className="min-h-0 flex-1 overflow-y-auto pt-1">{me ? <NavList groups={groups} route={route} collapsed={collapsed} idp="sb" /> : <div className="p-3"><Skeleton rows={6} shape="text" /></div>}</div>
          <SeatsCard />
        </div>

        <div className="min-w-0 flex-1" inert={drawer || pal || undefined}>
          <header className="glass-pane z-30 border-b md:sticky md:top-0">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-2 px-3 py-2 md:h-14 md:flex-nowrap md:px-6 md:py-0">
              <button ref={menuBtn} type="button" className="btn size-11 px-0 md:hidden" aria-label={t(SH.open)} aria-expanded={drawer} onClick={() => setDrawer(true)}><Icon name="menu" /></button>
              <a href="#/home" aria-label={t(SH.home)} className="flex min-h-11 shrink-0 items-center md:hidden">{me?.org.white_label ? <OwnBrand name={me.org.name} logo={me.org.logo_url} small /> : <Brand dark={dark} />}</a>
              {me && <><span aria-hidden="true" className="h-8 w-px shrink-0 bg-line max-[400px]:hidden md:hidden" /><div className="min-w-0 flex-1 max-[400px]:hidden md:hidden"><OrgMark org={me.org} /></div></>}
              {!me && <span className="flex-1 md:hidden" />}
              <div className="order-last hidden min-w-0 md:order-none md:block md:max-w-[560px] md:flex-1">
                <button type="button" className="input flex w-full items-center gap-2 text-left text-muted" aria-keyshortcuts="/ Control+K Meta+K" onClick={() => setPal(true)}>
                  <Icon name="search" className="size-4" /><span className="flex-1 truncate">{t({ en: 'Search or jump to...', ms: 'Cari atau pergi ke...', zh: '搜索或跳转...', ta: 'தேடு அல்லது செல்...' }, lang)}</span>
                  <kbd aria-hidden="true" className="rounded-xs border border-hairline px-1.5 text-xs max-lg:hidden">{mac ? '⌘ K' : 'Ctrl K'}</kbd>
                </button>
              </div>
              <button type="button" className="btn ml-auto size-11 px-0 md:hidden" aria-label={t({ en: 'Search', ms: 'Carian', zh: '搜索', ta: 'தேடல்' }, lang)} aria-keyshortcuts="/" onClick={() => setPal(true)}><Icon name="search" /></button>
              <div className="hidden md:ml-auto md:block">{picker}</div>
              <LookPicker />
              {me && <>{can('manage_contacts') && <a className="tool tool-quote" href="#/tracker/new" aria-label={t(NEW_QUOTE, lang)} title={t(NEW_QUOTE, lang)}><Icon name="plus" /><span className="tool-label">{t(NEW_QUOTE, lang)}</span></a>}<Bell route={route} /></>}
              <UserMenu me={me} signedIn={signedIn} loc={hash} />
            </div>
          </header>
          {MOCK && <div role="region" aria-label="Sample data notice" className="sticky top-0 z-20 glass-pane flex min-h-7 items-center justify-center px-4 text-center text-xs text-warn md:top-14">SAMPLE data. Mock mode is on: nothing here is real and nothing is saved to a server.</div>}
          <main id="main" data-shell tabIndex={-1} key={role} className="mx-auto w-full max-w-[1280px] px-4 py-6 md:px-6 xl:px-8">{banner}{route === 'home' ? children : <div className="glass-stage">{children}</div>}</main>
        </div>
      </div>

      {pal && <Palette ctx={{ me, owner, signedIn }} onClose={() => setPal(false)} onAction={act} />}
      {drawer && (
        <Drawer onClose={closeDrawer}>
          <div className="flex h-14 shrink-0 items-center justify-between border-b border-hairline px-3">
            <button type="button" className="btn size-11 px-0" aria-label={t(SH.close)} onClick={closeDrawer}><Icon name="close" /></button>
            <a href="#/home" aria-label={t(SH.home)} className="flex min-h-11 items-center" onClick={() => setDrawer(false)}><Brand dark={dark} /></a>
          </div>
          {me && <div className="border-b border-soft px-3 py-2"><OrgMark org={me.org} /></div>}
          <div className="flex-1 pt-1">{me ? <NavList groups={groups} route={route} idp="dr" onNavigate={href => { setDrawer(false); if (href === location.hash) focusTop() }} /> : <div className="p-3"><Skeleton rows={6} shape="text" /></div>}</div>
          {picker && <div className="border-t border-soft p-3">{picker}</div>}
        </Drawer>
      )}
    </>
  )
}
