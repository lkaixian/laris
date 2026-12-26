import { useEffect, useState } from 'react'
import { publicApi } from './api'
import { msg, rm } from './ui'
import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { appLink, onAndroid } from './ScanPage'

// Public supplier page: #/s/<token>, rendered with no sign-in (publicApi sends no identity). Contract: src/api/portal.py.
const S = {
  own: { en: 'Do you use LARIS yourself?', ms: 'Anda juga guna LARIS?', zh: '您自己也使用 LARIS 吗？', ta: 'நீங்களும் LARIS பயன்படுத்துகிறீர்களா?' },
  ownHow: { en: 'Copy the address of this page. In your own LARIS open Customers, step Purchase order, and paste it under "Orders from other LARIS shops". These orders then go into yours with one press.', ms: 'Salin alamat halaman ini. Dalam LARIS anda, buka Pelanggan, langkah Pesanan belian, dan tampal di bawah "Pesanan daripada kedai LARIS lain". Pesanan ini masuk ke LARIS anda dengan satu tekan.', zh: '复制本页网址。在您自己的 LARIS 中打开“客户”的“采购订单”步骤，粘贴到“来自其他 LARIS 商店的订单”。之后一按即可把这些订单加入您的系统。', ta: 'இந்தப் பக்கத்தின் முகவரியை நகலெடுக்கவும். உங்கள் LARIS இல் வாடிக்கையாளர்கள், கொள்முதல் ஆணை படியைத் திறந்து "மற்ற LARIS கடைகளின் ஆர்டர்கள்" என்பதன் கீழ் ஒட்டவும். பிறகு ஒரே அழுத்தத்தில் இந்த ஆர்டர்கள் உங்களுடையதில் சேரும்.' },
  link: { en: 'Link this shop in the LARIS app', ms: 'Pautkan kedai ini dalam aplikasi LARIS', zh: '在 LARIS 应用中关联此商店', ta: 'இந்தக் கடையை LARIS செயலியில் இணை' },
  copy: { en: 'Copy the address', ms: 'Salin alamat', zh: '复制网址', ta: 'முகவரியை நகலெடு' }, copied: { en: 'Copied', ms: 'Disalin', zh: '已复制', ta: 'நகலெடுக்கப்பட்டது' },
  title: { en: 'Supplier page', ms: 'Halaman pembekal', zh: '供应商页面', ta: 'சப்ளையர் பக்கம்' }, from: { en: 'Orders from', ms: 'Pesanan daripada', zh: '订单来自', ta: 'ஆர்டர் அனுப்பியவர்' },
  loading: { en: 'Loading...', ms: 'Memuatkan...', zh: '加载中…', ta: 'ஏற்றுகிறது...' }, orders: { en: 'Purchase orders', ms: 'Pesanan belian', zh: '采购订单', ta: 'கொள்முதல் ஆர்டர்கள்' },
  noOrders: { en: 'No purchase orders yet.', ms: 'Belum ada pesanan belian.', zh: '暂无采购订单。', ta: 'கொள்முதல் ஆர்டர் இல்லை.' },
  date: { en: 'Delivery date you can promise', ms: 'Tarikh hantar yang boleh dijanjikan', zh: '可承诺的交货日期', ta: 'நீங்கள் உறுதியளிக்கும் வழங்கல் தேதி' },
  note: { en: 'Note (optional)', ms: 'Nota (pilihan)', zh: '备注（可选）', ta: 'குறிப்பு (விருப்பம்)' }, confirm: { en: 'Confirm order', ms: 'Sahkan pesanan', zh: '确认订单', ta: 'ஆர்டரை உறுதிசெய்' },
  confirmed: { en: 'Confirmed', ms: 'Disahkan', zh: '已确认', ta: 'உறுதியானது' }, received: { en: 'Goods received', ms: 'Barang diterima', zh: '已收货', ta: 'பெறப்பட்டது' },
  total: { en: 'Total', ms: 'Jumlah', zh: '合计', ta: 'மொத்தம்' }, prices: { en: 'Your prices', ms: 'Harga anda', zh: '您的价格', ta: 'உங்கள் விலைகள்' },
  packs: { en: 'Packs ordered at least', ms: 'Bilangan pek sekurang-kurangnya', zh: '起订包数', ta: 'குறைந்தபட்ச பொதிகள்' }, newPrice: { en: 'New price (RM)', ms: 'Harga baharu (RM)', zh: '新价格 (RM)', ta: 'புதிய விலை (RM)' },
  send: { en: 'Send for approval', ms: 'Hantar untuk kelulusan', zh: '提交审批', ta: 'ஒப்புதலுக்கு அனுப்பு' },
  pending: { en: 'Waiting for approval', ms: 'Menunggu kelulusan', zh: '等待审批', ta: 'ஒப்புதலுக்காகக் காத்திருக்கிறது' },
  approved: { en: 'Approved', ms: 'Diluluskan', zh: '已批准', ta: 'ஒப்புதல் அளிக்கப்பட்டது' }, rejected: { en: 'Not accepted', ms: 'Tidak diterima', zh: '未接受', ta: 'ஏற்கப்படவில்லை' },
} satisfies Record<string, Text>

interface View {
  business: string; vendor: string
  orders: { id: string; doc_no: string; status: string; total: string; expected_on: string | null; supplier_confirmed_at: string | null; supplier_date: string | null; lines: { description: string; qty: string; uom: string; unit_price: string }[] }[]
  offers: { id: string; product: string; base_uom: string; pack_label: string; pack_size: string; tiers: { min_packs: string; price: string }[] }[]
  updates: { offer_id: string; min_packs: number; price: string; status: 'pending' | 'approved' | 'rejected' }[]
}

export default function SupplierPortal({ token }: { token: string }) {
  const [lang] = useLang()
  const base = `/public/supplier/${encodeURIComponent(token)}`
  const [v, setV] = useState<View>()
  const [error, setError] = useState('')
  const [n, setN] = useState(0)
  const [copied, setCopied] = useState(false)
  useEffect(() => { publicApi<View>('GET', base).then(setV, e => setError(msg(e))) }, [base, n])
  const send = (path: string, body: object) => publicApi('POST', base + path, body).then(() => { setError(''); setN(x => x + 1) }, e => setError(msg(e)))
  return (
    <main data-plain className="mx-auto grid max-w-2xl gap-4 p-4">
      <nav className="flex justify-end gap-1">{LANGS.map(([code, name]) => <button key={code} type="button" className="btn" aria-pressed={lang === code} onClick={() => setLang(code)}>{name}</button>)}</nav>
      <h1 className="text-2xl font-semibold">{t(S.title)}</h1>
      {error && <p role="alert" className="border-l-4 border-amber pl-3">{error}</p>}
      {!v ? !error && <p role="status">{t(S.loading)}</p> : <>
        <p>{t(S.from)} <b>{v.business}</b> · {v.vendor}</p>
        <h2 className="text-lg font-semibold">{t(S.orders)}</h2>
        {v.orders.length === 0 && <p className="text-muted">{t(S.noOrders)}</p>}
        {v.orders.map(o => <section key={o.id} className="card grid gap-2" aria-label={o.doc_no}>
          <h3 className="font-semibold">{o.doc_no} {o.status === 'received' && <span className="badge">{t(S.received)}</span>}</h3>
          <ul className="grid gap-1 text-sm">{o.lines.map((l, i) => <li key={i}>{l.description}: {Number(l.qty)} {l.uom} × {rm(l.unit_price)}</li>)}</ul>
          <p className="text-sm font-semibold">{t(S.total)}: {rm(o.total)}</p>
          {o.supplier_confirmed_at && <p className="text-sm">{t(S.confirmed)} {o.supplier_date}</p>}
          {o.status !== 'received' && <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); void send(`/orders/${o.id}/confirm`, { delivery_date: f.get('date') || null, note: f.get('note') || null }) }}>
            <label className="grid gap-1 text-sm"><span>{t(S.date)}</span><input className="input" type="date" name="date" defaultValue={o.supplier_date ?? o.expected_on ?? ''} /></label>
            <label className="grid gap-1 text-sm"><span>{t(S.note)}</span><input className="input" name="note" maxLength={300} /></label>
            <button type="submit" className="btn">{t(S.confirm)}</button>
          </form>}
        </section>)}
        <details className="card"><summary className="min-h-11 cursor-pointer py-2 font-semibold">{t(S.own)}</summary>
          <p className="text-sm">{t(S.ownHow)}</p>
          <div className="mt-2 flex flex-wrap gap-2"><button type="button" className="btn" onClick={() => void navigator.clipboard.writeText(location.href).then(() => setCopied(true), () => setCopied(false))}>{t(copied ? S.copied : S.copy)}</button>
          {onAndroid() && <a className="btn btn-primary" href={appLink({ l: token })}>{t(S.link)}</a>}</div></details>
        {v.offers.length > 0 && <h2 className="text-lg font-semibold">{t(S.prices)}</h2>}
        {v.offers.map(o => <section key={o.id} className="card grid gap-2" aria-label={o.product}>
          <h3 className="font-semibold">{o.product} <span className="text-sm font-normal text-muted">{o.pack_label} ({Number(o.pack_size)} {o.base_uom})</span></h3>
          {o.tiers.map(tier => {
            const u = v.updates.find(x => x.offer_id === o.id && x.min_packs === Number(tier.min_packs))
            return <form key={tier.min_packs} className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); const f = e.currentTarget; void send('/prices', { offer_id: o.id, min_packs: Number(tier.min_packs), price: new FormData(f).get('price') }).then(() => f.reset()) }}>
              <span className="text-sm">{t(S.packs)} {tier.min_packs}: <b>{rm(tier.price)}</b></span>
              <label className="grid gap-1 text-sm"><span>{t(S.newPrice)}</span><input className="input w-32" type="number" name="price" min={0.0001} step="any" required /></label>
              <button type="submit" className="btn">{t(S.send)}</button>
              {u && <span className="text-muted text-sm">{rm(u.price)}: {t(S[u.status])}</span>}
            </form>
          })}
        </section>)}
      </>}
    </main>
  )
}
