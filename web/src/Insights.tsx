import { Capped } from './kit'
import { MOCK, api, can } from './api'
import type { Me } from './api'
import { useState } from 'react'
import { Waste } from './Waste'
import { Async, PageHeader, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

const V = {
  title: { en: 'What LARIS did for you, last 30 days', ms: 'Apa yang LARIS lakukan untuk anda, 30 hari lepas', zh: 'LARIS 为您做了什么（最近 30 天）', ta: 'LARIS உங்களுக்குச் செய்தது (கடந்த 30 நாட்கள்)' },
  enq: { en: 'Enquiries received', ms: 'Pertanyaan diterima', zh: '收到的询价', ta: 'பெற்ற விசாரணைகள்' },
  after: { en: 'Outside 9am to 6pm or on a Sunday', ms: 'Di luar 9 pagi hingga 6 petang atau pada hari Ahad', zh: '9 点至 18 点以外或星期日', ta: 'காலை 9 முதல் மாலை 6 மணிக்கு வெளியே அல்லது ஞாயிறு' },
  sent: { en: 'Quotes sent', ms: 'Sebut harga dihantar', zh: '已发送报价', ta: 'அனுப்பிய விலைப்புள்ளிகள்' },
  median: { en: 'Median time from enquiry to quote', ms: 'Masa median dari pertanyaan ke sebut harga', zh: '从询价到报价的中位时间', ta: 'விசாரணையிலிருந்து விலைப்புள்ளி வரை நடுநிலை நேரம்' },
  fast: { en: 'After-hours enquiries quoted within 15 minutes', ms: 'Pertanyaan luar waktu bekerja disebut harga dalam 15 minit', zh: '非工作时间的询价在 15 分钟内报价', ta: 'வேலை நேரத்திற்கு வெளியே 15 நிமிடத்தில் விலைப்புள்ளி' },
  saved: { en: 'Hours saved (estimate)', ms: 'Jam dijimatkan (anggaran)', zh: '节省的小时数（估算）', ta: 'சேமித்த மணிநேரம் (மதிப்பீடு)' },
  manual: { en: 'Minutes one quote takes you by hand', ms: 'Minit satu sebut harga mengambil masa secara manual', zh: '手工做一份报价需要的分钟数', ta: 'ஒரு விலைப்புள்ளியை கையால் செய்ய ஆகும் நிமிடங்கள்' },
  note: { en: 'Worked out from your own records. The hours saved are an estimate from the minutes you enter, not a measurement.', ms: 'Dikira daripada rekod anda sendiri. Jam dijimatkan ialah anggaran daripada minit yang anda masukkan, bukan ukuran.', zh: '根据您自己的记录计算。节省的小时数是依据您输入的分钟数估算的，并非实测。', ta: 'உங்கள் சொந்தப் பதிவுகளிலிருந்து கணக்கிடப்பட்டது. சேமித்த மணிநேரம் நீங்கள் உள்ளிட்ட நிமிடங்களிலிருந்து மதிப்பீடு, அளவீடு அல்ல.' },
  alerts: { en: 'Quotes a cost rise has caught', ms: 'Sebut harga terjejas oleh kenaikan kos', zh: '受成本上涨影响的报价', ta: 'செலவு உயர்வால் பாதிக்கப்பட்ட விலைப்புள்ளிகள்' },
  risk: { en: 'Margin at risk', ms: 'Margin berisiko', zh: '面临风险的利润', ta: 'ஆபத்திலுள்ள லாபம்' },
  none: { en: 'No quote has been sent from an enquiry yet.', ms: 'Belum ada sebut harga dihantar daripada pertanyaan.', zh: '还没有从询价发出的报价。', ta: 'விசாரணையிலிருந்து இன்னும் விலைப்புள்ளி அனுப்பப்படவில்லை.' },
} satisfies Record<string, Text>
interface Value { days: number; manual_minutes: number; enquiries: number; after_hours_enquiries: number; quotes_sent: number; median_minutes: number | null
  after_hours_quoted_within_15_min: number; hours_saved_estimate: number; cost_alerts?: { quotes: number; margin_at_risk: string } }
const MANUAL_KEY = 'laris.manualMinutes'

function ValueCard() {
  const [lang] = useLang()
  const [manual, setManual] = useState(() => { const n = Number(localStorage.getItem(MANUAL_KEY)); return n >= 1 && n <= 240 ? n : 20 })
  const s = useFetch<Value>(`/insights/value?manual_minutes=${manual}`)
  const d = s.data
  const mins = (m: number | null) => m == null ? '-' : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${Math.round(m % 60)} min`
  const tiles: [Text, string][] = d ? [[V.enq, String(d.enquiries)], [V.after, String(d.after_hours_enquiries)], [V.sent, String(d.quotes_sent)], [V.median, mins(d.median_minutes)],
    [V.fast, String(d.after_hours_quoted_within_15_min)], [V.saved, d.median_minutes == null ? '-' : `${d.hours_saved_estimate} h`],
    ...(d.cost_alerts ? [[V.alerts, String(d.cost_alerts.quotes)] as [Text, string], [V.risk, rm(d.cost_alerts.margin_at_risk)] as [Text, string]] : [])] : []
  return (
    <section className="card mb-4 grid gap-3" aria-labelledby="value-h">
      <h2 id="value-h" className="text-lg font-semibold">{t(V.title, lang)}</h2>
      <Async s={s} rows={2}>{d && <>
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {tiles.map(([k, v]) => <div key={k.en} className="rounded-ui bg-tint p-3"><dt className="text-sm text-muted">{t(k, lang)}</dt><dd className="text-md font-semibold tabular-nums">{v}</dd></div>)}
        </dl>
        {d.median_minutes == null && <p className="text-sm text-muted">{t(V.none, lang)}</p>}
        <label className="flex flex-wrap items-center gap-2 text-sm">{t(V.manual, lang)}
          <input className="input w-24" type="number" min={1} max={240} value={manual}
            onChange={e => { const n = Math.min(240, Math.max(1, Math.round(Number(e.target.value) || 1))); setManual(n); localStorage.setItem(MANUAL_KEY, String(n)) }} /></label>
        <p className="text-sm text-muted">{t(V.note, lang)}</p>
      </>}</Async>
    </section>
  )
}

// Performance (src/api/insights.py): figures worked out from the records by fixed rules. Each section asks the server, which checks the permission again.
const S = {
  title: { en: 'Performance', ms: 'Prestasi', zh: '经营表现', ta: 'செயல்திறன்' },
  desc: { en: 'Worked out from your records by fixed rules.', ms: 'Dikira daripada rekod anda dengan peraturan tetap.', zh: '按固定规则从您的记录计算。', ta: 'உங்கள் பதிவுகளிலிருந்து நிலையான விதிகளால் கணக்கிடப்பட்டது.' },
  demo: { en: 'Not available in the demo.', ms: 'Tiada dalam demo.', zh: '演示版不提供。', ta: 'டெமோவில் இல்லை.' },
  answered: { en: 'Enquiries answered', ms: 'Pertanyaan dijawab', zh: '已回复咨询', ta: 'பதிலளித்த விசாரணைகள்' },
  firstAnswer: { en: 'First answer (avg)', ms: 'Jawapan pertama (purata)', zh: '首次回复（平均）', ta: 'முதல் பதில் (சராசரி)' },
  quotesWon: { en: 'Quotes won', ms: 'Sebut harga dimenangi', zh: '成交报价', ta: 'வென்ற மேற்கோள்கள்' },
  staff: { en: 'Staff, last 30 days', ms: 'Kakitangan, 30 hari lepas', zh: '员工（最近 30 天）', ta: 'ஊழியர்கள், கடந்த 30 நாள்' },
  person: { en: 'Person', ms: 'Orang', zh: '人员', ta: 'நபர்' }, done: { en: 'Jobs done', ms: 'Kerja siap', zh: '完成工作', ta: 'முடித்த வேலை' },
  onTime: { en: 'On time', ms: 'Tepat masa', zh: '按时', ta: 'நேரத்தில்' }, open: { en: 'Open', ms: 'Belum siap', zh: '未完成', ta: 'நிலுவை' }, overdue: { en: 'Overdue', ms: 'Lewat', zh: '逾期', ta: 'தாமதம்' },
  health: { en: 'Business health score', ms: 'Skor kesihatan perniagaan', zh: '经营健康分', ta: 'வணிக ஆரோக்கிய மதிப்பெண்' },
  collections: { en: 'Money collected on time', ms: 'Wang dikutip tepat masa', zh: '按时收款', ta: 'நேரத்தில் வசூல்' },
  on_time: { en: 'Jobs finished by their date', ms: 'Kerja siap mengikut tarikh', zh: '按期完工', ta: 'தேதிக்குள் முடித்த வேலை' },
  quotes_won: { en: 'Quotes won', ms: 'Sebut harga berjaya', zh: '报价成交', ta: 'வென்ற விலைப்புள்ளிகள்' },
  sales_trend: { en: 'Sales against the 30 days before', ms: 'Jualan berbanding 30 hari sebelumnya', zh: '销售对比前 30 天', ta: 'முந்தைய 30 நாளுடன் விற்பனை' },
  noData: { en: 'Not enough records yet', ms: 'Rekod belum mencukupi', zh: '记录还不够', ta: 'போதிய பதிவுகள் இல்லை' },
  wl: { en: 'Won and lost quotes, last 90 days', ms: 'Sebut harga menang dan kalah, 90 hari lepas', zh: '成交与流失报价（最近 90 天）', ta: 'வென்ற, இழந்த விலைப்புள்ளிகள் (90 நாள்)' },
  reason: { en: 'Reason', ms: 'Sebab', zh: '原因', ta: 'காரணம்' }, won: { en: 'Won', ms: 'Menang', zh: '成交', ta: 'வென்றது' }, lost: { en: 'Lost', ms: 'Kalah', zh: '流失', ta: 'இழந்தது' },
  quote: { en: 'Quote', ms: 'Sebut harga', zh: '报价单', ta: 'விலைப்புள்ளி' }, who: { en: 'Customer', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்' },
  none: { en: 'Not recorded', ms: 'Tidak direkodkan', zh: '未记录', ta: 'பதிவு இல்லை' }, price: { en: 'Price', ms: 'Harga', zh: '价格', ta: 'விலை' }, timing: { en: 'Timing', ms: 'Masa', zh: '时间', ta: 'நேரம்' },
  competitor: { en: 'Competitor', ms: 'Pesaing', zh: '竞争对手', ta: 'போட்டியாளர்' }, product: { en: 'Product or quality', ms: 'Produk atau mutu', zh: '产品或质量', ta: 'பொருள் / தரம்' },
  relationship: { en: 'Relationship', ms: 'Hubungan', zh: '客户关系', ta: 'உறவு' }, no_reply: { en: 'No reply', ms: 'Tiada balasan', zh: '没有回复', ta: 'பதில் இல்லை' }, other: { en: 'Other', ms: 'Lain-lain', zh: '其他', ta: 'மற்றவை' },
  repeat: { en: 'Due to order again', ms: 'Hampir masa memesan semula', zh: '该再次下单的客户', ta: 'மீண்டும் ஆர்டர் செய்ய வேண்டியவர்கள்' },
  last: { en: 'Last order', ms: 'Pesanan terakhir', zh: '上次订单', ta: 'கடைசி ஆர்டர்' }, usual: { en: 'Usual gap (days)', ms: 'Jarak biasa (hari)', zh: '常见间隔（天）', ta: 'வழக்கமான இடைவெளி (நாள்)' },
  draft: { en: 'Win-back message', ms: 'Mesej menarik semula', zh: '挽回信息', ta: 'மீண்டும் அழைக்கும் செய்தி' },
  draftHint: { en: 'A draft for you to edit and send yourself. LARIS sends nothing.', ms: 'Draf untuk anda ubah dan hantar sendiri. LARIS tidak menghantar apa-apa.', zh: '草稿，供您修改后自行发送。LARIS 不会代发。', ta: 'நீங்கள் திருத்தி நீங்களே அனுப்பும் வரைவு. LARIS எதையும் அனுப்பாது.' },
  copy: { en: 'Copy', ms: 'Salin', zh: '复制', ta: 'நகலெடு' }, copied: { en: 'Copied.', ms: 'Disalin.', zh: '已复制。', ta: 'நகலெடுக்கப்பட்டது.' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' },
  winback: {
    en: 'Hi {name}, it has been a while since your last order with {biz} (on {date}). If you need anything again, just reply here and we will send you a quote. Thank you!',
    ms: 'Hai {name}, sudah agak lama sejak pesanan terakhir anda di {biz} (pada {date}). Jika anda perlukan apa-apa lagi, balas di sini dan kami akan hantar sebut harga. Terima kasih!',
    zh: '您好 {name}，距离您上次在 {biz} 下单（{date}）已有一段时间。如需再次订购，直接回复此消息，我们会为您报价。谢谢！',
    ta: 'வணக்கம் {name}, {biz} இல் உங்கள் கடைசி ஆர்டர் ({date}) முடிந்து சிறிது காலமாகிறது. மீண்டும் ஏதாவது தேவைப்பட்டால் இங்கே பதில் அனுப்புங்கள், விலைப்புள்ளி அனுப்புவோம். நன்றி!',
  },
  nobody: { en: 'Nobody right now.', ms: 'Tiada buat masa ini.', zh: '目前没有。', ta: 'இப்போது யாரும் இல்லை.' },
  quiet: { en: 'Quiet for 90 days or more', ms: 'Senyap 90 hari atau lebih', zh: '90 天以上未下单', ta: '90 நாட்களுக்கு மேல் ஆர்டர் இல்லை' },
  leads: { en: 'Most promising open quotes', ms: 'Sebut harga terbuka paling berpotensi', zh: '最有希望的未决报价', ta: 'நம்பிக்கையான நிலுவை விலைப்புள்ளிகள்' },
  score: { en: 'Score', ms: 'Skor', zh: '评分', ta: 'மதிப்பெண்' }, value: { en: 'Value', ms: 'Nilai', zh: '金额', ta: 'மதிப்பு' },
  leadRule: { en: 'Points for: opened by the customer, ordered before, referred, recently sent.', ms: 'Markah untuk: dibuka pelanggan, pernah memesan, dirujuk, baru dihantar.', zh: '加分项：客户已打开、曾下单、经介绍、最近发送。', ta: 'புள்ளிகள்: திறக்கப்பட்டது, முன்பு ஆர்டர், பரிந்துரை, சமீபத்தில் அனுப்பியது.' },
  odd: { en: 'Worth a second look', ms: 'Perlu disemak semula', zh: '值得复查', ta: 'மீண்டும் பார்க்க வேண்டியவை' },
  dupBill: { en: 'Same supplier and amount twice', ms: 'Pembekal dan jumlah sama dua kali', zh: '同一供应商同一金额出现两次', ta: 'ஒரே சப்ளையர், ஒரே தொகை இருமுறை' },
  dupInv: { en: 'Same customer invoiced the same amount twice', ms: 'Pelanggan sama diinvois jumlah sama dua kali', zh: '同一客户同一金额开票两次', ta: 'ஒரே வாடிக்கையாளருக்கு ஒரே தொகை இருமுறை' },
  margin: { en: 'Margin below zero or above 80%', ms: 'Margin bawah sifar atau melebihi 80%', zh: '利润率为负或超过 80%', ta: 'இலாபம் பூஜ்யத்துக்குக் கீழ் அல்லது 80% மேல்' },
  discount: { en: 'Discount of 20% or more', ms: 'Diskaun 20% atau lebih', zh: '折扣 20% 或以上', ta: '20% அல்லது அதிக தள்ளுபடி' },
  fb: { en: 'Customer ratings after delivery', ms: 'Penilaian pelanggan selepas penghantaran', zh: '送货后客户评分', ta: 'டெலிவரிக்குப் பின் வாடிக்கையாளர் மதிப்பீடுகள்' },
} satisfies Record<string, Text>
const CATS = ['price', 'timing', 'competitor', 'product', 'relationship', 'no_reply', 'other'] as const
type Cat = (typeof CATS)[number] | 'none'

export function Table({ label, head, rows }: { label: string; head: string[]; rows: React.ReactNode[][] }) {
  return (
    <Capped rows={rows} step={25}>{rows => <div className="overflow-x-auto" role="region" aria-label={label} tabIndex={0}><table className="w-full text-sm tabular-nums" aria-label={label}>
      <thead><tr>{head.map(h => <th key={h} scope="col" className="p-1 text-left">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="p-1">{c}</td>)}</tr>)}</tbody>
    </table></div>}</Capped>
  )
}

function WonLost() {
  const s = useFetch<{ summary: { category: Cat; won: number; lost: number; won_value: string; lost_value: string }[]; quotes: { id: string; doc_no: string; customer: string | null; won: boolean; category: Cat | null }[] }>('/insights/outcomes')
  const toast = useToast()
  const set = (id: string, category: string) => void api('PUT', `/documents/${id}/outcome-reason`, { category }).then(s.reload).catch(e => toast.error(msg(e)))
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.wl)}>
      <h2 className="text-lg font-semibold">{t(S.wl)}</h2>
      <Async s={s} shape="table">{s.data && <>
        <Table label={t(S.wl)} head={[t(S.reason), t(S.won), t(S.lost)]} rows={s.data.summary.map(x => [t(S[x.category]), `${x.won} · ${rm(x.won_value)}`, `${x.lost} · ${rm(x.lost_value)}`])} />
        <Table label={t(S.quote)} head={[t(S.quote), t(S.who), t(S.won) + ' / ' + t(S.lost), t(S.reason)]} rows={s.data.quotes.map(q => [
          <a className="link" href={`#/doc/${q.id}`}>{q.doc_no}</a>, q.customer ?? '', q.won ? t(S.won) : t(S.lost),
          <select className="input" aria-label={`${t(S.reason)} ${q.doc_no}`} value={q.category ?? ''} onChange={e => set(q.id, e.target.value)}>
            <option value="" disabled>{t(S.none)}</option>{CATS.map(c => <option key={c} value={c}>{t(S[c])}</option>)}</select>])} />
      </>}</Async>
    </section>
  )
}

interface Cust { id: string; name: string; orders: number; value: string; last_on: string; days_between: number | null; days_since_last: number }
// A draft only: the owner edits it and sends it from their own phone. Nothing is sent by LARIS.
function WinBack({ c, biz }: { c: Cust; biz: string }) {
  const toast = useToast()
  const [text, setText] = useState<string | null>(null)
  const make = () => setText(t(S.winback).replace('{name}', c.name).replace('{biz}', biz).replace('{date}', c.last_on))
  if (text === null) return <button type="button" className="btn btn-sm" onClick={make}>{t(S.draft)}</button>
  return (
    <div className="grid gap-2" role="group" aria-label={t(S.draft)}>
      <p className="text-xs text-muted">{t(S.draftHint)}</p>
      <textarea className="input min-h-28" value={text} onChange={e => setText(e.target.value)} aria-label={t(S.draft)} />
      <div className="flex gap-2">
        <button type="button" className="btn btn-sm" onClick={() => { void navigator.clipboard?.writeText(text).then(() => toast(t(S.copied)), () => toast(text)) }}>{t(S.copy)}</button>
        <button type="button" className="btn btn-sm" onClick={() => setText(null)}>{t(S.close)}</button>
      </div>
    </div>
  )
}

function CustomerList({ title, path, winback }: { title: Text; path: string; winback?: boolean }) {
  const s = useFetch<Cust[]>(path)
  const me = useFetch<Me>(winback ? '/me' : null)
  const biz = me.data?.org.name ?? ''
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(title)}>
      <h2 className="text-lg font-semibold">{t(title)}</h2>
      <Async s={s} shape="table">{s.data && (s.data.length === 0 ? <p className="text-muted">{t(S.nobody)}</p> : <Table label={t(title)} head={winback ? [t(S.who), t(S.last), t(S.usual), t(S.draft)] : [t(S.who), t(S.last), t(S.usual)]}
        rows={s.data.map(c => [<a className="link" href={`#/contact/${c.id}`}>{c.name}</a>, c.last_on, c.days_between ?? '-', ...(winback ? [<WinBack c={c} biz={biz} />] : [])])} />)}</Async>
    </section>
  )
}

function Leads() {
  const s = useFetch<{ id: string; doc_no: string; customer: string | null; score: number; value: string }[]>('/insights/leads')
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.leads)}>
      <h2 className="text-lg font-semibold">{t(S.leads)}</h2>
      <p className="text-sm text-muted">{t(S.leadRule)}</p>
      <Async s={s} shape="table">{s.data && (s.data.length === 0 ? <p className="text-muted">{t(S.nobody)}</p> : <Table label={t(S.leads)} head={[t(S.quote), t(S.who), t(S.value), t(S.score)]}
        rows={s.data.map(q => [<a className="link" href={`#/doc/${q.id}`}>{q.doc_no}</a>, q.customer ?? '', rm(q.value), q.score])} />)}</Async>
    </section>
  )
}

interface Dup { name: string; total: string; n: number; nos: string }
interface OddLine { id: string; doc_no: string; description: string; discount_pct: string | null; margin_pct: string | null }
function Anomalies() {
  const s = useFetch<{ duplicate_supplier_bills: Dup[]; duplicate_invoices: Dup[]; odd_margins: OddLine[]; big_discounts: OddLine[] }>('/insights/anomalies')
  const dups = (title: Text, rows: Dup[]) => rows.length > 0 && <div><h3 className="font-semibold">{t(title)}</h3><ul className="text-sm">{rows.map((x, i) => <li key={i}>{x.name} · {rm(x.total)} × {x.n} ({x.nos})</li>)}</ul></div>
  const lines = (title: Text, rows: OddLine[], figure: (x: OddLine) => string | null) => rows.length > 0 && <div><h3 className="font-semibold">{t(title)}</h3><ul className="text-sm">{rows.map((x, i) => <li key={i}><a className="link" href={`#/doc/${x.id}`}>{x.doc_no}</a> · {x.description} · {figure(x)}%</li>)}</ul></div>
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.odd)}>
      <h2 className="text-lg font-semibold">{t(S.odd)}</h2>
      <Async s={s}>{s.data && (Object.values(s.data).every(a => a.length === 0) ? <p className="text-muted">{t(S.nobody)}</p> : <>
        {dups(S.dupBill, s.data.duplicate_supplier_bills)}{dups(S.dupInv, s.data.duplicate_invoices)}
        {lines(S.margin, s.data.odd_margins, x => x.margin_pct)}{lines(S.discount, s.data.big_discounts, x => x.discount_pct)}
      </>)}</Async>
    </section>
  )
}

function Ratings() {
  const s = useFetch<{ n: number; average: string | null; latest: { rating: number; comment: string | null; doc_no: string; job_id: string }[] }>('/feedback')
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.fb)}>
      <h2 className="text-lg font-semibold">{t(S.fb)}</h2>
      <Async s={s}>{s.data && (s.data.n === 0 ? <p className="text-muted">{t(S.nobody)}</p> : <>
        <p className="text-2xl font-semibold tabular-nums">{s.data.average}/5 <span className="text-sm text-muted">({s.data.n})</span></p>
        <ul className="grid gap-1 text-sm">{s.data.latest.map(x => <li key={x.doc_no}><a className="link" href={`#/deals/${x.job_id}`}>{x.doc_no}</a> · {x.rating}/5 {x.comment}</li>)}</ul>
      </>)}</Async>
    </section>
  )
}

function Health() {
  const s = useFetch<{ score: number | null; parts: Record<'collections' | 'on_time' | 'quotes_won' | 'sales_trend', number | null> }>('/insights/health')
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.health)}>
      <h2 className="text-lg font-semibold">{t(S.health)}</h2>
      <Async s={s}>{s.data && (s.data.score === null ? <p className="text-muted">{t(S.noData)}</p> : <>
        <p className="text-3xl font-semibold tabular-nums">{s.data.score}/100</p>
        <ul className="grid gap-1 text-sm">{(Object.keys(s.data.parts) as (keyof typeof s.data.parts)[]).map(k => <li key={k}>{t(S[k])}: {s.data!.parts[k] === null ? '-' : `${s.data!.parts[k]}%`}</li>)}</ul>
      </>)}</Async>
    </section>
  )
}

function Staff() {
  const s = useFetch<{ people: { id: string; name: string; done: number; done_with_due: number; on_time: number; open: number; overdue: number; enquiries_answered?: number; first_answer_minutes?: number | null; quotes_sent?: number; quotes_won?: number }[] }>('/insights/staff')
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.staff)}>
      <h2 className="text-lg font-semibold">{t(S.staff)}</h2>
      <Async s={s} shape="table">{s.data && <Table label={t(S.staff)} head={[t(S.person), t(S.done), t(S.onTime), t(S.open), t(S.overdue), t(S.answered), t(S.firstAnswer), t(S.quotesWon)]}
        rows={s.data.people.map(p => [p.name, p.done, p.done_with_due ? `${p.on_time}/${p.done_with_due}` : '-', p.open, p.overdue, p.enquiries_answered ?? 0,
          p.first_answer_minutes == null ? '-' : p.first_answer_minutes < 60 ? `${p.first_answer_minutes}m` : `${Math.floor(p.first_answer_minutes / 60)}h ${p.first_answer_minutes % 60}m`,
          p.quotes_sent ? `${p.quotes_won ?? 0}/${p.quotes_sent}` : '-'])} />}</Async>
    </section>
  )
}

export function InsightsView({ owner }: { owner: boolean }) {
  useLang()
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      {MOCK ? <><ValueCard /><p className="card text-muted">{t(S.demo)}</p></> : <>
        {can('view_business_report') && <ValueCard />}
        {can('view_business_report') && can('view_revenue') && <Health />}
        {can('manage_contacts') && <CustomerList title={S.repeat} path="/insights/repeat" />}
        {can('manage_contacts') && <CustomerList title={S.quiet} path="/insights/quiet" winback />}
        {can('view_costs') && <Anomalies />}
        {can('manage_followups') && <Leads />}
        {can('manage_followups') && <WonLost />}
        {can('manage_contacts') && <Waste owner={owner} />}
        {can('manage_contacts') && <Ratings />}
        {owner && <Staff />}
      </>}
    </>
  )
}
