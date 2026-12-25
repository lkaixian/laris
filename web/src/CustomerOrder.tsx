import { useEffect, useRef, useState } from 'react'
import { publicApi } from './api'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { Icon } from './icons'
import { CustomerFrame, Items, dayOf } from './CustomerFrame'
import type { Item, Shop } from './CustomerFrame'
import { stepsOf } from './orderSteps'
import { savePng, svgSrc } from './payPng'
import { Skeleton, msg, rm } from './ui'

// #/o/<token>: the customer's order, from the accepted quotation to the receipt (GET /api/public/order/{token}). A quotation link becomes this page once it is accepted.
type St = 'todo' | 'doing' | 'done'
interface Pay { what: 'deposit' | 'balance'; amount: string; reference: string; qr: { svg: string; amount_in_qr: boolean; merchant: string | null; bank: string } | null; online: string | null; bank_details: string | null }
interface Order {
  shop: Shop; label: string; status: St; due_on: string | null; ordered_on: string; lines: Item[]; stages: { name: string; status: St }[]
  deliveries: { doc_no: string; status: 'issued' | 'signed'; issued_on: string }[]
  documents?: { id: string; kind: string; doc_no: string; total: string | null }[]; total?: string | null; paid?: string; balance?: string | null; pay?: Pay | null
}
const S = {
  order: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' }, on: { en: 'ordered {0}', ms: 'dipesan {0}', zh: '{0} 下单', ta: '{0} அன்று ஆர்டர்' },
  thanks: { en: 'Thank you. The quotation is accepted, and this is now the page of your order. Keep this link.', ms: 'Terima kasih. Sebut harga diterima, dan ini kini halaman pesanan anda. Simpan pautan ini.', zh: '谢谢您。报价单已接受，本页现为您的订单页面，请保存此链接。', ta: 'நன்றி. விலைப்புள்ளி ஏற்கப்பட்டது; இது இப்போது உங்கள் ஆர்டரின் பக்கம். இந்த இணைப்பை வைத்திருங்கள்.' },
  h_received: { en: 'We have your order', ms: 'Pesanan anda diterima', zh: '已收到您的订单', ta: 'உங்கள் ஆர்டர் கிடைத்தது' }, h_making: { en: 'Your order is being made', ms: 'Pesanan anda sedang disiapkan', zh: '您的订单正在制作', ta: 'உங்கள் ஆர்டர் தயாராகிறது' },
  h_ready: { en: 'Your order is ready', ms: 'Pesanan anda sudah siap', zh: '您的订单已完成', ta: 'உங்கள் ஆர்டர் தயார்' }, h_way: { en: 'Your order is on the way', ms: 'Pesanan anda dalam penghantaran', zh: '您的订单正在配送', ta: 'உங்கள் ஆர்டர் வழியில் உள்ளது' },
  h_got: { en: 'Your order was delivered', ms: 'Pesanan anda telah dihantar', zh: '您的订单已送达', ta: 'உங்கள் ஆர்டர் வந்து சேர்ந்தது' }, h_all: { en: 'Delivered and paid. Thank you', ms: 'Dihantar dan dibayar. Terima kasih', zh: '已送达并付清，谢谢您', ta: 'வந்து சேர்ந்தது, செலுத்தப்பட்டது. நன்றி' },
  due: { en: 'Expected by {0}', ms: 'Dijangka siap pada {0}', zh: '预计 {0} 前完成', ta: '{0} க்குள் எதிர்பார்க்கலாம்' },
  p_deposit: { en: 'Deposit to pay', ms: 'Deposit perlu dibayar', zh: '应付订金', ta: 'செலுத்த வேண்டிய முன்பணம்' }, p_balance: { en: 'Balance to pay', ms: 'Baki perlu dibayar', zh: '应付余款', ta: 'செலுத்த வேண்டிய மீதம்' },
  scan: { en: 'Scan with your bank or e-wallet app. The amount is filled in.', ms: 'Imbas dengan aplikasi bank atau e-dompet anda. Jumlah sudah diisi.', zh: '用银行或电子钱包应用扫码，金额已填好。', ta: 'உங்கள் வங்கி அல்லது மின்-வாலட் செயலியால் ஸ்கேன் செய்யவும். தொகை நிரப்பப்பட்டுள்ளது.' },
  scanType: { en: 'Scan with your bank or e-wallet app and type the amount above.', ms: 'Imbas dengan aplikasi bank atau e-dompet anda dan taip jumlah di atas.', zh: '用银行或电子钱包应用扫码，并输入上方金额。', ta: 'உங்கள் வங்கி அல்லது மின்-வாலட் செயலியால் ஸ்கேன் செய்து மேலே உள்ள தொகையை உள்ளிடவும்.' },
  to: { en: 'To {0}', ms: 'Kepada {0}', zh: '收款方：{0}', ta: 'பெறுநர்: {0}' }, ref: { en: 'Reference: {0}', ms: 'Rujukan: {0}', zh: '参考号：{0}', ta: 'குறிப்பு: {0}' },
  same: { en: 'Paying on this phone? Save the picture, then open it from the QR scanner in your bank app.', ms: 'Membayar dengan telefon ini? Simpan gambar, kemudian buka dari pengimbas QR dalam aplikasi bank anda.', zh: '用这部手机付款？先保存图片，再在银行应用的扫码页面从相册中选取。', ta: 'இந்தத் தொலைபேசியில் செலுத்துகிறீர்களா? படத்தைச் சேமித்து, வங்கிச் செயலியின் QR ஸ்கேனரில் திறக்கவும்.' },
  save: { en: 'Save the QR picture', ms: 'Simpan gambar QR', zh: '保存二维码图片', ta: 'QR படத்தைச் சேமி' }, online: { en: 'Pay online', ms: 'Bayar dalam talian', zh: '在线付款', ta: 'ஆன்லைனில் செலுத்து' },
  bank: { en: 'Bank transfer', ms: 'Pindahan bank', zh: '银行转账', ta: 'வங்கிப் பரிமாற்றம்' }, noWay: { en: 'Ask the shop how it would like to be paid.', ms: 'Tanya kedai cara pembayaran yang diingini.', zh: '请向商家咨询付款方式。', ta: 'எப்படிச் செலுத்துவது எனக் கடையிடம் கேட்கவும்.' },
  after: { en: 'The shop checks its account and records your payment. The receipt then appears on this page.', ms: 'Kedai menyemak akaunnya dan merekod bayaran anda. Resit kemudian dipaparkan di halaman ini.', zh: '商家核对账户后会登记您的付款，收据随后显示在本页。', ta: 'கடை தன் கணக்கைச் சரிபார்த்து உங்கள் கட்டணத்தைப் பதிவு செய்யும். பின் ரசீது இந்தப் பக்கத்தில் தோன்றும்.' },
  steps: { en: 'Where it is', ms: 'Kedudukan pesanan', zh: '订单进度', ta: 'எங்கே உள்ளது' }, s_ok: { en: 'Order confirmed', ms: 'Pesanan disahkan', zh: '订单已确认', ta: 'ஆர்டர் உறுதி' }, s_dep: { en: 'Deposit', ms: 'Deposit', zh: '订金', ta: 'முன்பணம்' },
  s_make: { en: 'Making it', ms: 'Menyiapkannya', zh: '制作', ta: 'தயாரிப்பு' }, s_go: { en: 'Delivery', ms: 'Penghantaran', zh: '送货', ta: 'விநியோகம்' }, s_paid: { en: 'Paid in full', ms: 'Dibayar penuh', zh: '全部付清', ta: 'முழுவதும் செலுத்தப்பட்டது' },
  done: { en: 'Done', ms: 'Selesai', zh: '已完成', ta: 'முடிந்தது' }, now: { en: 'Now', ms: 'Sekarang', zh: '进行中', ta: 'இப்போது' }, next: { en: 'Next', ms: 'Seterusnya', zh: '待进行', ta: 'அடுத்து' },
  signed: { en: 'received', ms: 'diterima', zh: '已签收', ta: 'பெறப்பட்டது' }, issued: { en: 'on the way', ms: 'dalam perjalanan', zh: '配送中', ta: 'வழியில்' },
  items: { en: 'What you ordered', ms: 'Barang yang dipesan', zh: '订购内容', ta: 'நீங்கள் ஆர்டர் செய்தவை' }, total: { en: 'Total', ms: 'Jumlah', zh: '总计', ta: 'மொத்தம்' }, paid: { en: 'Paid', ms: 'Dibayar', zh: '已付', ta: 'செலுத்தியது' }, left: { en: 'Left to pay', ms: 'Baki', zh: '余额', ta: 'மீதம்' },
  docs: { en: 'Your documents', ms: 'Dokumen anda', zh: '您的单据', ta: 'உங்கள் ஆவணங்கள்' }, retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' }, gone: { en: 'This page is not available', ms: 'Halaman ini tidak tersedia', zh: '此页面不可用', ta: 'இந்தப் பக்கம் கிடைக்கவில்லை' }, loading: { en: 'Loading your order', ms: 'Memuatkan pesanan anda', zh: '正在加载您的订单', ta: 'உங்கள் ஆர்டரை ஏற்றுகிறது' },
  k_quotation: { en: 'Quotation', ms: 'Sebut harga', zh: '报价单', ta: 'விலைப்புள்ளி' }, k_proforma: { en: 'Proforma', ms: 'Proforma', zh: '形式发票', ta: 'ப்ரோஃபார்மா' }, k_delivery_order: { en: 'Delivery order', ms: 'Order penghantaran', zh: '送货单', ta: 'டெலிவரி ஆர்டர்' },
  k_invoice: { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்' }, k_receipt: { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' }, k_credit_note: { en: 'Credit note', ms: 'Nota kredit', zh: '贷项通知单', ta: 'கிரெடிட் நோட்' },
} satisfies Record<string, Text>
const say = (k: keyof typeof S, v = '') => t(S[k]).replace('{0}', v)

const headline = (v: Order) => {
  const got = v.deliveries.length > 0 && v.deliveries.every(d => d.status === 'signed')
  return got && v.balance != null && Number(v.balance) <= 0 ? 'h_all' : got ? 'h_got' : v.deliveries.length ? 'h_way' : v.status === 'done' ? 'h_ready' : v.status === 'doing' ? 'h_making' : 'h_received'
}

function PayBox({ p }: { p: Pay }) {
  const q = p.qr
  return (
    <section className={`cu-box cu-pay ${q ? 'has-qr' : ''}`} aria-labelledby="o-pay">
      <div><h2 id="o-pay">{say(`p_${p.what}`)}</h2><p className="cu-amount">{rm(p.amount)}</p></div>
      {q && <img className="cu-qr" alt="DuitNow QR" src={svgSrc(q.svg)} />}
      <div className="cu-how">
        {p.online && <a className="btn btn-primary" href={p.online}>{say('online')}</a>}
        {q && <><p>{say(q.amount_in_qr ? 'scan' : 'scanType')}</p><p>{say('same')}</p>
          <button type="button" className={`btn justify-self-start ${p.online ? '' : 'btn-primary'}`} onClick={() => void savePng({ ...q, amount: p.amount, reference: p.reference })}>{say('save')}</button></>}
        <p>{q && <>{say('to', q.merchant || q.bank)}<br /></>}{say('ref', p.reference)}</p>
        {!q && !p.online && !p.bank_details && <p>{say('noWay')}</p>}
      </div>
      {p.bank_details && <div className="cu-bank"><h3 className="font-semibold">{say('bank')}</h3>{p.bank_details}</div>}
      <p className="cu-sub">{say('after')}</p>
    </section>
  )
}

export function OrderTrack({ token }: { token: string }) {
  const [lang] = useLang(), [v, setV] = useState<Order>(), [err, setErr] = useState(''), [n, setN] = useState(0), h1 = useRef<HTMLHeadingElement>(null)
  const base = `/public/order/${encodeURIComponent(token)}`, fresh = location.hash.includes('ok=1')
  useEffect(() => { setErr(''); publicApi<Order>('GET', base).then(setV, e => setErr(msg(e))) }, [base, n])
  // Paid in the bank app, then back here: show what changed.
  useEffect(() => { let at = Date.now(); const h = () => { if (document.visibilityState === 'visible' && Date.now() - at > 15_000) { at = Date.now(); setN(x => x + 1) } }; document.addEventListener('visibilitychange', h); return () => document.removeEventListener('visibilitychange', h) }, [])
  useEffect(() => { if (v) { document.title = `${say('order')} ${v.label} · ${v.shop.name}`; h1.current?.focus() } }, [!v, lang])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!v) return <CustomerFrame>{err ? <div className="cu-box grid justify-items-start gap-3" role="alert"><h1>{say('gone')}</h1><p>{err}</p><button type="button" className="btn" onClick={() => setN(n + 1)}>{say('retry')}</button></div>
    : <div className="cu-box" aria-busy="true"><p role="status" className="sr-only">{say('loading')}</p><Skeleton rows={5} /></div>}</CustomerFrame>
  const notes: Record<string, string[]> = { ok: [dayOf(v.ordered_on)], make: v.stages.map(s => `${s.name}: ${say(s.status === 'todo' ? 'next' : s.status === 'doing' ? 'now' : 'done')}`), go: v.deliveries.map(d => `${d.doc_no}, ${dayOf(d.issued_on)}: ${say(d.status)}`) }
  return (
    <CustomerFrame shop={v.shop} about={`${say('order')} ${v.label}`}>
      {fresh && <p className="cu-note" role="status">{say('thanks')}</p>}
      <div><h1 ref={h1} tabIndex={-1}>{say(headline(v))}</h1>
        <p className="cu-sub">{say('order')} {v.label}, {say('on', dayOf(v.ordered_on))}{v.due_on && v.status !== 'done' && <><br />{say('due', dayOf(v.due_on))}</>}</p></div>
      {v.pay && <PayBox p={v.pay} />}
      <section className="cu-box" aria-labelledby="o-steps"><h2 id="o-steps">{say('steps')}</h2>
        <ol className="cu-steps">{stepsOf(v).map(s => (
          <li key={s.key} className={s.at} aria-current={s.at === 'now' ? 'step' : undefined}><span className="cu-dot" aria-hidden="true">{s.at === 'done' && <Icon name="check" className="size-4" />}</span>
            <div><b>{say(`s_${s.key}`)}<span className="sr-only">: {say(s.at)}</span></b>{notes[s.key]?.map(x => <small key={x}>{x}</small>)}</div></li>))}</ol></section>
      {v.lines.length > 0 && <section className="cu-box" aria-labelledby="o-items"><h2 id="o-items">{say('items')}</h2><Items list={v.lines} />
        {v.total != null && <dl className="cu-sums"><dt>{say('total')}</dt><dd>{rm(v.total)}</dd><dt>{say('paid')}</dt><dd>{rm(v.paid)}</dd><dt className="cu-total">{say('left')}</dt><dd className="cu-total">{rm(v.balance)}</dd></dl>}</section>}
      {!!v.documents?.length && <section className="cu-box" aria-labelledby="o-docs"><h2 id="o-docs">{say('docs')}</h2>
        <ul className="cu-docs">{v.documents.map(d => <li key={d.id}><a href={`/api${base}/documents/${d.id}/pdf`} download><span>{say(`k_${d.kind}` as 'k_invoice')} {d.doc_no}</span><span className="cu-num">{d.kind !== 'delivery_order' && d.total != null && rm(d.total)} PDF</span></a></li>)}</ul></section>}
    </CustomerFrame>
  )
}
