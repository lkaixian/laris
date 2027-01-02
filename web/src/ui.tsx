import { createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, ApiError, DENIED } from './api'
import { tx, txOr } from './strings'
import { t, useLang, locale } from './i18n'
import type { Text } from './i18n'
import { hasGuide, openGuide } from './guideOpen'
import { useShowTutorialButton } from './helpPrefs'
import type { Me } from './api'
import { Icon } from './icons'
import type { IconName } from './icons'

const S = {
  notSet: { en: 'Not set', ms: 'Belum ditetapkan', zh: '未设置', ta: 'அமைக்கப்படவில்லை' },
  wrong: { en: 'Something went wrong.', ms: 'Ada masalah berlaku.', zh: '出了点问题。', ta: 'ஏதோ தவறு ஏற்பட்டது.' },
  denied: { en: DENIED, ms: 'Anda tiada kebenaran untuk berbuat demikian. Tanya pemilik.', zh: '您没有权限执行此操作。请询问老板。', ta: 'இதைச் செய்ய உங்களுக்கு அனுமதி இல்லை. உரிமையாளரிடம் கேளுங்கள்.' },
  ai: { en: 'The AI cannot read this right now. Nothing was saved. Try again in a minute, or type the lines in yourself.', ms: 'AI tidak dapat membacanya sekarang. Tiada apa yang disimpan. Cuba lagi sebentar lagi, atau taip barisnya sendiri.', zh: 'AI 暂时无法读取。没有保存任何内容。请稍后再试，或自行输入明细。', ta: 'AI ஆல் இப்போது இதைப் படிக்க முடியவில்லை. எதுவும் சேமிக்கப்படவில்லை. ஒரு நிமிடத்தில் மீண்டும் முயலுங்கள், அல்லது வரிகளை நீங்களே உள்ளிடுங்கள்.' },
  ref: { en: 'Reference:', ms: 'Rujukan:', zh: '参考编号：', ta: 'குறிப்பு எண்:' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சிக்கவும்' },
  nothing: { en: 'Nothing here yet.', ms: 'Belum ada apa-apa di sini.', zh: '这里还没有内容。', ta: 'இங்கே இன்னும் எதுவும் இல்லை.' },
  loading: { en: 'Loading', ms: 'Memuatkan', zh: '加载中', ta: 'ஏற்றுகிறது' },
  crumb: { en: 'Breadcrumb', ms: 'Jejak navigasi', zh: '导航路径', ta: 'வழிப் பாதை' },
  scroll: { en: 'Scroll sideways to see more columns', ms: 'Tatal ke sisi untuk melihat lebih banyak lajur', zh: '向侧边滚动可查看更多列', ta: 'மேலும் நெடுவரிசைகளைக் காண பக்கவாட்டில் உருட்டவும்' },
  dark: { en: 'Dark theme', ms: 'Tema gelap', zh: '深色主题', ta: 'இருண்ட தீம்' },
  ages: { en: 'Age colours', ms: 'Warna umur', zh: '时长颜色', ta: 'வயது நிறங்கள்' },
  offline: { en: 'You are offline. Changes cannot be saved until you reconnect.', ms: 'Anda di luar talian. Perubahan tidak dapat disimpan sehingga anda bersambung semula.', zh: '您已离线。重新连接后才能保存更改。', ta: 'நீங்கள் ஆஃப்லைனில் உள்ளீர்கள். மீண்டும் இணைக்கும் வரை மாற்றங்களைச் சேமிக்க முடியாது.' },
  down: { en: 'Cannot reach LARIS. Check your internet connection. If other websites work, the server may be restarting: try again in a minute. Your data is safe.', ms: 'Tidak dapat sambung ke LARIS. Semak sambungan internet anda. Jika laman lain berfungsi, pelayan mungkin sedang dimulakan semula: cuba lagi sebentar lagi. Data anda selamat.', zh: '无法连接到 LARIS。请检查网络连接。如果其他网站可以打开，可能是服务器正在重启：请一分钟后再试。您的数据是安全的。', ta: 'LARIS ஐ அடைய முடியவில்லை. உங்கள் இணைய இணைப்பைச் சரிபார்க்கவும். மற்ற இணையதளங்கள் வேலை செய்தால், சேவையகம் மறுதொடக்கம் ஆகிக்கொண்டிருக்கலாம்: ஒரு நிமிடம் கழித்து மீண்டும் முயலவும். உங்கள் தரவு பாதுகாப்பாக உள்ளது.' },
  newer: { en: 'LARIS was updated. Load the new version when you have saved your work.', ms: 'LARIS telah dikemas kini. Muatkan versi baharu selepas menyimpan kerja anda.', zh: 'LARIS 已更新。保存好手头的工作后，请加载新版本。', ta: 'LARIS புதுப்பிக்கப்பட்டது. உங்கள் வேலையைச் சேமித்த பின் புதிய பதிப்பை ஏற்றவும்.' },
  load: { en: 'Load it now', ms: 'Muatkan sekarang', zh: '立即加载', ta: 'இப்போது ஏற்று' },
  retryDown: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயல்' },
  back: { en: 'Back online', ms: 'Kembali dalam talian', zh: '已重新联网', ta: 'மீண்டும் ஆன்லைனில்' },
} satisfies Record<string, Text>

// ---------- helpers ----------
export const rm = (s: string | null | undefined) => (s == null ? t(S.notSet) : 'RM ' + Number(s).toLocaleString(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }))
export const money = (s: string | null | undefined, code?: string) => (s != null && code && code !== 'MYR' && code !== 'RM'
  ? `${code} ${Number(s).toLocaleString(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : rm(s))
export const label = (s: string) => s.replace(/_/g, ' ')
const errText = (e: unknown) => (e instanceof ApiError && e.status === 403 && (e.code === 'permission_required' || e.code === 'owner_only') ? t(S.denied) : e instanceof Error ? (e.message === DENIED ? t(S.denied) : e.message) : t(S.wrong))
// Text for putting an error in front of the user; marks it shown so api.ts does not also raise the global error toast for it.
export const msg = (e: unknown) => { if (e instanceof ApiError) e.shown = true; return errText(e) }
export const REVIEWABLE = ['received', 'parsed'] // 'in' statuses where the API still allows line edits (src/api/routes.py)
// Stable focus target after an action or a route change: the page h1, else the main landmark.
export const focusTop = (preventScroll = false) => (document.querySelector<HTMLElement>('main h1') ?? document.getElementById('main'))?.focus({ preventScroll })

// path === null means "do not fetch" (a call that only some roles can make).
export function useFetch<T>(path: string | null) {
  const [s, set] = useState<{ data?: T; error?: string; err?: unknown; loading: boolean }>({ loading: path !== null })
  const [n, setN] = useState(0), quiet = useRef(false)
  useEffect(() => {
    const soft = quiet.current; quiet.current = false
    if (path === null) return set({ loading: false })
    let live = true
    if (!soft) set(p => ({ ...p, loading: true, error: undefined, err: undefined }))
    api<T>('GET', path).then(data => live && set({ data, loading: false }), e => live && set(p => soft && p.data ? p : { loading: false, error: errText(e), err: e }))
    return () => { live = false }
  }, [path, n])
  // Back online: a load that failed is tried again (one that worked is left alone).
  const failed = !!s.error
  useEffect(() => { if (!failed) return; const h = () => setN(x => x + 1); addEventListener('laris:online', h); return () => removeEventListener('laris:online', h) }, [failed])
  // Something changed the data from outside this page (the floating assistant after a confirmed action): load again.
  useEffect(() => { const h = () => setN(x => x + 1); addEventListener('laris:changed', h); return () => removeEventListener('laris:changed', h) }, [])
  return { ...s, reload: () => setN(x => x + 1), look: () => { quiet.current = true; setN(x => x + 1) } }  // look: for a page that keeps itself fresh. If it fails, what is on screen stays
}

// For something that also changes elsewhere (in Telegram, on a phone): load again when the person comes back to this window, and every `ms` while it is in view (0: only then).
export function useLookAgain(reload: () => void, ms: number) {
  const now = useRef(reload)
  useEffect(() => { now.current = reload })
  useEffect(() => {
    const look = () => { if (!document.hidden) now.current() }
    const i = ms ? setInterval(look, ms) : undefined
    addEventListener('focus', look); document.addEventListener('visibilitychange', look)
    return () => { clearInterval(i); removeEventListener('focus', look); document.removeEventListener('visibilitychange', look) }
  }, [ms])
}

// One in-flight action with a shared error shape. Retry is offered when the failure is the AI service or the network.
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<{ text: string; retry: boolean; ai?: boolean }>()
  const run = async (fn: () => Promise<void>) => {
    if (busy) return
    setBusy(true); setErr(undefined)
    try { await fn() } catch (e) {
      const ai = e instanceof ApiError && e.code === 'ilmu_unavailable'
      setErr({ ai, text: ai ? t(S.ai) : msg(e), retry: ai || (e instanceof ApiError && e.code === 'network') })
      if (e instanceof ApiError) e.shown = true
    } finally { setBusy(false) }
  }
  return { busy, err, run }
}

/** From an error to its page in Problems and fixes. The words stay in the address on this device: what follows the # is never sent. */
export const Why = ({ text }: { text: string }) => <a className="underline underline-offset-4" target="_blank" rel="noreferrer" href={`#/problems?q=${encodeURIComponent(text.slice(0, 300))}`}>{t({ en: 'What can I do?', ms: 'Apa yang boleh dibuat?', zh: '怎么处理？', ta: 'என்ன செய்யலாம்?' })}</a>

export function ActionError({ err, onRetry, label }: { err?: { text: string; retry: boolean }; onRetry: () => void; label: string }) {
  if (!err) return null
  return (
    <div role="alert" className="card mt-3 border-warn bg-warn-bg text-warn">
      <p>{err.text} <Why text={err.text} /></p>
      {err.retry && <button type="button" className="btn mt-3" onClick={onRetry}>{label}</button>}
    </div>
  )
}

// Loading, error and empty states in one place. `rows`/`shape` size the skeleton; `emptyHint`/`emptyAction` turn an empty list into a next step.
export function Async({ s, empty, emptyText, emptyHint, emptyAction, rows, shape, children }: {
  s: { loading: boolean; error?: string; err?: unknown; data?: unknown; reload: () => void }; empty?: boolean; emptyText?: string
  emptyHint?: string; emptyAction?: EmptyAction; rows?: number; shape?: SkeletonShape; children: ReactNode
}) {
  useEffect(() => { if (s.err instanceof ApiError) s.err.shown = true }, [s.err])  // on screen here: no extra toast
  useLang()
  if (s.error) return (
    <div role="alert" className="card border-warn bg-warn-bg text-warn">
      <p className="flex items-start gap-2"><Icon name="warn" className="mt-0.5 size-4 shrink-0" /><span>{s.error} <Why text={s.error} /></span></p>
      {s.err instanceof ApiError && s.err.requestId && <p className="mt-1 text-xs">{t(S.ref)} {s.err.requestId} · <a className="underline" href={`#/report?ref=${encodeURIComponent(s.err.requestId)}`}>{t({ en: 'Report this', ms: 'Laporkan', zh: '报告此问题', ta: 'இதைத் தெரிவி' })}</a></p>}
      <button className="btn mt-3" onClick={s.reload}>{t(S.again)}</button>
    </div>
  )
  if (s.loading && !s.data) return <Skeleton rows={rows} shape={shape} />
  if (empty) return <EmptyState title={emptyText ?? t(S.nothing)} hint={emptyHint} action={emptyAction} />
  return <>{children}</>
}

// Placeholder bars while data loads. role=status + aria-busy so it is announced once; the pulse stops under prefers-reduced-motion.
export type SkeletonShape = 'list' | 'cards' | 'text' | 'table' | 'tiles' | 'detail'
export function Skeleton({ rows = 3, shape = 'list' }: { rows?: number; shape?: SkeletonShape }) {
  useLang()
  // table: header bar plus 40px rows (the DataTable row height); tiles: 76px tiles in one strip; detail: title, key facts, panel.
  if (shape === 'table' || shape === 'tiles' || shape === 'detail') return (
    <div role="status" aria-busy="true" className="card overflow-hidden p-0">
      <span className="sr-only">{tx('common.loading')}</span>
      {shape === 'table' && <><div aria-hidden="true" className="skeleton h-9 rounded-none" />{Array.from({ length: rows }, (_, i) => <div key={i} aria-hidden="true" className="skeleton m-2 h-6" style={{ width: `${96 - ((i * 7) % 25)}%` }} />)}</>}
      {shape === 'tiles' && <div aria-hidden="true" className="grid grid-cols-2 md:grid-cols-4">{Array.from({ length: 4 }, (_, i) => <div key={i} className="skeleton h-[76px] rounded-none border-r border-surface" />)}</div>}
      {shape === 'detail' && <div aria-hidden="true" className="grid gap-3 p-4"><div className="skeleton h-7 w-1/2" /><div className="grid grid-cols-2 gap-3"><div className="skeleton h-10" /><div className="skeleton h-10" /></div><div className="skeleton h-32" /></div>}
    </div>
  )
  const h = shape === 'cards' ? 'h-24' : shape === 'text' ? 'h-4' : 'h-16'
  return (
    <div role="status" aria-busy="true" className={`grid ${shape === 'cards' ? 'sm:grid-cols-2' : ''} gap-3`}>
      <span className="sr-only">{tx('common.loading')}</span>
      {Array.from({ length: rows }, (_, i) => <div key={i} aria-hidden="true" className={`skeleton ${h}`} style={shape === 'text' ? { width: `${95 - ((i * 17) % 40)}%` } : undefined} />)}
    </div>
  )
}

export interface EmptyAction { label: string; href?: string; onClick?: () => void }
// An empty list with a clear next step. One primary action at most.
export function EmptyState({ title, hint, action, more }: { title: string; hint?: string; action?: EmptyAction; more?: { label: string; href: string } }) {
  return (
    <div className="card px-4 py-6">
      <p className="text-md font-semibold">{title}</p>
      {hint && <p className="mt-1 max-w-[60ch] text-sm text-muted">{hint}</p>}
      {action && (action.href
        ? <a className="btn btn-primary mt-3" href={action.href}>{action.label}</a>
        : <button type="button" className="btn btn-primary mt-3" onClick={action.onClick}>{action.label}</button>)}
      {more && <a className={`btn mt-3 ${action ? 'ml-2' : ''}`} href={more.href}>{more.label}</a>}
    </div>
  )
}

/** A form or setting that belongs to a page but is not its work: closed, after the work, the same card everywhere. */
export function PageSetup({ title, hint, icon = 'settings', open, children }: { title: string; hint?: ReactNode; icon?: IconName; open?: boolean; children: ReactNode }) {
  return (
    <details className="card page-setup mt-4" open={open}>
      <summary className="flex min-h-11 cursor-pointer items-center gap-3">
        <span className="page-setup-icon"><Icon name={icon} className="size-4" /></span>
        <span className="min-w-0 flex-1"><h2 className="text-md font-semibold">{title}</h2>{hint && <span className="mt-0.5 block text-sm font-normal text-muted">{hint}</span>}</span>
        <Icon name="down" className="page-setup-mark size-4 shrink-0" />
      </summary>
      <div className="mt-4 grid gap-3">{children}</div>
    </details>
  )
}

// The organisation name for document.title ("Tracker · SAMPLE Signing Works"). Provided by App once /api/me is known.
export const OrgCtx = createContext('LARIS')

// Standard top of every page: optional Back link (detail pages), the one h1 (focus target on navigation), description,
// meta line, and a slot for the page's primary action. Also keeps <title> in step. Pass no title while loading: a skeleton shows and no h1 exists yet.
export interface Crumb { href?: string; label: string }
// "? How to" beside a page title: opens the step-by-step guide for this page, when it has one.
function GuideButton() {
  const show = useShowTutorialButton()   // Settings > Help can turn the button off
  const key = (location.hash.split('/')[1] || 'home').split('?')[0]
  if (!show || !hasGuide(key)) return null
  return <button type="button" className="guide-q" data-guide="how-to" aria-label={tx('guide.button')} title={tx('guide.button')} onClick={() => openGuide(key)}><span aria-hidden="true">?</span></button>
}

const ROUTE_ICON: Record<string, IconName> = { home: 'home', revenue: 'revenue', receivables: 'revenue', tracker: 'tracker', track: 'pipeline', jobs: 'jobs', deals: 'contacts', customers: 'contacts', buying: 'tracker', templates: 'upload', followups: 'clock', contacts: 'contacts', contact: 'contacts',
  ask: 'ask', catalog: 'camera', alerts: 'alerts', reports: 'tracker', activity: 'activity', team: 'team', roles: 'roles', settings: 'settings', privacy: 'roles', 'online-shop': 'camera', 'api-access': 'key', 'ai-settings': 'ask',
  status: 'warn', storage: 'inbox', licence: 'key', issuer: 'key', purchase: 'key', doc: 'tracker', assistant: 'ask', account: 'team', help: 'ask', search: 'ask' }
const routeNow = () => (location.hash.split('/')[1] || 'home').split('?')[0]

export function PageHeader({ title, description, meta, actions, back, crumbs, status }: {
  title?: string; description?: ReactNode; meta?: ReactNode; actions?: ReactNode; back?: { href: string; label: string }; crumbs?: Crumb[]; status?: ReactNode
}) {
  const org = useContext(OrgCtx)
  const [lang] = useLang()
  useEffect(() => { document.title = `${title ?? t(S.loading)} · ${org}` }, [title, org, lang])
  const trail = crumbs ?? (back ? [back] : undefined)  // `back` is a single crumb with an arrow; `crumbs` ends with the current page
  const icon = ROUTE_ICON[routeNow()]
  return (
    <div className="page-head glass-lite mb-4 p-4 md:p-5">
      {trail && (
        <nav aria-label={t(S.crumb)} className="mb-1 text-sm text-muted">
          <ol className="flex flex-wrap items-center">
            {trail.map((c, k) => {
              const last = !!crumbs && k === trail.length - 1
              return (
                <li key={k} className="flex items-center">
                  {k > 0 && <span aria-hidden="true" className="px-1.5">/</span>}
                  {c.href && !last
                    ? <a className="inline-flex min-h-8 items-center gap-1 hover:text-ink hover:underline [@media(pointer:coarse)]:min-h-11" href={c.href}>{!crumbs && <Icon name="back" className="size-4" />}{c.label}</a>
                    : <span aria-current={last ? 'page' : undefined}>{c.label}</span>}
                </li>
              )
            })}
          </ol>
        </nav>
      )}
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-3">
        <div className="flex min-w-0 flex-1 basis-72 items-start gap-3">
          {icon && <span aria-hidden="true" className="glass-icon"><Icon name={icon} /></span>}
          <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {title !== undefined ? <h1 tabIndex={-1} className="break-words text-xl font-semibold">{title}</h1> : <div aria-hidden="true" className="skeleton h-7 w-56 max-w-full" />}
            {status}
            {!trail && <GuideButton />}
          </div>
          {meta && <div className="mt-1 flex flex-wrap items-center gap-2 text-sm">{meta}</div>}
          {description && <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>}
          </div>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </div>
  )
}

// A wide table in its own horizontal scroll region (keyboard focusable), with a visible hint while columns are cut off.
export function TableRegion({ label, children, className = '' }: { label: string; children: ReactNode; className?: string }) {
  useLang()
  const box = useRef<HTMLDivElement>(null)
  const [more, setMore] = useState(false)
  useEffect(() => {
    const el = box.current
    if (!el) return
    const check = () => setMore(el.scrollWidth > el.clientWidth + 1 && el.scrollLeft + el.clientWidth < el.scrollWidth - 1)
    check()
    el.addEventListener('scroll', check, { passive: true })
    const ro = new ResizeObserver(check); ro.observe(el); if (el.firstElementChild) ro.observe(el.firstElementChild)
    return () => { el.removeEventListener('scroll', check); ro.disconnect() }
  }, [])
  return (
    <div className="min-w-0 max-w-full">
      <div ref={box} className={`relative max-w-full overflow-x-auto ${className} glass-lite`} role="region" aria-label={label} tabIndex={0}>{children}</div>
      {more && <p aria-hidden="true" className="mt-1 text-xs text-muted">{t(S.scroll)}</p>}
    </div>
  )
}

// One short help line under a jargon field. Wire it with aria-describedby={id} on the input.
export function Hint({ id, children }: { id: string; children: ReactNode }) {
  return <span id={id} className="text-xs font-normal text-muted">{children}</span>
}

// compact = icon-only button for the app bar (same accessible name and aria-pressed). Default is the text button used on the sign-in screen.
export function ThemeToggle(_: { dark: boolean; setDark: (d: boolean) => void; compact?: boolean }) { return null }  // dark mode is off, see skin.ts

// LARIS logo: laris-logo.png (light) or laris-logo-dark.png (dark); falls back to the text wordmark when no file is there.
export function Brand({ dark }: { dark: boolean }) {
  const [failed, setFailed] = useState(false)
  return !failed
    ? <img src={`/brand/laris-logo${dark ? '-dark' : ''}.png`} alt="LARIS" width={131} height={28} className="h-7 w-auto" onError={() => setFailed(true)} />
    : <strong className="text-xl font-semibold tracking-[0.2em]">LARIS</strong>
}

// A person's own picture, else the initials. Always beside the name, so it is hidden from screen readers.
export function Avatar({ name, photo, className = '' }: { name: string; photo?: string | null; className?: string }) {
  const initials = name.replace(/^SAMPLE\s+/i, '').split(/\s+/).slice(0, 2).map(w => w[0]?.toUpperCase()).join('')
  return photo ? <img src={photo} alt="" className={`me-avatar object-cover ${className}`} />
    : <span aria-hidden="true" className={`me-avatar ${className}`}>{initials || <Icon name="user" className="size-4" />}</span>
}

export function OrgMark({ org }: { org: Me['org'] }) {
  const [broken, setBroken] = useState(false)
  const initials = org.name.replace(/^SAMPLE\s+/i, '').split(/\s+/).slice(0, 2).map(w => w[0]?.toUpperCase()).join('')
  // The logo goes where the initials would, and the shop name always stays beside it.
  return (
    <span className="flex min-w-0 items-center gap-2">
      {org.logo_url && !broken
        ? <img src={org.logo_url} alt="" className="h-8 max-w-24 shrink-0 object-contain" onError={() => setBroken(true)} />
        : <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-ui bg-tint text-sm font-semibold text-accent">{initials}</span>}
      <span className="truncate text-sm font-semibold">{org.name}</span>
    </span>
  )
}

// The one status vocabulary: label and chip look for every document, quote, ask and catalog state. Unknown states get the draft look.
export const STATUS_LABEL: Record<string, string> = {
  received: 'Received', draft: 'Draft', parsed: 'Parsed', reviewed: 'Reviewed', accepted: 'Accepted', in_cost_book: 'In cost book', approved: 'Approved', sent: 'Sent', read: 'Opened',
  job_created: 'Job created', expired: 'Expired', rejected: 'Rejected', cancelled: 'Cancelled', superseded: 'Superseded', waiting: 'Waiting for supplier', needs_review: 'Needs review', ready: 'Ready',
  confirmed: 'Confirmed', discarded: 'Discarded',
}
export const stageLabel = (s: string) => txOr(`st.${s}`, STATUS_LABEL[s] ?? s.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()))
export const STATUS_CHIP: Record<string, string> = {
  received: 'draft', draft: 'draft', parsed: 'draft', waiting: 'draft', needs_review: 'warn',
  reviewed: 'approved', approved: 'approved', ready: 'approved', confirmed: 'approved', in_cost_book: 'approved',
  sent: 'sent', read: 'read', accepted: 'accepted', job_created: 'job_created', signed: 'accepted', issued: 'approved', void: 'expired', rejected: 'rejected',
  expired: 'expired', cancelled: 'expired', superseded: 'expired', discarded: 'expired',
}
export function Status({ v }: { v: string }) {
  const k = STATUS_CHIP[v] ?? 'draft'
  return <span className={`chip chip-${k}`}>{k === 'warn' && <Icon name="warn" className="size-3" />}{stageLabel(v)}</span>
}
// Age colour bands from the server (src/track_rules.py heat): fresh 0-1 days, waiting 2-3, late 4-7, stale 8+.
export type Heat = 'fresh' | 'waiting' | 'late' | 'stale'
export const HEAT_BANDS: Heat[] = ['fresh', 'waiting', 'late', 'stale']
// [band, name, day range] in the current language
export const heatRows = (): [Heat, string, string][] => HEAT_BANDS.map(h => [h, txOr(`heat.${h}`, h), txOr(`heat.range.${h}`, '')])
export const heatName = (h: Heat) => txOr(`heat.${h}`, h)
const dayWord = (n: number) => tx('common.days', n)
export const HeatChip = ({ heat, days }: { heat?: Heat | null; days: number }) =>
  // The legend above the list already names each colour, so a row shows only its dot (the colour and shape come from .chip.heat-*) and the days.
  // The name stays as the hover title and is read out to screen readers.
  heat ? <span className={`chip heat-${heat} tabular-nums`} title={heatName(heat)}><span className="sr-only">{heatName(heat)}, </span>{dayWord(days)}</span> : <span className="text-muted tabular-nums">{dayWord(days)}</span>
export function HeatLegend({ counts }: { counts?: Partial<Record<Heat, number>> }) {
  useLang()
  return (
    <p className="flex flex-wrap items-center gap-2 text-sm text-muted" aria-label={t(S.ages)}>
      <span>{tx('heat.legend')}</span>
      {heatRows().map(([h, name, range]) => <span key={h} className={`chip heat-${h}`}>{`${name} ${range}${counts ? ` (${counts[h] ?? 0})` : ''}`}</span>)}
    </p>
  )
}

export const OverdueChip = ({ reason }: { reason?: string | null }) => <span className="chip chip-warn"><Icon name="warn" className="size-3" />{tx('common.overdue')}{reason ? `: ${txOr(`why.${reason}`, reason)}` : ''}</span>

// Slim status line in the shell's banner slot. Offline: say changes cannot be saved. Back online: say so for 3 s and tell loaders that failed to try again ('laris:online').
export function OfflineBanner() {
  useLang()
  const [state, setState] = useState<'on' | 'off' | 'down' | 'back'>(navigator.onLine ? 'on' : 'off'), [newer, setNewer] = useState(false)
  useEffect(() => {
    let t: ReturnType<typeof setTimeout> | undefined
    const off = () => { clearTimeout(t); setState('off') }
    const on = () => { setState('back'); window.dispatchEvent(new Event('laris:online')); clearTimeout(t); t = setTimeout(() => setState('on'), 3000) }
    // the browser is online but LARIS is not answering (api.ts 'laris:reach'); the browser being offline is the clearer message and wins
    const reach = (e: Event) => { if (!navigator.onLine) return; clearTimeout(t); if ((e as CustomEvent<boolean>).detail) on(); else setState('down') }
    const fresh = () => setNewer(true)
    addEventListener('laris:updated', fresh); addEventListener('offline', off); addEventListener('online', on); addEventListener('laris:reach', reach)
    return () => { clearTimeout(t); removeEventListener('laris:updated', fresh); removeEventListener('offline', off); removeEventListener('online', on); removeEventListener('laris:reach', reach) }
  }, [])
  return (
    <div role="status" className={state === 'on' && !newer ? undefined : `flex min-h-7 flex-wrap items-center justify-center gap-3 rounded-2xl px-4 py-2 text-sm ${state === 'back' || state === 'on' ? 'bg-surface text-ink' : 'bg-warn-bg text-warn'}`}>
      {state === 'off' ? t(S.offline) : state === 'down' ? t(S.down) : state === 'back' ? t(S.back) : newer ? t(S.newer) : ''}
      {state === 'on' && newer && <button type="button" className="btn btn-primary" onClick={() => location.reload()}>{t(S.load)}</button>}
      {state === 'down' && <button type="button" className="btn" onClick={() => window.dispatchEvent(new Event('laris:online'))}>{t(S.retryDown)}</button>}
    </div>
  )
}
