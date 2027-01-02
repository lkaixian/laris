import type { CSSProperties } from 'react'
import { Icon } from '../icons'
import { t } from '../i18n'
import type { Lang, Text } from '../i18n'
import { PICTURES } from './pictures'

/*
  Pictures and diagrams of the guides, found by <guide id>-<block>[-<step>], so a guide needs no extra field.
  Pictures are real screens with sample data (scripts/help_shots.mjs) or the Enterprise window (web/public/shots). A diagram is here only where the thing has no screen of its own.
*/
type L3 = [en: string, ms: string, zh: string]
const T = ([en, ms, zh]: L3): Text => ({ en, ms, zh })
const S = {
  alt: { en: 'Picture of the LARIS screen for this step. The button or field is ringed.', ms: 'Gambar skrin LARIS untuk langkah ini. Butang atau medan ditandakan.', zh: '此步骤的 LARIS 屏幕图片，按钮或栏位已圈出。', ta: 'இந்தப் படிக்கான LARIS திரையின் படம். பொத்தான் அல்லது புலம் வட்டமிடப்பட்டுள்ளது.' },
  big: { en: 'Open the picture', ms: 'Buka gambar', zh: '打开图片', ta: 'படத்தைத் திற' },
  screens: { en: 'Pictures show sample data.', ms: 'Gambar menunjukkan data contoh, dalam bahasa Inggeris.', zh: '图片为示例数据，界面为英文。', ta: 'படங்கள் ஆங்கிலத் திரைகளையும் மாதிரித் தரவையும் காட்டுகின்றன.' },
  computer: { en: 'Your computer', ms: 'Komputer anda', zh: '您的电脑', ta: 'உங்கள் கணினி' }, phone: { en: 'The LARIS app on your phone', ms: 'Aplikasi LARIS pada telefon', zh: '手机上的 LARIS 应用', ta: 'தொலைபேசியில் LARIS செயலி' },
  approve: { en: 'Approve', ms: 'Luluskan', zh: 'Approve', ta: 'Approve' },
  same: { en: 'Type the same number', ms: 'Taip nombor yang sama', zh: '输入相同的数字', ta: 'அதே எண்ணை உள்ளிடவும்' },
} satisfies Record<string, Text>

const SHOTS: Record<string, string> = { 'enterprise-windows-1-1': 'signin', 'enterprise-address-1-2': 'address', 'enterprise-backups-0-1': 'backups', 'enterprise-updates-0-0': 'updates', 'enterprise-problems-0-0': 'health', 'enterprise-problems-0-4': 'console', 'enterprise-ai-0-0': 'ai', 'enterprise-ai-control-1-0': 'control', 'enterprise-ai-control-1-1': 'control-add', 'enterprise-chats-1-1': 'chats', 'enterprise-limits-1-1': 'limits', 'enterprise-limits-1-2': 'alerts', 'enterprise-commands-2': 'console' }  // tests/enterprise_gui.ps1 -Shots <folder> draws them
type Pic = { src: string; w: number; h: number }
const pic = (key: string): Pic | undefined => PICTURES[key] ? { src: `/help/${key}.webp`, w: PICTURES[key][0], h: PICTURES[key][1] } : SHOTS[key] ? { src: `/shots/enterprise-${SHOTS[key]}.webp`, w: 1388, h: 994 } : undefined
/** The first picture of a guide, for lists. */
export const cover = (id: string): Pic | undefined => { const k = [...Object.keys(PICTURES), ...Object.keys(SHOTS)].find(k => k.replace(/-\d+(-\d+)?$/, '') === id); return k ? pic(k) : undefined }
export const hasPictures = (id: string) => !!cover(id)
export const PictureNote = ({ lang }: { lang: Lang }) => <p className="text-sm text-muted">{t(S.screens, lang)}</p>

// What happens to the thing, in order. `off`: not there yet.
const FLOWS: Record<string, { label: L3; at: { text: L3; off?: true }[] }> = {
  'how-a-quote-is-priced-0': { label: ['How a price is made', 'Bagaimana harga dibuat', '价格如何得出'], at: [
    { text: ['The customer asks', 'Pelanggan bertanya', '客户询价'] }, { text: ['AI reads items and amounts', 'AI membaca barang dan kuantiti', 'AI 读取品项和数量'] }, { text: ['Your costs plus your markup', 'Kos anda campur markup anda', '您的成本加上加价'] },
    { text: ['Checked against your margin floor', 'Disemak dengan lantai margin anda', '与最低利润率核对'] }, { text: ['You approve and send', 'Anda luluskan dan hantar', '您批准并发送'] }] },
  'invoices-and-myinvois-0': { label: ['Papers of an order', 'Dokumen satu pesanan', '订单的单据'], at: [
    { text: ['Quote', 'Sebut harga', '报价单'] }, { text: ['Proforma and deposit', 'Proforma dan deposit', '形式发票与订金'] }, { text: ['Delivery order', 'Pesanan penghantaran', '送货单'] }, { text: ['Invoice', 'Invois', '发票'] }, { text: ['Receipt', 'Resit', '收据'] },
    { text: ['e-Invoice through MyInvois: not yet', 'e-Invois melalui MyInvois: belum lagi', '通过 MyInvois 的电子发票：尚未支持'], off: true }] },
  'enterprise-address-1-1': { label: ['The way to your server', 'Laluan ke pelayan anda', '通往您服务器的路径'], at: [
    { text: ['laris.yourcompany.com', 'laris.yourcompany.com', 'laris.yourcompany.com'] }, { text: ['Your internet address', 'Alamat internet anda', '您的公网地址'] }, { text: ['Router: ports 80 and 443', 'Penghala: port 80 dan 443', '路由器：80 和 443 端口'] }, { text: ['The computer that runs LARIS', 'Komputer yang menjalankan LARIS', '运行 LARIS 的电脑'] }] },
  'windows-warning-0-2': { label: ['Compare before you run it', 'Bandingkan sebelum menjalankannya', '运行前先核对'], at: [
    { text: ['The code PowerShell shows', 'Kod yang PowerShell tunjuk', 'PowerShell 显示的代码'] }, { text: ['The code on the Downloads page', 'Kod di halaman Muat turun', '下载页面上的代码'] }, { text: ['The same: run it. Different: delete it.', 'Sama: jalankan. Berbeza: padam.', '相同：运行。不同：删除。'] }] },
}
const Flow = ({ f, lang }: { f: typeof FLOWS[string]; lang: Lang }) => (
  <figure className="help-fig">
    <figcaption className="mb-3 text-sm font-semibold">{t(T(f.label), lang)}</figcaption>
    <ol className="help-flow" style={{ '--cols': f.at.length === 4 ? 2 : 3 } as CSSProperties}>{f.at.map(x => <li key={x.text[0]} className={x.off ? 'off' : undefined}><span>{t(T(x.text), lang)}</span></li>)}</ol>
  </figure>
)
const Numbers = ({ lang }: { lang: Lang }) => (
  <figure className="help-fig grid items-center gap-5 sm:grid-cols-[1fr_auto_1fr]">
    <div className="grid justify-items-center gap-2"><span className="grid h-24 w-40 place-items-center rounded-xl border-2 border-current text-4xl font-bold">47</span><span className="text-sm">{t(S.computer, lang)}</span></div>
    <span className="justify-self-center text-center text-sm font-semibold">{t(S.same, lang)}<Icon name="right" className="mx-auto mt-1 size-6 max-sm:rotate-90" /></span>
    <div className="grid justify-items-center gap-2"><span className="grid w-28 gap-2 rounded-2xl border-2 border-current p-3 text-center text-xl font-bold"><span className="help-hit">47</span><span className="text-sm">{t(S.approve, lang)}</span></span><span className="text-center text-sm">{t(S.phone, lang)}</span></div>
  </figure>
)

/** What belongs under block i (step j) of a guide, or nothing. */
export function Figure({ id, lang }: { id: string; lang: Lang }) {
  if (FLOWS[id]) return <Flow f={FLOWS[id]} lang={lang} />
  if (id === 'android-approve-0-1' || id === 'two-step-sign-in-1-1') return <Numbers lang={lang} />
  const x = pic(id)
  if (!x) return null
  return <a className="help-shot" href={x.src} target="_blank" rel="noreferrer" style={{ maxWidth: x.w > 1000 ? undefined : x.w }}><img src={x.src} width={x.w} height={x.h} loading="lazy" decoding="async" alt={t(S.alt, lang)} /><span className="sr-only">{t(S.big, lang)}</span></a>
}
