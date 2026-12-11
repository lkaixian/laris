import { useEffect, useState } from 'react'
import { publicApi } from './api'
import { msg } from './ui'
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
