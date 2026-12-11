import { useEffect, useState } from 'react'
import { can, publicApi } from './api'
import { msg, rm, useFetch } from './ui'
import { LANGS, locale, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { LinkCard } from './PortalCards'

// The customer's pages behind a secret link, outside the shell with no sign-in (src/api/customer.py), and the business's cards for them.
const S = {
  track: { en: 'Your order', ms: 'Pesanan anda', zh: '您的订单', ta: 'உங்கள் ஆர்டர்' }, loading: { en: 'Loading...', ms: 'Memuatkan...', zh: '加载中…', ta: 'ஏற்றுகிறது...' },
  todo: { en: 'Not started', ms: 'Belum bermula', zh: '未开始', ta: 'தொடங்கவில்லை' }, doing: { en: 'In progress', ms: 'Sedang dibuat', zh: '进行中', ta: 'நடைபெறுகிறது' },
  done: { en: 'Done', ms: 'Selesai', zh: '已完成', ta: 'முடிந்தது' }, due: { en: 'Expected by', ms: 'Dijangka siap', zh: '预计日期', ta: 'எதிர்பார்க்கும் தேதி' },
  items: { en: 'What you ordered', ms: 'Pesanan anda mengandungi', zh: '订购内容', ta: 'நீங்கள் ஆர்டர் செய்தவை' }, stages: { en: 'Progress', ms: 'Kemajuan', zh: '进度', ta: 'முன்னேற்றம்' },
  deliveries: { en: 'Deliveries', ms: 'Penghantaran', zh: '送货', ta: 'விநியோகங்கள்' }, signed: { en: 'Received', ms: 'Diterima', zh: '已签收', ta: 'பெறப்பட்டது' },
  issued: { en: 'On the way', ms: 'Dalam penghantaran', zh: '配送中', ta: 'வழியில்' },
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
} satisfies Record<string, Text>

const Shell = ({ title, children }: { title: Text; children: React.ReactNode }) => {
  const [lang] = useLang()
  return (
    <main className="mx-auto grid max-w-2xl gap-4 p-4">
      <nav className="flex justify-end gap-1">{LANGS.map(([code, name]) => <button key={code} type="button" className="btn" aria-pressed={lang === code} onClick={() => setLang(code)}>{name}</button>)}</nav>
      <h1 className="text-2xl font-semibold">{t(title)}</h1>
      {children}
    </main>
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
      </>}
    </Shell>
  )
}

export const TrackLink = ({ jobId }: { jobId: string }) => <LinkCard path={`/jobs/${jobId}/track-link`} title={S.trackH} hint={S.trackHint} />

interface Account {
  business: string; name: string
  orders: { id: string; label: string; status: 'todo' | 'doing' | 'done'; ordered_on: string; items: string | null; can_reorder: boolean; requested: boolean }[]
  invoices: { doc_no: string; total: string; issued_on: string }[]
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
