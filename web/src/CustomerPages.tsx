import { useEffect, useState } from 'react'
import { api, can, getRole, publicApi } from './api'
import { Async, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { LANGS, locale, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { LinkCard } from './PortalCards'
import { ShopBuilder } from './ShopBuilder'
import { LoyaltyRulesCard } from './LoyaltyRules'
import type { Reward } from './LoyaltyRules'
export { LoyaltyRulesCard }
import type { ShopBlock, ShopColors, ShopData } from './ShopBuilder'

// The customer's pages behind a secret link, outside the shell with no sign-in (src/api/customer.py), and the business's cards for them.
const S = {
  track: { en: 'Your order', ms: 'Pesanan anda', zh: '您的订单', ta: 'உங்கள் ஆர்டர்' }, loading: { en: 'Loading...', ms: 'Memuatkan...', zh: '加载中…', ta: 'ஏற்றுகிறது...' },
  todo: { en: 'Not started', ms: 'Belum bermula', zh: '未开始', ta: 'தொடங்கவில்லை' }, doing: { en: 'In progress', ms: 'Sedang dibuat', zh: '进行中', ta: 'நடைபெறுகிறது' },
  done: { en: 'Done', ms: 'Selesai', zh: '已完成', ta: 'முடிந்தது' }, due: { en: 'Expected by', ms: 'Dijangka siap', zh: '预计日期', ta: 'எதிர்பார்க்கும் தேதி' },
  items: { en: 'What you ordered', ms: 'Pesanan anda mengandungi', zh: '订购内容', ta: 'நீங்கள் ஆர்டர் செய்தவை' }, stages: { en: 'Progress', ms: 'Kemajuan', zh: '进度', ta: 'முன்னேற்றம்' },
  deliveries: { en: 'Deliveries', ms: 'Penghantaran', zh: '送货', ta: 'விநியோகங்கள்' }, signed: { en: 'Received', ms: 'Diterima', zh: '已签收', ta: 'பெறப்பட்டது' },
  issued: { en: 'On the way', ms: 'Dalam penghantaran', zh: '配送中', ta: 'வழியில்' },
  withDocs: { en: 'Also show prices, PDF documents and the balance to pay', ms: 'Turut papar harga, dokumen PDF dan baki bayaran', zh: '同时显示价格、PDF 单据和应付余额', ta: 'விலைகள், PDF ஆவணங்கள், செலுத்த வேண்டிய மீதத்தையும் காட்டு' },
  docs: { en: 'Documents', ms: 'Dokumen', zh: '单据', ta: 'ஆவணங்கள்' }, balance: { en: 'Balance to pay', ms: 'Baki bayaran', zh: '应付余额', ta: 'செலுத்த வேண்டிய மீதம்' },
  k_quotation: { en: 'Quotation', ms: 'Sebut harga', zh: '报价单', ta: 'விலைப்புள்ளி' }, k_proforma: { en: 'Proforma', ms: 'Proforma', zh: '形式发票', ta: 'ப்ரோஃபார்மா' }, k_delivery_order: { en: 'Delivery order', ms: 'Order penghantaran', zh: '送货单', ta: 'டெலிவரி ஆர்டர்' },
  k_invoice: { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்' }, k_receipt: { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' }, k_credit_note: { en: 'Credit note', ms: 'Nota kredit', zh: '贷项通知单', ta: 'கிரெடிட் நோட்' },
  trackH: { en: 'Customer tracking link', ms: 'Pautan jejak pelanggan', zh: '客户订单跟踪链接', ta: 'வாடிக்கையாளர் கண்காணிப்பு இணைப்பு' },
  trackHint: { en: 'The customer sees this order, its stages and deliveries, no costs or notes. Copy the link and send it yourself; it is shown once.', ms: 'Pelanggan melihat pesanan ini, peringkat dan penghantarannya, tanpa kos atau nota. Salin pautan dan hantar sendiri; ia dipaparkan sekali sahaja.', zh: '客户可查看此订单、工序和送货情况，看不到成本或备注。请复制链接自行发送；仅显示一次。', ta: 'வாடிக்கையாளர் இந்த ஆர்டர், அதன் நிலைகள், விநியோகங்களைப் பார்ப்பார்; செலவு, குறிப்புகள் தெரியாது. இணைப்பை நகலெடுத்து நீங்களே அனுப்புங்கள்; ஒருமுறை மட்டுமே காட்டப்படும்.' },
  account: { en: 'Your account', ms: 'Akaun anda', zh: '您的账户', ta: 'உங்கள் கணக்கு' }, orders: { en: 'Your orders', ms: 'Pesanan anda', zh: '订单记录', ta: 'உங்கள் ஆர்டர்கள்' },
  none: { en: 'No orders yet.', ms: 'Belum ada pesanan.', zh: '暂无订单。', ta: 'ஆர்டர்கள் இல்லை.' }, invoices: { en: 'Invoices', ms: 'Invois', zh: '发票', ta: 'விலைப்பட்டியல்கள்' },
  again: { en: 'Order the same again', ms: 'Pesan yang sama lagi', zh: '再订一次', ta: 'இதையே மீண்டும் ஆர்டர் செய்' },
  asked: { en: 'Requested. The business will check it and send you a quotation.', ms: 'Permintaan dihantar. Peniaga akan menyemaknya dan menghantar sebut harga.', zh: '已提交。商家核对后会向您发送报价单。', ta: 'கோரிக்கை அனுப்பப்பட்டது. வணிகம் சரிபார்த்து மேற்கோள் அனுப்பும்.' },
  accountH: { en: 'Customer account link', ms: 'Pautan akaun pelanggan', zh: '客户账户链接', ta: 'வாடிக்கையாளர் கணக்கு இணைப்பு' },
  accountHint: { en: 'The customer sees their orders and invoices and can ask to order the same again; that only makes a draft for you. Copy the link and send it yourself; it is shown once.', ms: 'Pelanggan melihat pesanan dan invois mereka serta boleh meminta pesanan yang sama; ia hanya membuat draf untuk anda. Salin pautan dan hantar sendiri; ia dipaparkan sekali sahaja.', zh: '客户可查看自己的订单和发票，并申请再订一次；这只会为您生成草稿。请复制链接自行发送；仅显示一次。', ta: 'வாடிக்கையாளர் தம் ஆர்டர்கள், விலைப்பட்டியல்களைப் பார்த்து மீண்டும் ஆர்டர் கோரலாம்; அது உங்களுக்கான வரைவை மட்டுமே உருவாக்கும். இணைப்பை நகலெடுத்து நீங்களே அனுப்புங்கள்; ஒருமுறை மட்டுமே காட்டப்படும்.' },
  reorders: { en: 'Reorder requests from customers', ms: 'Permintaan pesanan semula daripada pelanggan', zh: '客户的再订请求', ta: 'வாடிக்கையாளர்களின் மறு ஆர்டர் கோரிக்கைகள்' },
  copyOf: { en: 'same as', ms: 'sama seperti', zh: '同', ta: 'இதைப் போல' },
  book: { en: 'Book a time', ms: 'Tempah masa', zh: '预约时间', ta: 'நேரம் முன்பதிவு' }, noSlots: { en: 'No free times at the moment.', ms: 'Tiada masa kosong buat masa ini.', zh: '目前没有可预约的时间。', ta: 'தற்போது காலி நேரம் இல்லை.' },
  pick: { en: 'Pick a time', ms: 'Pilih masa', zh: '选择时间', ta: 'நேரத்தைத் தேர்வு செய்' }, yourName: { en: 'Your name', ms: 'Nama anda', zh: '您的姓名', ta: 'உங்கள் பெயர்' },
  phone: { en: 'Phone', ms: 'Telefon', zh: '电话', ta: 'தொலைபேசி' }, email: { en: 'Email', ms: 'E-mel', zh: '电子邮件', ta: 'மின்னஞ்சல்' }, note: { en: 'What is it about? (optional)', ms: 'Tentang apa? (pilihan)', zh: '预约事由（可选）', ta: 'எதைப் பற்றி? (விருப்பம்)' },
  contactUse: { en: 'Give a phone number or an email. Your details are used only for this booking.', ms: 'Beri nombor telefon atau e-mel. Maklumat anda hanya digunakan untuk tempahan ini.', zh: '请留下电话或电子邮件。您的资料仅用于本次预约。', ta: 'தொலைபேசி அல்லது மின்னஞ்சல் தரவும். உங்கள் விவரங்கள் இந்த முன்பதிவுக்கு மட்டுமே.' },
  confirmBook: { en: 'Book', ms: 'Tempah', zh: '预约', ta: 'முன்பதிவு செய்' }, booked: { en: 'Booked. See you then.', ms: 'Sudah ditempah. Jumpa nanti.', zh: '预约成功，到时见。', ta: 'முன்பதிவு ஆனது. அப்போது சந்திப்போம்.' },
  appts: { en: 'Appointments', ms: 'Temu janji', zh: '预约', ta: 'சந்திப்புகள்' },
  apptsHint: { en: 'Open times that customers can book from your booking address. LARIS sends no message: contact them yourself.', ms: 'Buka masa yang boleh ditempah pelanggan dari alamat tempahan anda. LARIS tidak menghantar mesej: hubungi mereka sendiri.', zh: '开放客户可通过预约网址预订的时间。LARIS 不发送任何消息，请自行联系客户。', ta: 'உங்கள் முன்பதிவு முகவரியில் வாடிக்கையாளர்கள் பதிவு செய்யக்கூடிய நேரங்கள். LARIS செய்தி அனுப்பாது: நீங்களே தொடர்பு கொள்ளுங்கள்.' },
  turnOn: { en: 'Switch booking on', ms: 'Hidupkan tempahan', zh: '开启预约', ta: 'முன்பதிவை இயக்கு' }, turnOff: { en: 'Switch booking off', ms: 'Matikan tempahan', zh: '关闭预约', ta: 'முன்பதிவை நிறுத்து' },
  start: { en: 'Start', ms: 'Mula', zh: '开始时间', ta: 'தொடக்கம்' }, mins: { en: 'Minutes', ms: 'Minit', zh: '分钟', ta: 'நிமிடங்கள்' }, weeks: { en: 'Weekly for (weeks)', ms: 'Setiap minggu (minggu)', zh: '每周重复（周数）', ta: 'வாரந்தோறும் (வாரங்கள்)' },
  open: { en: 'Open time', ms: 'Buka masa', zh: '开放时间', ta: 'நேரத்தைத் திற' }, free: { en: 'Free', ms: 'Kosong', zh: '空闲', ta: 'காலி' },
  cancelB: { en: 'Cancel booking', ms: 'Batalkan tempahan', zh: '取消预约', ta: 'பதிவை ரத்துசெய்' }, removeT: { en: 'Remove time', ms: 'Buang masa', zh: '删除时段', ta: 'நேரத்தை நீக்கு' },
  review: { en: 'Ask for a review after delivery', ms: 'Minta ulasan selepas penghantaran', zh: '送货后邀请评价', ta: 'விநியோகத்துக்குப் பின் மதிப்புரை கேள்' },
  reviewHint: { en: 'Off by default. When on, LARIS sends each customer one message after they sign for a delivery without reporting a problem: on Telegram, else by email. Office hours only.', ms: 'Dimatikan secara lalai. Apabila dihidupkan, LARIS menghantar satu mesej kepada setiap pelanggan selepas mereka menandatangani penerimaan tanpa melaporkan masalah: melalui Telegram, jika tidak melalui e-mel. Waktu pejabat sahaja.', zh: '默认关闭。开启后，客户签收且未反映问题时，LARIS 会发送一条消息：优先 Telegram，否则电子邮件。仅在办公时间发送。', ta: 'இயல்பாக முடக்கம். இயக்கினால், பிரச்சனை எதுவும் குறிப்பிடாமல் விநியோகத்தில் கையெழுத்திட்ட வாடிக்கையாளருக்கு LARIS ஒரு செய்தி அனுப்பும்: Telegram, இல்லையெனில் மின்னஞ்சல். அலுவலக நேரத்தில் மட்டும்.' },
  reviewUrl: { en: 'Your review page address (https://)', ms: 'Alamat halaman ulasan anda (https://)', zh: '您的评价页面网址 (https://)', ta: 'உங்கள் மதிப்புரைப் பக்க முகவரி (https://)' },
  reviewOn: { en: 'Send review requests', ms: 'Hantar permintaan ulasan', zh: '发送评价邀请', ta: 'மதிப்புரைக் கோரிக்கை அனுப்பு' }, save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  sentSoFar: { en: 'Sent so far', ms: 'Dihantar setakat ini', zh: '已发送', ta: 'இதுவரை அனுப்பியவை' },
  loyalty: { en: 'Loyalty points', ms: 'Mata ganjaran', zh: '积分', ta: 'விசுவாசப் புள்ளிகள்' }, worth: { en: 'worth', ms: 'bernilai', zh: '价值', ta: 'மதிப்பு' },
  loyaltyHint: { en: 'Customers earn points when you record their payments. Redeeming takes the points off; give the discount yourself on the quote or a credit note.', ms: 'Pelanggan mendapat mata apabila anda merekod bayaran mereka. Penebusan menolak mata; berikan diskaun sendiri pada sebut harga atau nota kredit.', zh: '记录客户付款时即累积积分。兑换会扣除积分；折扣请您自行在报价单或贷项通知单上给予。', ta: 'நீங்கள் கட்டணத்தைப் பதிவு செய்யும்போது வாடிக்கையாளர் புள்ளி பெறுவார். மீட்பு புள்ளிகளைக் கழிக்கும்; தள்ளுபடியை நீங்களே மேற்கோள் அல்லது வரவுக் குறிப்பில் தாருங்கள்.' },
  points: { en: 'Points', ms: 'Mata', zh: '积分', ta: 'புள்ளிகள்' }, why: { en: 'Note', ms: 'Nota', zh: '备注', ta: 'குறிப்பு' }, redeem: { en: 'Redeem', ms: 'Tebus', zh: '兑换', ta: 'மீட்டெடு' },
  adjust: { en: 'Correct balance (+/-)', ms: 'Betulkan baki (+/-)', zh: '调整余额 (+/-)', ta: 'இருப்பைத் திருத்து (+/-)' },
  earn: { en: 'Earned', ms: 'Diperoleh', zh: '获得', ta: 'பெற்றது' }, reverse: { en: 'Payment reversed', ms: 'Bayaran dibalikkan', zh: '付款撤销', ta: 'கட்டணம் திருப்பப்பட்டது' },
  expire: { en: 'Expired', ms: 'Luput', zh: '已过期', ta: 'காலாவதியானது' }, level: { en: 'Level', ms: 'Tahap', zh: '等级', ta: 'நிலை' },
  rewards: { en: 'Rewards', ms: 'Ganjaran', zh: '奖励', ta: 'வெகுமதிகள்' },
  expiryNote: { en: 'Points expire this many months after they are earned', ms: 'Mata luput selepas bilangan bulan ini dari tarikh diperoleh', zh: '积分自获得起多少个月后过期', ta: 'பெற்ற நாளிலிருந்து இத்தனை மாதங்களில் புள்ளிகள் காலாவதியாகும்' },
  redeemed: { en: 'Redeemed', ms: 'Ditebus', zh: '已兑换', ta: 'மீட்கப்பட்டது' }, adjusted: { en: 'Corrected', ms: 'Dibetulkan', zh: '已调整', ta: 'திருத்தப்பட்டது' },
  shop: { en: 'Products', ms: 'Produk', zh: '产品', ta: 'பொருட்கள்' }, noItems: { en: 'Nothing is listed yet.', ms: 'Belum ada produk disenaraikan.', zh: '暂无产品。', ta: 'இன்னும் பொருட்கள் இல்லை.' },
  ask: { en: 'Ask about this', ms: 'Tanya tentang ini', zh: '咨询此产品', ta: 'இதைப் பற்றிக் கேள்' },
  store: { en: 'Public storefront', ms: 'Kedai awam', zh: '公开店面', ta: 'பொது அங்காடிப் பக்கம்' },
  storeHint: { en: 'Off by default. Shows only the catalog products you tick, with their picture, description and sizes, never a price. Check each picture for printed prices or supplier names. The enquiry button needs the web enquiry form switched on.', ms: 'Dimatikan secara lalai. Hanya memaparkan produk katalog yang anda tandakan, dengan gambar, perihalan dan saiz, tanpa harga. Semak setiap gambar untuk harga atau nama pembekal yang tercetak. Butang pertanyaan memerlukan borang pertanyaan web dihidupkan.', zh: '默认关闭。仅显示您勾选的目录产品（图片、描述和尺寸），不显示价格。请检查图片上是否印有价格或供应商名称。咨询按钮需要先开启网页询价表单。', ta: 'இயல்பாக முடக்கம். நீங்கள் தேர்ந்த பட்டியல் பொருட்களின் படம், விளக்கம், அளவு மட்டும் காட்டும்; விலை காட்டாது. படங்களில் விலை அல்லது சப்ளையர் பெயர் உள்ளதா எனப் பாருங்கள். விசாரணைப் பொத்தானுக்கு இணைய விசாரணைப் படிவம் இயக்கத்தில் இருக்க வேண்டும்.' },
  storeOn: { en: 'Switch storefront on', ms: 'Hidupkan kedai awam', zh: '开启店面', ta: 'அங்காடியை இயக்கு' }, storeOff: { en: 'Switch storefront off', ms: 'Matikan kedai awam', zh: '关闭店面', ta: 'அங்காடியை நிறுத்து' },
  shownN: { en: 'Products shown', ms: 'Produk dipaparkan', zh: '展示产品数', ta: 'காட்டப்படும் பொருட்கள்' },
  inShop: { en: 'Show on public storefront', ms: 'Papar di kedai awam', zh: '在公开店面展示', ta: 'பொது அங்காடியில் காட்டு' },
} satisfies Record<string, Text>

const Shell = ({ title, colors, children }: { title: Text; colors?: ShopColors | null; children: React.ReactNode }) => {
  const [lang] = useLang()
  return (
    <div className="min-h-dvh" style={colors ? { background: colors.background, color: colors.text } : undefined}><main className="mx-auto grid max-w-2xl gap-4 p-4">
      <nav className="flex justify-end gap-1">{LANGS.map(([code, name]) => <button key={code} type="button" className="btn" aria-pressed={lang === code} onClick={() => setLang(code)}>{name}</button>)}</nav>
      <h1 className="text-2xl font-semibold">{t(title)}</h1>
      {children}
    </main></div>
  )
}

function usePublic<T>(path: string) {
  const [v, setV] = useState<T>()
  const [error, setError] = useState('')
  const [n, setN] = useState(0)
  useEffect(() => { publicApi<T>('GET', path).then(setV, e => setError(msg(e))) }, [path, n])
  const state = <>
    {error && <p role="alert" className="border-l-4 border-amber pl-3">{error}</p>}
    {!v && !error && <p role="status">{t(S.loading)}</p>}
  </>
  return { v, state, setError, reload: () => { setError(''); setN(x => x + 1) } }
}

interface Order {
  business: string; label: string; status: 'todo' | 'doing' | 'done'; due_on: string | null
  lines: { description: string; qty: string; uom: string }[]; stages: { name: string; status: 'todo' | 'doing' | 'done' }[]
  deliveries: { doc_no: string; status: 'issued' | 'signed'; issued_on: string }[]
  documents?: { id: string; kind: string; doc_no: string; total: string | null }[]; balance?: string | null
}
const day = (d: string) => new Date(d).toLocaleDateString(locale())

export function OrderTrack({ token }: { token: string }) {
  const { v, state } = usePublic<Order>(`/public/order/${encodeURIComponent(token)}`)
  return (
    <Shell title={S.track}>
      {state}
      {v && <>
        <p><b>{v.business}</b> · {v.label}</p>
        <p className="flex flex-wrap items-center gap-2"><span className="badge">{t(S[v.status])}</span>{v.due_on && v.status !== 'done' && <span>{t(S.due)} {day(v.due_on)}</span>}</p>
        {v.stages.length > 0 && <section className="card grid gap-2" aria-label={t(S.stages)}><h2 className="text-lg font-semibold">{t(S.stages)}</h2>
          <ol className="grid gap-1">{v.stages.map((s, i) => <li key={i} className="flex flex-wrap justify-between gap-2"><span>{s.name}</span><span className="text-muted">{t(S[s.status])}</span></li>)}</ol></section>}
        {v.lines.length > 0 && <section className="card grid gap-2" aria-label={t(S.items)}><h2 className="text-lg font-semibold">{t(S.items)}</h2>
          <ul className="grid gap-1 text-sm">{v.lines.map((l, i) => <li key={i}>{l.description}: {Number(l.qty)} {l.uom}</li>)}</ul></section>}
        {v.deliveries.length > 0 && <section className="card grid gap-2" aria-label={t(S.deliveries)}><h2 className="text-lg font-semibold">{t(S.deliveries)}</h2>
          <ul className="grid gap-1 text-sm">{v.deliveries.map(d => <li key={d.doc_no}>{d.doc_no} · {day(d.issued_on)} · {t(S[d.status])}</li>)}</ul></section>}
        {!!v.documents?.length && <section className="card grid gap-2" aria-label={t(S.docs)}><h2 className="text-lg font-semibold">{t(S.docs)}</h2>
          <ul className="grid gap-1 text-sm">{v.documents.map(d => <li key={d.id} className="flex flex-wrap justify-between gap-2"><a className="link min-h-11 py-2" href={`/api/public/order/${encodeURIComponent(token)}/documents/${d.id}/pdf`} download>{t(S[`k_${d.kind}` as 'k_invoice'])} {d.doc_no}</a>{d.total != null && <span className="tabular-nums">{rm(d.total)}</span>}</li>)}</ul>
          {v.balance != null && <p className="text-right font-semibold tabular-nums">{t(S.balance)} {rm(v.balance)}</p>}</section>}
      </>}
    </Shell>
  )
}

export const TrackLink = ({ jobId }: { jobId: string }) => <LinkCard path={`/jobs/${jobId}/track-link`} title={S.trackH} hint={S.trackHint} option={{ label: S.withDocs, query: 'documents=true' }} />

interface Account {
  business: string; name: string
  orders: { id: string; label: string; status: 'todo' | 'doing' | 'done'; ordered_on: string; items: string | null; can_reorder: boolean; requested: boolean }[]
  invoices: { doc_no: string; total: string; issued_on: string }[]
  points: { balance: number; worth: string; min_redeem: number; level?: string; rewards?: Reward[]; expiry_months?: number } | null
}

export function CustomerAccount({ token }: { token: string }) {
  const base = `/public/account/${encodeURIComponent(token)}`
  const { v, state, setError, reload } = usePublic<Account>(base)
  const again = (id: string) => void publicApi('POST', `${base}/orders/${id}/reorder`, {}).then(reload, e => setError(msg(e)))
  return (
    <Shell title={S.account}>
      {state}
      {v && <>
        <p><b>{v.business}</b> · {v.name}</p>
        {v.points && <section className="card grid gap-1" aria-label={t(S.loyalty)}>
          <p>{t(S.loyalty)}: <b>{v.points.balance}</b> ({t(S.worth)} {rm(v.points.worth)})</p>
          {v.points.level && <p className="text-sm">{t(S.level)}: {v.points.level}</p>}
          {v.points.expiry_months && <p className="text-muted text-sm">{t(S.expiryNote)}: {v.points.expiry_months}</p>}
          {v.points.rewards && <><h3 className="text-sm font-semibold">{t(S.rewards)}</h3><ul className="text-sm">{v.points.rewards.map(x => <li key={x.name}>{x.name} · {x.points} {t(S.points)}</li>)}</ul></>}
        </section>}
        <h2 className="text-lg font-semibold">{t(S.orders)}</h2>
        {v.orders.length === 0 && <p className="text-muted">{t(S.none)}</p>}
        {v.orders.map(o => <section key={o.id} className="card grid gap-2" aria-label={o.label}>
          <h3 className="flex flex-wrap items-center gap-2 font-semibold">{o.label} <span className="badge">{t(S[o.status])}</span><span className="text-sm font-normal text-muted">{day(o.ordered_on)}</span></h3>
          {o.items && <p className="text-sm">{o.items}</p>}
          {o.requested ? <p role="status" className="text-sm">{t(S.asked)}</p> : o.can_reorder && <div><button type="button" className="btn" onClick={() => again(o.id)}>{t(S.again)}</button></div>}
        </section>)}
        {v.invoices.length > 0 && <section className="card grid gap-2" aria-label={t(S.invoices)}><h2 className="text-lg font-semibold">{t(S.invoices)}</h2>
          <ul className="grid gap-1 text-sm">{v.invoices.map(i => <li key={i.doc_no} className="flex justify-between gap-2"><span>{i.doc_no} · {day(i.issued_on)}</span><span className="tabular-nums">{rm(i.total)}</span></li>)}</ul></section>}
      </>}
    </Shell>
  )
}

export const AccountLink = ({ pid }: { pid: string }) => <LinkCard path={`/contacts/${pid}/account-link`} title={S.accountH} hint={S.accountHint} />

export function ReorderRequests() {
  useLang()
  const s = useFetch<{ id: string; doc_no: string; customer: string; copy_of: string }[]>(can('manage_contacts') ? '/reorder-requests' : null)
  if (!s.data?.length) return null
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.reorders)}><h2 className="text-lg font-semibold">{t(S.reorders)}</h2>
      <ul className="grid gap-1 text-sm">{s.data.map(x => <li key={x.id}><a className="link" href={`#/doc/${x.id}`}>{x.doc_no}</a> · {x.customer} · {t(S.copyOf)} {x.copy_of}</li>)}</ul>
    </section>
  )
}

const when = (d: string) => new Date(d).toLocaleString(locale(), { timeZone: 'Asia/Kuala_Lumpur', weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export function BookingPage({ token }: { token: string }) {
  const base = `/public/book/${encodeURIComponent(token)}`
  const { v, state, setError, reload } = usePublic<{ business: string; slots: { id: string; starts_at: string; minutes: number }[] }>(base)
  const [done, setDone] = useState('')
  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    const { slot, ...body } = f
    const at = v?.slots.find(s => s.id === slot)?.starts_at ?? ''
    void publicApi('POST', `${base}/${slot}`, body).then(() => { reload(); setDone(at) }, err => { reload(); setError(msg(err)) })
  }
  return (
    <Shell title={S.book}>
      {state}
      {v && <>
        <p><b>{v.business}</b></p>
        {done ? <p role="status">{t(S.booked)} {when(done)}</p> : v.slots.length === 0 ? <p className="text-muted">{t(S.noSlots)}</p> :
          <form className="card grid gap-3" onSubmit={submit}>
            <label className="grid gap-1"><span>{t(S.pick)}</span><select className="input" name="slot" required>{v.slots.map(s => <option key={s.id} value={s.id}>{when(s.starts_at)} ({s.minutes} min)</option>)}</select></label>
            <label className="grid gap-1"><span>{t(S.yourName)}</span><input className="input" name="name" required minLength={2} maxLength={80} autoComplete="name" /></label>
            <label className="grid gap-1"><span>{t(S.phone)}</span><input className="input" name="phone" type="tel" maxLength={20} autoComplete="tel" /></label>
            <label className="grid gap-1"><span>{t(S.email)}</span><input className="input" name="email" type="email" maxLength={254} autoComplete="email" /></label>
            <label className="grid gap-1"><span>{t(S.note)}</span><textarea className="input" name="note" maxLength={500} rows={3} /></label>
            <p className="text-muted text-sm">{t(S.contactUse)}</p>
            <button type="submit" className="btn btn-primary">{t(S.confirmBook)}</button>
          </form>}
      </>}
    </Shell>
  )
}

interface Slot { id: string; starts_at: string; minutes: number; name: string | null; phone: string | null; email: string | null; note: string | null; booked_at: string | null }

export function Appointments({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<{ enabled: boolean; path: string | null; slots: Slot[] }>('/booking')
  const toast = useToast()
  const go = (p: Promise<unknown>) => void p.then(s.reload).catch(e => toast.error(msg(e)))
  return (
    <section className="card mt-6 grid gap-3" aria-label={t(S.appts)}>
      <h2 className="text-lg font-semibold">{t(S.appts)}</h2><p className="text-muted text-sm">{t(S.apptsHint)}</p>
      <Async s={s}>{s.data && <>
        {s.data.path && <input className="input" readOnly value={location.origin + s.data.path} aria-label={t(S.appts)} onFocus={e => e.target.select()} />}
        {owner && <div><button type="button" className="btn" onClick={() => go(api('PUT', '/settings/booking', { enabled: !s.data!.enabled }))}>{t(s.data.enabled ? S.turnOff : S.turnOn)}</button></div>}
        <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); go(api('POST', '/booking/slots', { starts_at: f.get('start'), minutes: Number(f.get('minutes')), weeks: Number(f.get('weeks')) })) }}>
          <label className="grid gap-1 text-sm"><span>{t(S.start)}</span><input className="input" type="datetime-local" name="start" required /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.mins)}</span><input className="input w-24" type="number" name="minutes" min={5} max={480} defaultValue={30} required /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.weeks)}</span><input className="input w-24" type="number" name="weeks" min={1} max={12} defaultValue={1} required /></label>
          <button type="submit" className="btn">{t(S.open)}</button>
        </form>
        <ul className="grid gap-2">{s.data.slots.map(x => <li key={x.id} className="flex flex-wrap items-center gap-3 text-sm">
          <span className="font-semibold">{when(x.starts_at)} ({x.minutes} min)</span>
          {x.booked_at ? <><span>{[x.name, x.phone, x.email, x.note].filter(Boolean).join(' · ')}</span><button type="button" className="btn btn-sm" onClick={() => go(api('POST', `/booking/slots/${x.id}/free`))}>{t(S.cancelB)}</button></>
            : <><span className="text-muted">{t(S.free)}</span><button type="button" className="btn btn-sm" onClick={() => go(api('DELETE', `/booking/slots/${x.id}`))}>{t(S.removeT)}</button></>}
        </li>)}</ul>
      </>}</Async>
    </section>
  )
}

export function ReviewRequestCard() {
  useLang()
  const s = useFetch<{ enabled: boolean; url: string | null; sent: number }>('/settings/review-request')
  const toast = useToast()
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(S.review)}>
      <h2 className="text-lg font-semibold">{t(S.review)}</h2><p className="text-muted text-sm">{t(S.reviewHint)}</p>
      <Async s={s}>{s.data && <form className="grid gap-3" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); void api('PUT', '/settings/review-request', { enabled: f.get('on') === 'on', url: f.get('url') || null }).then(s.reload).catch(x => toast.error(msg(x))) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.reviewUrl)}</span><input className="input" type="url" name="url" maxLength={300} pattern="https://.*" defaultValue={s.data.url ?? ''} /></label>
        <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" className="size-5 accent-(--accent)" name="on" defaultChecked={s.data.enabled} />{t(S.reviewOn)}</label>
        <div><button type="submit" className="btn">{t(S.save)}</button></div>
        <p className="text-muted text-sm">{t(S.sentSoFar)}: {s.data.sent}</p>
      </form>}</Async>
    </section>
  )
}

const KIND = { earn: S.earn, reverse: S.reverse, redeem: S.redeemed, adjust: S.adjusted, expire: S.expire }

export function Loyalty({ pid }: { pid: string }) {
  useLang()
  const owner = getRole() === 'owner'
  const s = useFetch<{ enabled: boolean; balance: number; worth: string; min_redeem: number; level: string | null; rewards: Reward[]; moves: { points: number; kind: keyof typeof KIND; note: string | null; created_at: string }[] }>(`/contacts/${pid}/loyalty`)
  const toast = useToast()
  const d = s.data
  if (!d || (!d.enabled && d.moves.length === 0)) return null
  const send = (what: 'redeem' | 'adjust') => (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget, f = new FormData(form)
    void api('POST', `/contacts/${pid}/loyalty/${what}`, { points: Number(f.get('points')), note: f.get('note') }).then(() => { form.reset(); s.reload() }).catch(x => toast.error(msg(x)))
  }
  const row = (what: 'redeem' | 'adjust', label: Text) => (
    <form className="flex flex-wrap items-end gap-2" onSubmit={send(what)}>
      <label className="grid gap-1 text-sm"><span>{t(S.points)}</span><input className="input w-28" type="number" name="points" step={1} min={what === 'redeem' ? d.min_redeem : undefined} required /></label>
      <label className="grid gap-1 text-sm"><span>{t(S.why)}</span><input className="input" name="note" maxLength={200} required /></label>
      <button type="submit" className="btn">{t(label)}</button>
    </form>
  )
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(S.loyalty)}>
      <h2 className="text-lg font-semibold">{t(S.loyalty)}: {d.balance} <span className="text-sm font-normal text-muted">({t(S.worth)} {rm(d.worth)})</span></h2>
      <p className="text-muted text-sm">{t(S.loyaltyHint)}</p>
      {d.level && <p className="text-sm">{t(S.level)}: <b>{d.level}</b></p>}
      {d.enabled && can('record_payments') && row('redeem', S.redeem)}
      {d.enabled && can('record_payments') && d.rewards.length > 0 && <div className="flex flex-wrap gap-2" role="group" aria-label={t(S.rewards)}>{d.rewards.map(x =>
        <button key={x.name} type="button" className="btn btn-sm" disabled={d.balance < x.points}
          onClick={() => void api('POST', `/contacts/${pid}/loyalty/redeem`, { reward: x.name }).then(s.reload).catch(e => toast.error(msg(e)))}>{t(S.redeem)}: {x.name} ({x.points})</button>)}</div>}
      {owner && row('adjust', S.adjust)}
      <ul className="grid gap-1 text-sm">{d.moves.map((m, i) => <li key={i} className="tabular-nums">{day(m.created_at)} · {t(KIND[m.kind])} · {m.points > 0 ? '+' : ''}{m.points}{m.note ? ` · ${m.note}` : ''}</li>)}</ul>
    </section>
  )
}

export function ShopPage({ token }: { token: string }) {
  const base = `/public/shop/${encodeURIComponent(token)}`
  const { v, state } = usePublic<{ business: string; enquiry_url: string | null; colors: ShopColors | null; blocks: ShopBlock[]; logo_url: string | null; banner: string | null
    items: { id: string; description: string; sizes: string[]; category: string | null }[] }>(base)
  // The business's own colours replace the app's card and muted styles, which could be unreadable on them. Text is only ever rendered as text.
  const c = v?.colors
  const card = c ? 'grid content-start gap-2 rounded-ui border p-3' : 'card grid content-start gap-2'
  const muted = c ? 'text-sm' : 'text-muted text-sm'
  const blocks: ShopBlock[] = v?.blocks.length ? v.blocks : [{ type: 'products', title: '', category: null }]
  return (
    <Shell title={S.shop} colors={c}>
      {state}
      {v && <>
        {v.logo_url && <img src={v.logo_url} alt="" className="max-h-20 max-w-48 object-contain" />}
        <p><b>{v.business}</b></p>
        {blocks.map((b, i) => {
          if (b.type === 'heading') return <h2 key={i} className="text-xl font-semibold break-words">{b.text}</h2>
          if (b.type === 'text') return <p key={i} className="whitespace-pre-line break-words">{b.text}</p>
          if (b.type === 'banner') return v.banner && <img key={i} src={v.banner} alt={v.business} className="w-full rounded-ui object-cover" />
          if (b.type === 'contact') return <address key={i} className="grid gap-1 not-italic break-words">
            {b.phone && <p><a className="underline" href={`tel:${b.phone.replace(/[^+0-9]/g, '')}`}>{b.phone}</a> · <a className="underline" href={`https://wa.me/${b.phone.replace(/\D/g, '').replace(/^0/, '60')}`} rel="noreferrer" target="_blank">WhatsApp</a></p>}
            {b.email && <p><a className="underline" href={`mailto:${b.email}`}>{b.email}</a></p>}
            {b.address && <p className="whitespace-pre-line">{b.address}</p>}
            {b.hours && <p>{b.hours}</p>}
          </address>
          const items = v.items.filter(x => !b.category || x.category === b.category)
          return <section key={i} className="grid gap-3" aria-label={b.title || t(S.shop)}>
            {b.title && <h2 className="text-lg font-semibold">{b.title}</h2>}
            {items.length === 0 && <p className={muted}>{t(S.noItems)}</p>}
            <ul className="grid gap-3 sm:grid-cols-2">{items.map(x => <li key={x.id} className={card}>
              <img src={`/api${base}/image/${x.id}`} alt={x.description} loading="lazy" className="max-h-48 w-full object-contain" />
              <h3 className="font-semibold">{x.description}</h3>
              {(x.category || x.sizes.length > 0) && <p className={muted}>{[x.category, x.sizes.join(', ')].filter(Boolean).join(' · ')}</p>}
              {v.enquiry_url && <a className={c ? 'rounded-ui px-4 py-2 text-center font-semibold' : 'btn'} style={c ? { background: c.accent, color: c.background } : undefined}
                href={`${v.enquiry_url}?about=${encodeURIComponent(x.description.slice(0, 200))}`}>{t(S.ask)}</a>}
            </li>)}</ul>
          </section>
        })}
      </>}
    </Shell>
  )
}

export function ShopCard() {
  useLang()
  const s = useFetch<ShopData>('/shop')
  const toast = useToast()
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(S.store)}>
      <h2 className="text-lg font-semibold">{t(S.store)}</h2><p className="text-muted text-sm">{t(S.storeHint)}</p>
      <Async s={s}>{s.data && <>
        {s.data.path && <input className="input" readOnly value={location.origin + s.data.path} aria-label={t(S.store)} onFocus={e => e.target.select()} />}
        <p className="text-sm">{t(S.shownN)}: {s.data.items}</p>
        <div><button type="button" className="btn" onClick={() => void api('PUT', '/settings/shop', { enabled: !s.data!.enabled }).then(s.reload).catch(x => toast.error(msg(x)))}>{t(s.data.enabled ? S.storeOff : S.storeOn)}</button></div>
        <ShopBuilder data={s.data} onSaved={s.reload} />
      </>}</Async>
    </section>
  )
}

export function ShopToggle({ id, shown, onChanged }: { id: string; shown: boolean; onChanged: () => void }) {
  useLang()
  const toast = useToast()
  if (getRole() !== 'owner') return null
  return <label className="mt-3 flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={shown}
    onChange={e => void api('PUT', `/catalog/items/${id}/shop`, { shown: e.target.checked }).then(onChanged).catch(x => toast.error(msg(x)))} />{t(S.inShop)}</label>
}
