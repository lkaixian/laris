import { BillingCard, Places, PlanPicker, useBilling } from './Billing'
import type { Slots } from './Billing'
import { ENT, EveryPlan, FREE_PTS, PLANS, PRICE } from './Pricing'
import { createContext, useContext, useEffect, useId, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, getAccount, logout, ApiError } from './api'
import type { License } from './api'
import { ActionError, Brand, EmptyState, OrgCtx, PageHeader, Skeleton, ThemeToggle, focusTop, msg, useAction, useFetch } from './ui'
import { Icon } from './icons'
import { useToast } from './Toast'
import { ContactUs } from './ContactUs'
import { t, useLang, locale } from './i18n'
import { planName } from './PlanBadge'
import { OWN } from './own'
import type { Text } from './i18n'

/*
  Licence UI (docs/licensing.md). `enforced:false` shows nothing at all. The shell reads GET /api/license once per sign-in and again on a 402.
  useLicense().readOnly is true only when licensing is enforced and the server is refusing writes; write controls use useWriteGate().
*/
interface Ctx { lic?: License; readOnly: boolean; reload: () => void }
const LicCtx = createContext<Ctx>({ readOnly: false, reload: () => undefined })
export const LicenseProvider = ({ value, children }: { value: Ctx; children: ReactNode }) => <LicCtx value={value}>{children}</LicCtx>
export const useLicense = () => useContext(LicCtx)

export const RO_TITLE = () => t({ en: 'Read-only mode: the licence is missing or expired. Open the Licence page to fix it.', ms: 'Mod baca sahaja: lesen tiada atau telah tamat tempoh. Buka halaman Lesen untuk membetulkannya.', zh: '只读模式：许可证缺失或已过期。请打开“许可证”页面解决。', ta: 'படிக்க மட்டும் பயன்முறை: உரிமம் இல்லை அல்லது காலாவதியாகிவிட்டது. சரிசெய்ய உரிமம் பக்கத்தைத் திறக்கவும்.' })
// Spread on a write button: `<button {...gate(onClick)}>`. In read-only mode it is aria-disabled with an explanation and does nothing.
export function useWriteGate() {
  const { readOnly } = useLicense()
  useLang()
  return (onClick: () => void) => readOnly ? { 'aria-disabled': true as const, title: RO_TITLE() } : { onClick }
}

// Module flag so the nav (a plain filter in Shell.tsx) can hide the Licence item when licensing is off. Set by the shell when it reads GET /api/license.
let on = false
export const licenceOn = () => on
export const setLicenceOn = (v: boolean) => { on = v }
export const blocked = (l?: License) => !!l?.enforced && l.read_only
const STATUS = {
  active: { en: 'Active', ms: 'Aktif', zh: '有效', ta: 'செயலில்' },
  expiring: { en: 'Expiring soon', ms: 'Akan tamat tidak lama lagi', zh: '即将到期', ta: 'விரைவில் காலாவதியாகும்' },
  free: { en: 'Free plan', ms: 'Pelan percuma', zh: '免费套餐', ta: 'இலவசத் திட்டம்' },
  overdue: { en: 'Payment overdue', ms: 'Bayaran tertunggak', zh: '付款逾期', ta: 'கட்டணம் நிலுவை' },
  missing: { en: 'No licence installed', ms: 'Tiada lesen dipasang', zh: '未安装许可证', ta: 'உரிமம் நிறுவப்படவில்லை' },
  expired: { en: 'Expired', ms: 'Tamat tempoh', zh: '已过期', ta: 'காலாவதியானது' },
  invalid: { en: 'Not valid', ms: 'Tidak sah', zh: '无效', ta: 'செல்லாதது' },
  check_required: { en: 'Licence service not reached', ms: 'Perkhidmatan lesen tidak dapat dihubungi', zh: '无法连接许可证服务', ta: 'உரிமச் சேவையை அடைய முடியவில்லை' },
  clock_unverified: { en: 'Date could not be confirmed', ms: 'Tarikh tidak dapat disahkan', zh: '无法确认日期', ta: 'தேதியை உறுதிப்படுத்த முடியவில்லை' },
} satisfies Record<License['status'], Text>
const days = (n: number) => t({ en: `${n} ${n === 1 ? 'day' : 'days'}`, ms: `${n} hari`, zh: `${n} 天`, ta: `${n} நாட்கள்` })
const unset = () => t({ en: 'Not set', ms: 'Belum ditetapkan', zh: '未设置', ta: 'அமைக்கப்படவில்லை' })
// The platform operator's page (Issuer.tsx) is only for the LARIS team: the nav shows it once GET /license/admin/config answers (a 404 means not the admin).
let issuer = false
export const issuerOn = () => issuer
export function useIssuerProbe() {
  const [, set] = useState(0)
  useEffect(() => { api('GET', '/license/admin/config', undefined, { quiet: true }).then(() => { issuer = true; set(n => n + 1) }, () => { issuer = false }) }, [])
}
const fmtDate = (s: string | null) => s ? new Date(s).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' }) : unset()

// Minimal frame for screens shown instead of the app: logo, organisation, theme, sign out. Page content is the <main>.
export function Frame({ org, dark, setDark, children, wide }: { org?: string; dark: boolean; setDark: (d: boolean) => void; children: ReactNode; wide?: boolean }) {
  useLang()
  return (
    <div className="min-h-screen">
      <header className="border-b border-soft bg-surface">
        <div className={`mx-auto flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 ${wide ? 'max-w-6xl' : 'max-w-2xl'}`}>
          <Brand dark={dark} />
          {org && <span className="min-w-0 flex-1 truncate text-sm font-semibold">{org}</span>}
          {!org && <span className="flex-1" />}
          <ThemeToggle dark={dark} setDark={setDark} compact />
          <button type="button" className="btn" onClick={() => logout()}><Icon name="logout" className="size-4" /><span className="ml-2">{t({ en: 'Sign out', ms: 'Log keluar', zh: '退出登录', ta: 'வெளியேறு' })}</span></button>
        </div>
      </header>
      <main id="main" tabIndex={-1} className={`frame-main mx-auto w-full px-4 py-8 ${wide ? 'frame-wide max-w-6xl' : 'max-w-2xl'}`}>{children}</main>
    </div>
  )
}

// Licence key box shared by the gate and the Licence page.
export function KeyForm({ onDone }: { onDone: () => void }) {
  useLang()
  const [key, setKey] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const toast = useToast()
  const id = useId()
  const submit = async () => {
    if (busy) return
    const k = key.replace(/\s+/g, '')
    if (!k.startsWith('LARIS1.')) return setErr(t({ en: 'A licence key starts with LARIS1. Paste the whole key from your email.', ms: 'Kunci lesen bermula dengan LARIS1. Tampal keseluruhan kunci daripada e-mel anda.', zh: '许可证密钥以 LARIS1 开头。请粘贴邮件中的完整密钥。', ta: 'உரிம விசை LARIS1 இல் தொடங்கும். உங்கள் மின்னஞ்சலில் உள்ள முழு விசையையும் ஒட்டவும்.' }))
    setBusy(true); setErr('')
    try { await api('POST', '/license', { key: k }); toast(t({ en: 'Licence activated.', ms: 'Lesen diaktifkan.', zh: '许可证已激活。', ta: 'உரிமம் செயல்படுத்தப்பட்டது.' })); setKey(''); onDone() }
    catch (e) { setErr(e instanceof ApiError || e instanceof Error ? msg(e) : t({ en: 'Could not activate the licence.', ms: 'Tidak dapat mengaktifkan lesen.', zh: '无法激活许可证。', ta: 'உரிமத்தைச் செயல்படுத்த முடியவில்லை.' })) }
    finally { setBusy(false) }
  }
  return (
    <form className="grid gap-3" onSubmit={e => { e.preventDefault(); submit() }}>
      <label className="flex flex-col gap-1 text-sm font-semibold" htmlFor={id}>{t({ en: 'Licence key', ms: 'Kunci lesen', zh: '许可证密钥', ta: 'உரிம விசை' })}
        <textarea id={id} className="input min-h-24 break-all py-2 font-mono font-normal" rows={3} autoComplete="off" autoCapitalize="none" spellCheck={false} placeholder="LARIS1...."
          aria-invalid={err ? true : undefined} aria-describedby={err ? `${id}-e` : `${id}-h`} value={key} onChange={e => { setKey(e.target.value); setErr('') }} />
      </label>
      <p id={`${id}-h`} className="text-sm text-muted">{t({ en: 'It is in the email from LARIS and starts with LARIS1. Paste all of it, even if it runs over several lines.', ms: 'Ia ada dalam e-mel daripada LARIS dan bermula dengan LARIS1. Tampal semuanya, walaupun ia beberapa baris.', zh: '密钥在 LARIS 发送的邮件中，以 LARIS1 开头。即使有多行，也请完整粘贴。', ta: 'இது LARIS அனுப்பிய மின்னஞ்சலில் உள்ளது, LARIS1 இல் தொடங்கும். பல வரிகளாக இருந்தாலும் முழுவதையும் ஒட்டவும்.' })}</p>
      {err && <p id={`${id}-e`} role="alert" className="text-sm text-warn">{err}</p>}
      <div><button type="submit" className="btn btn-primary min-h-11 px-6" aria-disabled={busy || undefined}>{busy ? t({ en: 'Activating...', ms: 'Mengaktifkan...', zh: '正在激活...', ta: 'செயல்படுத்துகிறது...' }) : t({ en: 'Activate', ms: 'Aktifkan', zh: '激活', ta: 'செயல்படுத்து' })}</button></div>
    </form>
  )
}

// A licence the platform operator already issued for this business: one click to activate.
function OfferCard({ offer, onDone }: { offer: NonNullable<License['offer']>; onDone: () => void }) {
  useLang()
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const toast = useToast()
  const go = async () => {
    if (busy) return
    setBusy(true); setErr('')
    try { await api('POST', '/license/accept-offer'); toast(t({ en: 'Licence activated.', ms: 'Lesen diaktifkan.', zh: '许可证已激活。', ta: 'உரிமம் செயல்படுத்தப்பட்டது.' })); onDone() }
    catch (e) {
      setErr(e instanceof ApiError && e.code === 'no_offer' ? t({ en: 'This licence is no longer available. Ask the LARIS team to send it again.', ms: 'Lesen ini tidak lagi tersedia. Minta pasukan LARIS menghantarnya semula.', zh: '此许可证已不可用。请让 LARIS 团队重新发送。', ta: 'இந்த உரிமம் இனி கிடைக்காது. LARIS குழுவிடம் மீண்டும் அனுப்பச் சொல்லுங்கள்.' }) : msg(e))
      if (e instanceof ApiError && e.code === 'no_offer') onDone()
    } finally { setBusy(false) }
  }
  return (
    <section aria-labelledby="lic-o" className="card mb-4 border-l-4 border-l-accent">
      <h2 id="lic-o" className="font-semibold">{t({ en: 'A licence is ready for your business', ms: 'Lesen sedia untuk perniagaan anda', zh: '您的企业有一个许可证已就绪', ta: 'உங்கள் வணிகத்திற்கான உரிமம் தயாராக உள்ளது' })}</h2>
      <p className="mt-1">{t({ en: `${offer.name}, ${offer.seats} seats${offer.expires_at ? `, valid until ${fmtDate(offer.expires_at)}` : ', with no end date'}.`, ms: `${offer.name}, ${offer.seats} tempat${offer.expires_at ? `, sah sehingga ${fmtDate(offer.expires_at)}` : ', tanpa tarikh tamat'}.`, zh: `${offer.name}，${offer.seats} 个席位${offer.expires_at ? `，有效期至 ${fmtDate(offer.expires_at)}` : '，永久有效'}。`, ta: `${offer.name}, ${offer.seats} இடங்கள், ${offer.expires_at ? `${fmtDate(offer.expires_at)} வரை செல்லுபடியாகும்` : 'முடிவு தேதி இல்லை'}.` })}</p>
      {err && <p role="alert" className="mt-2 text-sm text-warn">{err}</p>}
      <button type="button" className="btn btn-primary mt-3" aria-disabled={busy || undefined} onClick={go}>{busy ? t({ en: 'Activating...', ms: 'Mengaktifkan...', zh: '正在激活...', ta: 'செயல்படுத்துகிறது...' }) : t({ en: 'Activate licence', ms: 'Aktifkan lesen', zh: '激活许可证', ta: 'உரிமத்தைச் செயல்படுத்து' })}</button>
    </section>
  )
}
// The offer card (when there is an offer) with the paste-a-key box tucked under it; just the box otherwise.
function Activate({ lic, onDone }: { lic: License; onDone: () => void }) {
  useLang()
  return <>
    {lic.offer && <OfferCard offer={lic.offer} onDone={onDone} />}
    <details className="card"><summary className="cursor-pointer font-semibold">{t({ en: 'Have a key instead?', ms: 'Ada kunci sebaliknya?', zh: '改用密钥？', ta: 'அதற்குப் பதிலாக விசை உள்ளதா?' })}</summary><div className="mt-3"><KeyForm onDone={onDone} /></div></details>
  </>
}

const WHY: Record<string, Text> = {
  missing: { en: 'No licence is installed yet.', ms: 'Belum ada lesen dipasang.', zh: '尚未安装许可证。', ta: 'உரிமம் இன்னும் நிறுவப்படவில்லை.' },
  expired: { en: 'The licence has expired.', ms: 'Lesen telah tamat tempoh.', zh: '许可证已过期。', ta: 'உரிமம் காலாவதியாகிவிட்டது.' },
  invalid: { en: 'The installed licence is not valid.', ms: 'Lesen yang dipasang tidak sah.', zh: '已安装的许可证无效。', ta: 'நிறுவப்பட்ட உரிமம் செல்லாதது.' },
  check_required: { en: 'This server could not reach the LARIS licence service for 14 days, so changes are paused. Nothing is lost.', ms: 'Pelayan ini tidak dapat menghubungi perkhidmatan lesen LARIS selama 14 hari, jadi perubahan dijeda. Tiada apa yang hilang.', zh: '此服务器已连续 14 天无法连接 LARIS 许可证服务，因此更改已暂停。数据不会丢失。', ta: 'இந்தச் சேவையகம் 14 நாட்களாக LARIS உரிமச் சேவையை அடைய முடியவில்லை, எனவே மாற்றங்கள் இடைநிறுத்தப்பட்டுள்ளன. எதுவும் இழக்கப்படவில்லை.' },
  clock_unverified: { en: 'The server could not confirm today\'s date, so the licence cannot be checked. Try again in a moment.', ms: 'Pelayan tidak dapat mengesahkan tarikh hari ini, jadi lesen tidak dapat disemak. Cuba lagi sebentar lagi.', zh: '服务器无法确认今天的日期，因此无法检查许可证。请稍后再试。', ta: 'இன்றைய தேதியை சேவையகத்தால் உறுதிப்படுத்த முடியவில்லை, எனவே உரிமத்தைச் சரிபார்க்க முடியாது. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.' },
}

// Full-page screen when licensing is enforced and the licence is not usable. Owners activate, staff are told to ask the owner.
export function LicenceGate({ lic, owner, org, dark, setDark, reload, onReadOnly }: { lic: License; owner: boolean; org: string; dark: boolean; setDark: (d: boolean) => void; reload: () => void; onReadOnly: () => void }) {
  useLang()
  // The platform operator's own workspace needs no licence to issue them: go straight to that page.
  useIssuerProbe()
  const operator = issuerOn()
  const bill = useBilling(owner)
  const pays = !!bill.data?.available, unpaid = pays && lic.status === 'expired'
  useEffect(() => { if (operator && !lic.offer) location.replace('#/issuer') }, [operator, lic.offer])  // unless a licence is waiting here for them too
  // A new owner with no key yet answers the plan finder first (once: the answer is remembered).
  useEffect(() => { if (owner && lic.status === 'missing' && !OWN && !lic.offer && lic.chosen_plan === undefined && !sessionStorage.getItem('laris.start')) { sessionStorage.setItem('laris.start', '1'); location.replace('#/start') } }, [owner, lic])  // once a visit: Skip can never bounce back
  useEffect(() => { document.title = `${t({ en: 'Licence', ms: 'Lesen', zh: '许可证', ta: 'உரிமம்' })} · ${org}`; focusTop() }, [org])
  return (
    <Frame org={org} dark={dark} setDark={setDark} wide={owner}>
      <div className={owner ? 'mx-auto grid max-w-5xl items-start gap-x-8 gap-y-4 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]' : ''}>
      {owner ? <><div className="lg:col-span-2">
        <h1 tabIndex={-1} className="text-2xl font-bold tracking-tight">{unpaid ? t({ en: 'Your LARIS plan is unpaid', ms: 'Pelan LARIS anda belum dibayar', zh: '您的 LARIS 套餐尚未付款', ta: 'உங்கள் LARIS திட்டம் செலுத்தப்படவில்லை' }) : pays ? t({ en: 'Choose your plan', ms: 'Pilih pelan anda', zh: '选择您的套餐', ta: 'உங்கள் திட்டத்தைத் தேர்ந்தெடுங்கள்' }) : t({ en: 'Activate your licence', ms: 'Aktifkan lesen anda', zh: '激活您的许可证', ta: 'உங்கள் உரிமத்தைச் செயல்படுத்துங்கள்' })}</h1>
        <p className="mt-1 text-muted">{pays ? t(unpaid ? { en: `New work for ${org} is paused. Everything is still here to read and download. Pay, and it opens again by itself.`, ms: `Kerja baharu untuk ${org} dijeda. Semuanya masih boleh dibaca dan dimuat turun. Bayar, dan ia dibuka semula sendiri.`, zh: `${org} 的新操作已暂停。所有内容仍可查看和下载。付款后会自动恢复。`, ta: `${org} க்கான புதிய வேலைகள் இடைநிறுத்தப்பட்டுள்ளன. அனைத்தையும் படிக்கலாம், பதிவிறக்கலாம். செலுத்தியதும் தானாகத் திறக்கும்.` } : { en: `Pay for a month or a year and ${org} opens at once.`, ms: `Bayar untuk sebulan atau setahun dan ${org} terus dibuka.`, zh: `按月或按年付款后，${org} 立即开通。`, ta: `ஒரு மாதம் அல்லது ஆண்டுக்குச் செலுத்தினால் ${org} உடனே திறக்கும்.` }) : <>{WHY[lic.status] ? t(WHY[lic.status]) : ''} {t({ en: `Paste the licence key we emailed you to unlock changes for ${org}.`, ms: `Tampal kunci lesen yang kami e-melkan kepada anda untuk membuka kunci perubahan bagi ${org}.`, zh: `请粘贴我们通过邮件发给您的许可证密钥，以解除 ${org} 的修改限制。`, ta: `${org} க்கான மாற்றங்களைத் திறக்க நாங்கள் மின்னஞ்சலில் அனுப்பிய உரிம விசையை ஒட்டவும்.` })}</>}</p>
        </div><div>
        {lic.status !== 'check_required' && <BillingCard s={bill} halted onPaid={reload} />}
        {lic.status === 'check_required' ? <LinkCheck reload={reload} /> : <div className="mt-4">{lic.offer || pays ? <Activate lic={lic} onDone={reload} /> : <div className="card"><KeyForm onDone={reload} /></div>}</div>}
      </div></> : <div>
        <h1 tabIndex={-1} className="text-2xl font-semibold tracking-tight">{t({ en: 'Licence needed', ms: 'Lesen diperlukan', zh: '需要许可证', ta: 'உரிமம் தேவை' })}</h1>
        <p className="mt-2">{t({ en: "Your organisation's licence has expired or is missing. Ask the owner to activate it.", ms: 'Lesen organisasi anda telah tamat tempoh atau tiada. Minta pemilik mengaktifkannya.', zh: '您所在组织的许可证已过期或缺失。请让所有者激活它。', ta: 'உங்கள் நிறுவனத்தின் உரிமம் காலாவதியாகிவிட்டது அல்லது இல்லை. அதைச் செயல்படுத்த உரிமையாளரிடம் கேளுங்கள்.' })}</p>
      </div>}
      <div className={owner ? 'grid gap-4 lg:mt-4' : ''}>
      {owner && lic.status !== 'check_required' && !unpaid && <section aria-labelledby="gate-no" className="card">
        <h2 id="gate-no" className="font-semibold">{t({ en: 'No licence yet?', ms: 'Belum ada lesen?', zh: '还没有许可证？', ta: 'இன்னும் உரிமம் இல்லையா?' })}</h2>
        <p className="mt-1 text-sm text-muted">{t(OWN ? { en: 'LARIS on your own server needs a licence key from the LARIS team.', ms: 'LARIS di pelayan anda sendiri memerlukan kunci lesen daripada pasukan LARIS.', zh: '在自己的服务器上使用 LARIS，需要 LARIS 团队提供的许可证密钥。', ta: 'உங்கள் சொந்த சேவையகத்தில் LARIS க்கு LARIS குழுவின் உரிம விசை தேவை.' } : { en: 'Answer four questions to see which plan fits. The Free plan costs nothing.', ms: 'Jawab empat soalan untuk melihat pelan yang sesuai. Pelan Percuma tidak dikenakan bayaran.', zh: '回答四个问题，看看哪个套餐适合您。免费套餐无需付费。', ta: 'எந்தத் திட்டம் பொருந்தும் என்று பார்க்க நான்கு கேள்விகளுக்குப் பதிலளிக்கவும். இலவசத் திட்டத்திற்குக் கட்டணம் இல்லை.' })}</p>
        <div className="mt-3 flex flex-wrap gap-2">{!OWN && <a className="btn min-h-11" href="#/start">{t({ en: 'Find your plan', ms: 'Cari pelan anda', zh: '找到适合您的套餐', ta: 'உங்கள் திட்டத்தைக் கண்டறியுங்கள்' })}</a>}
          {!pays && <a className="btn min-h-11" href="#/purchase">{t({ en: 'Request a licence', ms: 'Mohon lesen', zh: '申请许可证', ta: 'உரிமம் கோருங்கள்' })}</a>}</div>
      </section>}
      <section className={owner ? 'card' : 'card mt-6'}>
        <h2 className="font-semibold">{t({ en: 'Continue in read-only mode', ms: 'Teruskan dalam mod baca sahaja', zh: '以只读模式继续', ta: 'படிக்க மட்டும் பயன்முறையில் தொடரவும்' })}</h2>
        <p className="mt-1 text-sm text-muted">{t({ en: 'You can look at everything, but anything that saves or sends is blocked until the licence is active.', ms: 'Anda boleh melihat semuanya, tetapi apa-apa yang menyimpan atau menghantar disekat sehingga lesen aktif.', zh: '您可以查看所有内容，但在许可证生效前，所有保存或发送操作都会被阻止。', ta: 'நீங்கள் அனைத்தையும் பார்க்கலாம், ஆனால் உரிமம் செயலில் வரும் வரை சேமிப்பது அல்லது அனுப்புவது தடுக்கப்படும்.' })}</p>
        <button type="button" className="btn mt-3" onClick={onReadOnly}>{t({ en: 'Continue in read-only mode', ms: 'Teruskan dalam mod baca sahaja', zh: '以只读模式继续', ta: 'படிக்க மட்டும் பயன்முறையில் தொடரவும்' })}</button>
      </section>
      </div>
      </div>
      {lic.status === 'clock_unverified' && <p className="mt-4"><button type="button" className="btn" onClick={reload}>{t({ en: 'Check again', ms: 'Semak semula', zh: '重新检查', ta: 'மீண்டும் சரிபார்' })}</button></p>}
    </Frame>
  )
}

// Enterprise: the server could not reach the LARIS licence service for 14 days. Fixing the server's internet access and pressing the button is the whole cure.
function LinkCheck({ reload }: { reload: () => void }) {
  const run = useAction()
  const toast = useToast()
  const check = () => void run.run(async () => { await api('POST', '/license/check'); reload(); toast(t({ en: 'Asked the licence service.', ms: 'Telah bertanya kepada perkhidmatan lesen.', zh: '已询问许可证服务。', ta: 'உரிமச் சேவையிடம் கேட்கப்பட்டது.' })) })
  return (
    <div className="card mt-4">
      <p>{t({ en: 'Ask your IT person to check that this server can open the LARIS licence service address (LARIS_CLOUD_URL in its settings) over the internet. Then press the button.', ms: 'Minta orang IT anda menyemak bahawa pelayan ini boleh membuka alamat perkhidmatan lesen LARIS (LARIS_CLOUD_URL dalam tetapannya) melalui internet. Kemudian tekan butang.', zh: '请让您的 IT 人员确认此服务器能通过互联网访问 LARIS 许可证服务地址（其设置中的 LARIS_CLOUD_URL）。然后点击按钮。', ta: 'இந்தச் சேவையகம் LARIS உரிமச் சேவை முகவரியை (அதன் அமைப்புகளில் LARIS_CLOUD_URL) இணையம் வழியாகத் திறக்க முடியுமா என்று உங்கள் IT நபரிடம் சரிபார்க்கச் சொல்லுங்கள். பிறகு பொத்தானை அழுத்துங்கள்.' })}</p>
      <ActionError err={run.err} onRetry={check} label={t({ en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயல்' })} />
      <button type="button" className="btn btn-primary mt-3" disabled={run.busy} onClick={check}>{t({ en: 'Check now', ms: 'Semak sekarang', zh: '立即检查', ta: 'இப்போது சரிபார்' })}</button>
    </div>
  )
}

// Slim notice above the page: read-only, or a licence about to end. Nothing when licensing is not enforced.
export function LicenceBanner({ lic, owner }: { lic?: License; owner: boolean }) {
  useLang()
  if (!lic?.enforced) return null
  const ro = lic.read_only
  const link = lic.link && lic.link.days_left <= 7 && !ro ? lic.link.days_left : null  // Enterprise: the licence service has not answered for a week or more
  if (!ro && lic.status !== 'expiring' && lic.status !== 'overdue' && link === null) return null
  const d = lic.days_left ?? 0
  return (
    <div role="region" aria-label={t({ en: 'Licence notice', ms: 'Notis lesen', zh: '许可证通知', ta: 'உரிம அறிவிப்பு' })} className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 bg-warn-bg px-4 py-2 text-center text-sm text-warn">
      <span>{lic.status === 'overdue' ? t({ en: `The LARIS bill is overdue. Everything works until ${fmtDate(lic.halts_at ?? null)}, then changes pause.`, ms: `Bil LARIS tertunggak. Semuanya berfungsi hingga ${fmtDate(lic.halts_at ?? null)}, kemudian perubahan dijeda.`, zh: `LARIS 账单已逾期。${fmtDate(lic.halts_at ?? null)} 前一切照常，之后将暂停修改。`, ta: `LARIS பில் நிலுவையில் உள்ளது. ${fmtDate(lic.halts_at ?? null)} வரை அனைத்தும் இயங்கும், பிறகு மாற்றங்கள் இடைநிறுத்தப்படும்.` }) : link !== null && lic.status !== 'expiring' ? t({ en: `This server has not reached the LARIS licence service for a while. Changes pause in ${link} ${link === 1 ? 'day' : 'days'} unless it does.`, ms: `Pelayan ini sudah lama tidak dapat menghubungi perkhidmatan lesen LARIS. Perubahan dijeda dalam ${link} hari melainkan ia berjaya.`, zh: `此服务器已有一段时间无法连接 LARIS 许可证服务。若不恢复，${link} 天后将暂停更改。`, ta: `இந்தச் சேவையகம் சிறிது காலமாக LARIS உரிமச் சேவையை அடையவில்லை. அது நடக்காவிட்டால் ${link} நாளில் மாற்றங்கள் இடைநிறுத்தப்படும்.` }) : ro ? t({ en: 'Read-only mode: the licence is missing or expired, so changes are blocked.', ms: 'Mod baca sahaja: lesen tiada atau telah tamat tempoh, jadi perubahan disekat.', zh: '只读模式：许可证缺失或已过期，因此无法进行修改。', ta: 'படிக்க மட்டும் பயன்முறை: உரிமம் இல்லை அல்லது காலாவதியாகிவிட்டது, எனவே மாற்றங்கள் தடுக்கப்படுகின்றன.' }) : t({ en: `Your licence ends in ${days(d)}.`, ms: `Lesen anda tamat dalam ${days(d)}.`, zh: `您的许可证将在 ${days(d)}后到期。`, ta: `உங்கள் உரிமம் ${days(d)} இல் முடிவடைகிறது.` })}</span>
      <span className="flex gap-3 font-semibold">
        <a className="underline underline-offset-2" href="#/licence">{owner ? t({ en: 'Open licence', ms: 'Buka lesen', zh: '打开许可证', ta: 'உரிமத்தைத் திற' }) : t({ en: 'See licence status', ms: 'Lihat status lesen', zh: '查看许可证状态', ta: 'உரிம நிலையைப் பார்' })}</a>
        {owner && lic.status !== 'overdue' && <a className="underline underline-offset-2" href="#/purchase">{ro ? t({ en: 'Get a licence', ms: 'Dapatkan lesen', zh: '获取许可证', ta: 'உரிமம் பெறுங்கள்' }) : t({ en: 'Request a renewal', ms: 'Mohon pembaharuan', zh: '申请续期', ta: 'புதுப்பிக்கக் கோரு' })}</a>}
      </span>
    </div>
  )
}

export function LicenceView({ owner }: { owner: boolean }) {
  const { lic, reload } = useLicense()
  useLang()
  const bill = useBilling(owner)
  const title = t({ en: 'Licence', ms: 'Lesen', zh: '许可证', ta: 'உரிமம்' })
  if (!lic) return <><PageHeader title={title} /><Skeleton rows={3} shape="text" /></>
  if (!lic.enforced) return <><PageHeader title={title} /><EmptyState title={t({ en: 'Licensing is not switched on here.', ms: 'Pelesenan tidak dihidupkan di sini.', zh: '此处未启用许可证。', ta: 'இங்கே உரிமம் இயக்கப்படவில்லை.' })} hint={t({ en: 'Nothing to activate. Every feature is available.', ms: 'Tiada apa yang perlu diaktifkan. Semua ciri tersedia.', zh: '无需激活。所有功能均可使用。', ta: 'செயல்படுத்த எதுவும் இல்லை. அனைத்து அம்சங்களும் கிடைக்கின்றன.' })} /></>
  const dl = lic.days_left
  const row = (k: string, v: ReactNode) => <><dt className="text-muted">{k}</dt><dd className="font-semibold">{v}</dd></>
  return (
    <>
      <PageHeader title={title} description={bill.data?.available ? t({ en: 'Your plan, seats and bills.', ms: 'Pelan, tempat dan bil anda.', zh: '您的套餐、席位和账单。', ta: 'உங்கள் திட்டம், இடங்கள் மற்றும் பில்கள்.' }) : owner ? t({ en: 'Your plan, seats and expiry. Activate a new key here to renew.', ms: 'Pelan, tempat dan tarikh tamat anda. Aktifkan kunci baharu di sini untuk memperbaharui.', zh: '您的套餐、席位和到期日。在此激活新密钥即可续期。', ta: 'உங்கள் திட்டம், இடங்கள் மற்றும் காலாவதி. புதுப்பிக்க இங்கே புதிய விசையைச் செயல்படுத்துங்கள்.' }) : t({ en: 'The licence status of your organisation. Only the owner can change it.', ms: 'Status lesen organisasi anda. Hanya pemilik boleh mengubahnya.', zh: '您所在组织的许可证状态。只有所有者可以更改。', ta: 'உங்கள் நிறுவனத்தின் உரிம நிலை. உரிமையாளர் மட்டுமே மாற்ற முடியும்.' })} />
      {owner && lic.offer && <div className="max-w-xl" data-guide="lic-offer"><OfferCard offer={lic.offer} onDone={reload} /></div>}
      {lic.clock?.rollback && <p role="alert" className="card mb-4 border-warn bg-warn-bg text-warn">{t({ en: 'The computer clock appears to have been set back. Licence checks may be wrong until the date is corrected.', ms: 'Jam komputer nampaknya telah diundurkan. Semakan lesen mungkin tidak tepat sehingga tarikh dibetulkan.', zh: '电脑时钟似乎被调回过。在日期更正之前，许可证检查可能不准确。', ta: 'கணினி கடிகாரம் பின்னோக்கி அமைக்கப்பட்டதாகத் தெரிகிறது. தேதி சரிசெய்யப்படும் வரை உரிமச் சோதனைகள் தவறாக இருக்கலாம்.' })}</p>}
      <section aria-labelledby="lic-s" className="card max-w-xl" data-guide="lic-status">
        <h2 id="lic-s" className="sr-only">{t({ en: 'Licence status', ms: 'Status lesen', zh: '许可证状态', ta: 'உரிம நிலை' })}</h2>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
          {row(t({ en: 'Status', ms: 'Status', zh: '状态', ta: 'நிலை' }), <span className={`badge ${lic.read_only ? 'badge-warn' : ''}`}>{t(STATUS[lic.status])}</span>)}
          {row(t({ en: 'Plan', ms: 'Pelan', zh: '套餐', ta: 'திட்டம்' }), lic.plan ? planName(lic.plan, lic.custom) : t({ en: 'None', ms: 'Tiada', zh: '无', ta: 'இல்லை' }))}
          {row(t({ en: 'Seats', ms: 'Tempat', zh: '席位', ta: 'இடங்கள்' }), lic.seats === null ? t({ en: `${lic.seats_used} in use`, ms: `${lic.seats_used} digunakan`, zh: `已使用 ${lic.seats_used}`, ta: `${lic.seats_used} பயன்பாட்டில்` }) : t({ en: `${lic.seats_used} of ${lic.seats} in use`, ms: `${lic.seats_used} daripada ${lic.seats} digunakan`, zh: `已使用 ${lic.seats_used} / ${lic.seats}`, ta: `${lic.seats} இல் ${lic.seats_used} பயன்பாட்டில்` }))}
          {row(t({ en: 'Expires', ms: 'Tamat tempoh', zh: '到期', ta: 'காலாவதி' }), lic.expires_at ? `${fmtDate(lic.expires_at)}${dl === null ? '' : dl < 0 ? ' ' + t({ en: `(${days(-dl)} ago)`, ms: `(${days(-dl)} lalu)`, zh: `（${days(-dl)}前）`, ta: `(${days(-dl)} முன்பு)` }) : ' ' + t({ en: `(${days(dl)} left)`, ms: `(${days(dl)} lagi)`, zh: `（还剩 ${days(dl)}）`, ta: `(${days(dl)} மீதம்)` })}` : lic.plan && lic.plan !== 'free' ? t({ en: 'No end date', ms: 'Tiada tarikh tamat', zh: '永久有效', ta: 'முடிவு தேதி இல்லை' }) : unset())}
          {row(t({ en: 'Date checked by', ms: 'Tarikh disemak melalui', zh: '日期检查方式', ta: 'தேதி சரிபார்க்கப்பட்ட முறை' }), !lic.clock ? t({ en: 'Not checked', ms: 'Belum disemak', zh: '未检查', ta: 'சரிபார்க்கப்படவில்லை' }) : lic.clock.source === 'ntp' ? t({ en: 'Verified by internet time', ms: 'Disahkan melalui masa internet', zh: '通过网络时间验证', ta: 'இணைய நேரத்தால் சரிபார்க்கப்பட்டது' }) : t({ en: "This computer's clock", ms: 'Jam komputer ini', zh: '此电脑的时钟', ta: 'இந்தக் கணினியின் கடிகாரம்' }))}
        </dl>
        {lic.read_only && <p className="mt-3 text-sm text-warn">{t({ en: 'Read-only mode is on: you can look but changes are blocked.', ms: 'Mod baca sahaja dihidupkan: anda boleh melihat tetapi perubahan disekat.', zh: '只读模式已开启：您可以查看，但无法修改。', ta: 'படிக்க மட்டும் பயன்முறை இயக்கத்தில் உள்ளது: பார்க்கலாம் ஆனால் மாற்றங்கள் தடுக்கப்படும்.' })}</p>}
      </section>
      {owner && <BillingCard s={bill} due={lic.status === 'overdue' || lic.status === 'expired'} onPaid={reload} />}
      {owner ? (
        <section aria-labelledby="lic-a" className="card mt-4 max-w-xl" data-guide="lic-activate">
          {lic.offer || bill.data?.available ? <details><summary id="lic-a" className="cursor-pointer font-semibold">{t({ en: 'Have a key instead?', ms: 'Ada kunci sebaliknya?', zh: '改用密钥？', ta: 'அதற்குப் பதிலாக விசை உள்ளதா?' })}</summary><div className="mt-3"><KeyForm onDone={reload} /></div></details>
            : <><h2 id="lic-a" className="mb-2 font-semibold">{t({ en: 'Activate or renew', ms: 'Aktifkan atau perbaharui', zh: '激活或续期', ta: 'செயல்படுத்து அல்லது புதுப்பி' })}</h2><KeyForm onDone={reload} /></>}
          {!bill.data?.available && <p className="mt-3 text-sm">{t({ en: 'Need a new key?', ms: 'Perlukan kunci baharu?', zh: '需要新密钥？', ta: 'புதிய விசை தேவையா?' })} <a className="link" data-guide="lic-request" href="#/purchase">{t({ en: 'Request a licence', ms: 'Mohon lesen', zh: '申请许可证', ta: 'உரிமம் கோருங்கள்' })}</a></p>}
        </section>
      ) : <p className="mt-4 max-w-xl text-sm text-muted">{t({ en: 'Ask the owner to activate or renew the licence.', ms: 'Minta pemilik mengaktifkan atau memperbaharui lesen.', zh: '请让所有者激活或续期许可证。', ta: 'உரிமத்தைச் செயல்படுத்த அல்லது புதுப்பிக்க உரிமையாளரிடம் கேளுங்கள்.' })}</p>}
    </>
  )
}

const USE_FREE = { en: 'Use the Free plan', ms: 'Guna pelan Percuma', zh: '使用免费套餐', ta: 'இலவசத் திட்டத்தைப் பயன்படுத்து' }
interface Plan { key: string; name: string; seats: number; price: string; slots?: Slots }
export function PurchaseView({ owner, backHref }: { owner: boolean; backHref: string }) {
  useLang()
  const org = useContext(OrgCtx)
  const s = useFetch<{ plans: Plan[] }>('/license/plans')
  const bill = useBilling(owner)
  const desk = useFetch<{ here: boolean }>('/ticket-desk')  // here: false = a customer's own server, whose requests we would never see
  const pays = !!bill.data?.available && desk.data?.here !== false
  const [ask, setAsk] = useState(false)  // the request form instead of paying
  const [plan, setPlan] = useState('')
  const [seats, setSeats] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)
  const done = useRef<HTMLDivElement>(null)
  const plans = s.data?.plans ?? []
  const { lic, reload } = useLicense()
  const picked = lic?.chosen_plan
  const isOpen = (p: Plan) => p.slots?.left !== 0 || p.key === lic?.plan  // one's own plan stays open to it
  const free = plans.find(p => p.key === 'free')
  const canFree = lic?.status === 'missing' && !!free?.slots?.left  // it signed up while Free was full; now there is a place
  const choices = plans.filter(p => p.key !== 'free' || (lic?.status !== 'free' && !canFree))  // Free needs no request: it is the plan now, or the button takes it
  const act = useAction()
  const takeFree = () => act.run(async () => { await api('POST', '/license/free'); reload(); location.hash = '#/licence' })
  useEffect(() => { if (choices.length && !choices.some(x => x.key === plan)) { const p = choices.find(x => x.key === picked && isOpen(x)) ?? choices.find(isOpen) ?? choices[0]; setPlan(p.key); setSeats(String(p.seats)) } }, [plans, plan, picked, lic?.status])
  useEffect(() => { if (sent) done.current?.focus() }, [sent])
  const email = (getAccount() ?? '').includes('@') ? getAccount() : t({ en: 'the email address on your account', ms: 'alamat e-mel pada akaun anda', zh: '您账户上的邮箱地址', ta: 'உங்கள் கணக்கில் உள்ள மின்னஞ்சல் முகவரி' })
  const submit = async () => {
    if (busy) return
    const n = Number(seats)
    if (!plan) return setErr(t({ en: 'Choose a plan.', ms: 'Pilih pelan.', zh: '请选择套餐。', ta: 'திட்டத்தைத் தேர்ந்தெடுக்கவும்.' }))
    if (!Number.isInteger(n) || n < 1 || n > 1000) return setErr(t({ en: 'Seats must be a whole number from 1 to 1000.', ms: 'Bilangan tempat mesti nombor bulat dari 1 hingga 1000.', zh: '席位数必须是 1 到 1000 之间的整数。', ta: 'இடங்கள் 1 முதல் 1000 வரையிலான முழு எண்ணாக இருக்க வேண்டும்.' }))
    setBusy(true); setErr('')
    try { await api('POST', '/license/request', { plan, seats: n, note: note.trim() || undefined }); setSent(true) }
    catch (e) {
      setErr(e instanceof ApiError && e.code === 'email_needed' ? t({ en: 'Your account needs a verified email before we can send a licence. Add a verified email to the owner account, then try again.', ms: 'Akaun anda memerlukan e-mel yang disahkan sebelum kami boleh menghantar lesen. Tambah e-mel yang disahkan pada akaun pemilik, kemudian cuba lagi.', zh: '您的账户需要已验证的邮箱，我们才能发送许可证。请为所有者账户添加已验证的邮箱，然后重试。', ta: 'நாங்கள் உரிமத்தை அனுப்பும் முன் உங்கள் கணக்கிற்கு சரிபார்க்கப்பட்ட மின்னஞ்சல் தேவை. உரிமையாளர் கணக்கில் சரிபார்க்கப்பட்ட மின்னஞ்சலைச் சேர்த்து, மீண்டும் முயற்சிக்கவும்.' }) : msg(e))
    } finally { setBusy(false) }
  }
  return (
    <>
      <PageHeader back={{ href: backHref, label: t({ en: 'Back', ms: 'Kembali', zh: '返回', ta: 'பின்' }) }} title={pays ? t({ en: 'Choose a plan', ms: 'Pilih pelan', zh: '选择套餐', ta: 'திட்டத்தைத் தேர்ந்தெடு' }) : t({ en: 'Get a licence', ms: 'Dapatkan lesen', zh: '获取许可证', ta: 'உரிமம் பெறுங்கள்' })} description={desk.data?.here === false ? undefined : pays ? t({ en: 'Pick a plan and pay for a month or a year. Your account opens as soon as the payment is confirmed.', ms: 'Pilih pelan dan bayar untuk sebulan atau setahun. Akaun anda dibuka sebaik sahaja bayaran disahkan.', zh: '选择套餐，按月或按年付款。付款确认后账户立即开通。', ta: 'திட்டத்தைத் தேர்ந்தெடுத்து ஒரு மாதம் அல்லது ஆண்டுக்குச் செலுத்துங்கள். கட்டணம் உறுதியானதும் உங்கள் கணக்கு திறக்கும்.' }) : t({ en: 'Choose a plan and send it to us. Online payment is not open yet, so we email you how to pay and open the plan after that.', ms: 'Pilih pelan dan hantarkan kepada kami. Bayaran dalam talian belum dibuka, jadi kami akan e-mel cara membayar dan membuka pelan selepas itu.', zh: '选择套餐并提交给我们。在线付款尚未开放，我们会通过邮件告诉您付款方式，之后开通套餐。', ta: 'திட்டத்தைத் தேர்ந்தெடுத்து எங்களுக்கு அனுப்புங்கள். இணையவழிக் கட்டணம் இன்னும் திறக்கப்படவில்லை; எப்படிச் செலுத்துவது என்று மின்னஞ்சல் அனுப்பி, பிறகு திட்டத்தைத் திறப்போம்.' })} />
      {!owner ? <p role="alert" className="card max-w-xl text-muted">{t({ en: 'Only the owner can request a licence. Ask the owner.', ms: 'Hanya pemilik boleh memohon lesen. Minta pemilik.', zh: '只有所有者可以申请许可证。请联系所有者。', ta: 'உரிமையாளர் மட்டுமே உரிமம் கோர முடியும். உரிமையாளரிடம் கேளுங்கள்.' })}</p> : sent ? (
        <div ref={done} tabIndex={-1} role="status" className="card max-w-xl border-l-4 border-l-accent">
          <h2 className="font-semibold">{t({ en: 'Request sent', ms: 'Permohonan dihantar', zh: '申请已发送', ta: 'கோரிக்கை அனுப்பப்பட்டது' })}</h2>
          <p className="mt-1">{t({ en: `We emailed you and our team. We will send your licence key to ${email}.`, ms: `Kami telah e-mel kepada anda dan pasukan kami. Kami akan menghantar kunci lesen anda ke ${email}.`, zh: `我们已向您和我们的团队发送了邮件。我们会把您的许可证密钥发送到 ${email}。`, ta: `நாங்கள் உங்களுக்கும் எங்கள் குழுவுக்கும் மின்னஞ்சல் அனுப்பினோம். உங்கள் உரிம விசையை ${email} க்கு அனுப்புவோம்.` })}</p>
          <p className="mt-3"><a className="link" href={backHref}>{t({ en: 'Back', ms: 'Kembali', zh: '返回', ta: 'பின்' })}</a></p>
        </div>
      ) : desk.loading || (bill.loading && !bill.data) ? <Skeleton rows={3} shape="cards" /> : desk.data?.here === false ? (
        <div className="card max-w-xl">
          <h2 className="font-semibold">{t({ en: 'Ask the LARIS team', ms: 'Tanya pasukan LARIS', zh: '联系 LARIS 团队', ta: 'LARIS குழுவிடம் கேளுங்கள்' })}</h2>
          <p className="mb-4 mt-1">{t({ en: `This is your own server, so a request does not reach us by itself. Write to us: we answer by email, agree the price with you and send a key for ${email}.`, ms: `Ini pelayan anda sendiri, jadi permohonan tidak sampai kepada kami dengan sendirinya. Tulis kepada kami: kami membalas melalui e-mel, mempersetujui harga dan menghantar kunci untuk ${email}.`, zh: `这是您自己的服务器，申请不会自动送达我们。请给我们写信：我们会通过邮件回复、商定价格，并发送适用于 ${email} 的密钥。`, ta: `இது உங்கள் சொந்த சேவையகம், எனவே கோரிக்கை தானாக எங்களை வந்தடையாது. எங்களுக்கு எழுதுங்கள்: மின்னஞ்சலில் பதிலளித்து, விலையை ஒப்புக்கொண்டு, ${email} க்கான விசையை அனுப்புவோம்.` })}</p>
          <ContactUs subject="LARIS Enterprise licence" body={`Business: ${org}\nLicence email: ${getAccount()?.includes('@') ? getAccount() : ''}\nHow many people will use LARIS: \n`} />
        </div>
      ) : pays && !ask ? <>
        <PlanPicker d={bill.data!} first={picked} />
        <EveryPlan />
        {free?.slots && <p className="mt-6">LARIS Free <Places s={free.slots} /></p>}
        {canFree && <div className="mt-2"><button type="button" className="btn" aria-disabled={act.busy || undefined} onClick={() => void takeFree()}>{t(USE_FREE)}</button><ActionError err={act.err} onRetry={() => void takeFree()} label={t(USE_FREE)} /></div>}
        <p className="mt-6 text-sm text-muted">{t({ en: 'Want the Free plan, or LARIS Enterprise on your own server?', ms: 'Mahu pelan Percuma, atau LARIS Enterprise di pelayan anda sendiri?', zh: '想要免费套餐，或在自己服务器上运行 LARIS Enterprise？', ta: 'இலவசத் திட்டமா, அல்லது உங்கள் சொந்தச் சேவையகத்தில் LARIS Enterprise வேண்டுமா?' })} <button type="button" className="link" onClick={() => setAsk(true)}>{t({ en: 'Send us a request', ms: 'Hantar permohonan', zh: '向我们提交申请', ta: 'கோரிக்கை அனுப்பு' })}</button></p>
      </> : (
        <>
          <Async2 s={s} />
          {!s.loading && !s.error && plans.length === 0 && <EmptyState title={t({ en: 'No plans are available yet.', ms: 'Belum ada pelan tersedia.', zh: '暂无可用套餐。', ta: 'திட்டங்கள் எதுவும் இன்னும் கிடைக்கவில்லை.' })} />}
          {plans.length > 0 && <>
            <ul aria-label={t({ en: 'Plans', ms: 'Pelan', zh: '套餐', ta: 'திட்டங்கள்' })} className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {plans.map(p => (
                <li key={p.key} className={`card ${p.key === plan ? 'border-accent' : ''} ${p.key === 'enterprise' ? 'sm:col-span-2 lg:col-span-4' : ''}`}>
                  <h2 className="text-lg font-semibold">{p.name}</h2>
                  {p.key === lic?.plan && <p className="text-sm font-semibold">{t({ en: 'Your plan now', ms: 'Pelan anda sekarang', zh: '您当前的套餐', ta: 'உங்கள் தற்போதைய திட்டம்' })}</p>}
                  {p.key === plan && <p className="text-sm font-semibold text-accent">{t({ en: 'Selected', ms: 'Dipilih', zh: '已选', ta: 'தேர்ந்தெடுக்கப்பட்டது' })}</p>}
                  <p className="text-sm text-muted">{t({ en: `${p.seats} ${p.seats === 1 ? 'seat' : 'seats'}`, ms: `${p.seats} tempat`, zh: `${p.seats} 个席位`, ta: `${p.seats} இடங்கள்` })}</p>
                  {p.slots ? <Places s={p.slots} /> : p.key === 'enterprise' && plans.some(x => x.slots) && <p className="text-sm font-semibold text-accent">{t({ en: 'No limit on places', ms: 'Tiada had tempat', zh: '名额不限', ta: 'இடங்களுக்கு வரம்பு இல்லை' })}</p>}
                  <p className="mt-2 font-semibold">{p.key in PRICE.month ? `RM ${PRICE.month[p.key as keyof typeof PRICE.month]} ${t({ en: '/ month', ms: '/ bulan', zh: '/ 月' })}` : p.key === 'free' ? 'RM 0' : p.price}</p>
                  <ul className={`mt-2 grid gap-1 text-sm ${p.key === 'enterprise' ? 'sm:grid-cols-2 lg:grid-cols-3' : ''}`}>{(PLANS.find(x => x.key === p.key)?.pts ?? (p.key === 'free' ? FREE_PTS : ENT.pts)).map(x => <li key={x.en} className="flex items-start gap-2"><Icon name="check" className="mt-0.5 size-4 text-accent" />{t(x)}</li>)}</ul>
                </li>
              ))}
            </ul>
            <EveryPlan />
            {canFree && <div className="mb-4"><button type="button" className="btn btn-primary" aria-disabled={act.busy || undefined} onClick={() => void takeFree()}>{t(USE_FREE)}</button><ActionError err={act.err} onRetry={() => void takeFree()} label={t(USE_FREE)} /></div>}
            <form className="card grid max-w-xl gap-3" onSubmit={e => { e.preventDefault(); submit() }} aria-label={t({ en: 'Licence request', ms: 'Permohonan lesen', zh: '许可证申请', ta: 'உரிமக் கோரிக்கை' })}>
              <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Plan', ms: 'Pelan', zh: '套餐', ta: 'திட்டம்' })}
                <select className="input font-normal" value={plan} onChange={e => { setPlan(e.target.value); setSeats(String(plans.find(p => p.key === e.target.value)?.seats ?? seats)) }}>
                  {choices.map(p => <option key={p.key} value={p.key} disabled={!isOpen(p)}>{`${p.name} (${t({ en: `${p.seats} ${p.seats === 1 ? 'seat' : 'seats'}`, ms: `${p.seats} tempat`, zh: `${p.seats} 个席位`, ta: `${p.seats} இடங்கள்` })})`}</option>)}
                </select>
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Seats', ms: 'Tempat', zh: '席位', ta: 'இடங்கள்' })}
                <input className="input w-32 font-normal" type="number" min={1} max={1000} inputMode="numeric" value={seats} onChange={e => setSeats(e.target.value)} />
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Note (optional)', ms: 'Nota (pilihan)', zh: '备注（可选）', ta: 'குறிப்பு (விருப்பம்)' })}
                <textarea className="input min-h-20 py-2 font-normal" maxLength={500} value={note} onChange={e => setNote(e.target.value)} />
              </label>
              {err && <p role="alert" className="text-sm text-warn">{err}</p>}
              <div><button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{busy ? t({ en: 'Sending...', ms: 'Menghantar...', zh: '正在发送...', ta: 'அனுப்புகிறது...' }) : t({ en: 'Send request', ms: 'Hantar permohonan', zh: '发送申请', ta: 'கோரிக்கையை அனுப்பு' })}</button></div>
            </form>
          </>}
        </>
      )}
    </>
  )
}

// Loading / error for the plans list only (the form itself is not hidden by an error banner in the same place as Async would).
function Async2({ s }: { s: { loading: boolean; error?: string; data?: unknown; reload: () => void } }) {
  useLang()
  if (s.error) return <div role="alert" className="card mb-4 border-warn bg-warn-bg text-warn"><p>{s.error}</p><button type="button" className="btn mt-3" onClick={s.reload}>{t({ en: 'Retry loading', ms: 'Cuba muat semula', zh: '重新加载', ta: 'மீண்டும் ஏற்று' })}</button></div>
  if (s.loading && !s.data) return <Skeleton rows={3} shape="cards" />
  return null
}
