import { Fragment, useEffect, useState } from 'react'
import { api, publicApi } from './api'
import { t, useLang } from './i18n'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { Footer } from './Overseas'

// "Find shipping" on an overseas order, and the company's private reply page (#/shipping/quote/<token>). LARIS asks companies for quotes, ranks them by fixed arithmetic
// (price, speed, reliability from recorded LARIS shipments) and records your choice. It does not book, pay or track, and no company can pay for a better rank.
const U = {
  title: { en: 'Find shipping', ms: 'Cari penghantaran', zh: '寻找货运', ta: 'கப்பல் தேடு' },
  ask: { en: 'Ask up to 5 companies for a quote', ms: 'Minta sebut harga daripada sehingga 5 syarikat', zh: '向最多 5 家公司询价', ta: '5 நிறுவனங்கள் வரை விலை கேளுங்கள்' },
  send: { en: 'Send quote requests', ms: 'Hantar permintaan sebut harga', zh: '发送询价', ta: 'விலை கோரிக்கை அனுப்பு' },
  how: { en: 'Lower price and shorter transit rank higher; a higher on-time share ranks higher. Ties go to the earliest quote. No company can pay for a better rank.', ms: 'Harga lebih rendah dan masa lebih singkat dinilai lebih tinggi; kadar tepat masa lebih tinggi dinilai lebih tinggi. Seri: sebut harga terawal. Tiada syarikat boleh membayar untuk kedudukan.', zh: '价格越低、运输越快排名越高；准时率越高排名越高。同分取最早报价。公司无法付费提升排名。', ta: 'குறைந்த விலை, குறைந்த நேரம், அதிக சரியான நேர விகிதம் முன்னிலை. சமமானால் முதல் விலை. பணம் கொடுத்து முன்னிலை பெற முடியாது.' },
  none: { en: 'No quotes yet. Companies reply through the private link we email them.', ms: 'Belum ada sebut harga.', zh: '暂无报价。', ta: 'இன்னும் விலைகள் இல்லை.' },
  noHist: { en: 'Not enough history', ms: 'Sejarah tidak mencukupi', zh: '历史记录不足', ta: 'போதிய வரலாறு இல்லை' },
  choose: { en: 'Choose this company', ms: 'Pilih syarikat ini', zh: '选择该公司', ta: 'இந்த நிறுவனத்தைத் தேர்வு' },
  chosen: { en: 'Chosen. Contact them directly to book: LARIS does not book, pay for or track shipments.', ms: 'Dipilih. Hubungi terus untuk menempah: LARIS tidak menempah, membayar atau menjejak penghantaran.', zh: '已选择。请直接联系对方订舱：LARIS 不订舱、不付款、不追踪。', ta: 'தேர்ந்தெடுக்கப்பட்டது. நேரடியாகத் தொடர்பு கொள்ளுங்கள்.' },
  why: { en: 'Why this rank', ms: 'Sebab kedudukan ini', zh: '排名原因', ta: 'ஏன் இந்த நிலை' },
  allin: { en: 'All-in to your door (estimate)', ms: 'Jumlah sampai pintu anda (anggaran)', zh: '送到门口总成本（估算）', ta: 'வாசல் வரை மொத்தம் (மதிப்பீடு)' },
  rate: { en: 'Exchange rate for', ms: 'Kadar tukaran untuk', zh: '汇率：', ta: 'மாற்று விகிதம்:' },
  price: { en: 'Price', ms: 'Harga', zh: '价格', ta: 'விலை' }, speed: { en: 'Speed', ms: 'Kelajuan', zh: '速度', ta: 'வேகம்' }, rel: { en: 'Reliability', ms: 'Kebolehpercayaan', zh: '可靠性', ta: 'நம்பகத்தன்மை' },
}
type Co = { id: string; name: string; services: string[]; contact_email: string | null }
interface Why { part: string; value: string; scaled: string; weight: string; share: string }
interface Quote { id: string; company: string; price: string; currency: string; price_base: string | null; fx: { rate: string; on: string; source: string } | null; inclusions: string | null; transit_days: number | null; valid_until: string; notes: string | null
  expired: boolean; reliability: string | null; reliability_note: string | null; rank: number | null; score: string | null; why: Why[]; flags: string[]; all_in: { landed: Record<string, string> | null; missing: string[] } | null }
interface Rec { base: string; notes: string[]; quotes: Quote[]; chosen: string | null; how: string; footer: string }
interface Req { id: string; origin: string; destination: string; service: string; fx: Record<string, unknown>; targets: { id: string; company_name: string; quoted: boolean }[] }

function Recommendation({ rid }: { rid: string }) {
  useLang()
  const toast = useToast()
  const [w, setW] = useState({ price: 50, speed: 30, reliability: 20 })
  const [fx, setFx] = useState({ currency: 'CNY', rate: '', on: '', source: '' })
  const rec = useFetch<Rec>(`/shipping-requests/${rid}/recommendation?price=${w.price}&speed=${w.speed}&reliability=${w.reliability}`)
  const [done, setDone] = useState<string | null>(null)
  const d = rec.data
  if (!d) return rec.error ? <p role="alert" className="text-sm">{rec.error}</p> : null
  const need = d.quotes.some(q => q.flags.some(f => f.startsWith('no exchange rate')))
  const saveFx = async () => { try { await api('PUT', `/shipping-requests/${rid}/fx`, fx); rec.reload() } catch (e) { toast.error(msg(e)) } }
  const pick = async (id: string) => { try { const r = await api<{ contact: Record<string, string | null> }>('POST', `/shipping-requests/${rid}/choose`, { quote_id: id }); setDone([t(U.chosen), ...Object.values(r.contact).filter(Boolean)].join(' · ')); rec.reload() } catch (e) { toast.error(msg(e)) } }
  return (
    <div className="grid gap-2">
      <p className="text-sm text-muted">{t(U.how)}</p>
      <div className="flex flex-wrap gap-3 text-sm">{(['price', 'speed', 'reliability'] as const).map(k => <label key={k} className="grid gap-1"><span>{t(k === 'price' ? U.price : k === 'speed' ? U.speed : U.rel)} %</span>
        <input className="input w-24" type="number" min={0} max={100} value={w[k]} onChange={e => setW(x => ({ ...x, [k]: Number(e.target.value) }))} /></label>)}</div>
      {d.notes.map(n => <p key={n} role="note" className="text-sm">{n}</p>)}
      {need && <div className="flex flex-wrap items-end gap-2 text-sm"><span>{t(U.rate)}</span>
        <input className="input w-20" aria-label="currency" maxLength={3} value={fx.currency} onChange={e => setFx(x => ({ ...x, currency: e.target.value.toUpperCase() }))} />
        <input className="input w-28" aria-label="MYR per 1" type="number" value={fx.rate} onChange={e => setFx(x => ({ ...x, rate: e.target.value }))} />
        <input className="input" aria-label="date" type="date" value={fx.on} onChange={e => setFx(x => ({ ...x, on: e.target.value }))} />
        <input className="input" aria-label="source" value={fx.source} onChange={e => setFx(x => ({ ...x, source: e.target.value }))} /><button className="btn" onClick={() => void saveFx()}>OK</button></div>}
      {d.quotes.length === 0 ? <p>{t(U.none)}</p> : (
        <table className="w-full text-left text-sm"><thead><tr><th>#</th><th>{t(U.title)}</th><th>{t(U.price)}</th><th>{d.base}</th><th>{t(U.speed)}</th><th>{t(U.rel)}</th><th /></tr></thead>
          <tbody>{d.quotes.map(q => (
            <tr key={q.id} className="align-top"><td>{q.rank ?? '–'}</td><td>{q.company}{q.flags.map(f => <div key={f} className="text-xs text-muted">{f}</div>)}</td><td>{q.price} {q.currency}</td><td>{q.price_base ?? '–'}</td>
              <td>{q.transit_days ?? '–'}</td><td>{q.reliability ? `${q.reliability}%` : t(U.noHist)}</td>
              <td><details><summary>{t(U.why)}</summary><ul>{q.why.map(p => <li key={p.part}>{p.part}: {p.value} → {p.scaled} × {p.share}</li>)}</ul>{q.all_in?.landed && <p>{t(U.allin)}: {q.all_in.landed.landed} {d.base}</p>}</details>
                {!d.chosen && !q.expired && <button className="btn" onClick={() => void pick(q.id)}>{t(U.choose)}</button>}</td></tr>))}</tbody></table>)}
      {done && <p role="status">{done}</p>}
      {(d.chosen || done) && <Outcome rid={rid} />}
      <p className="text-xs text-muted">{d.footer}</p>
    </div>
  )
}

function Outcome({ rid }: { rid: string }) {
  const toast = useToast()
  const o = useFetch<{ shipment: { delivered_on: string | null; total_paid: string | null; paid_currency: string | null; problems: string[]; excluded: boolean }; review: { rating: number | null; body: string | null; hidden: boolean } | null }>(`/shipping-requests/${rid}/outcome`)
  const [f, setF] = useState({ ship_on: '', delivered_on: '', total_paid: '', currency: 'MYR', rating: '', review: '' })
  const [problems, setProblems] = useState<string[]>([])
  if (!o.data) return null
  const s = o.data.shipment
  if (s.delivered_on) return <p className="text-sm">Recorded: delivered {s.delivered_on}, paid {s.total_paid} {s.paid_currency}{s.problems.length ? `, problems: ${s.problems.join(', ')}` : ''}.{s.excluded ? ' Not counted in public figures: same email domain as the company.' : ''}</p>
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const save = async () => { try { await api('PUT', `/shipping-requests/${rid}/outcome`, { ...f, rating: f.rating ? Number(f.rating) : null, review: f.review || null, problems }); o.reload() } catch (e) { toast.error(msg(e)) } }
  return (
    <form className="grid gap-2 text-sm" onSubmit={e => { e.preventDefault(); void save() }}>
      <h4 className="font-semibold">How did it go? (recorded once; it cannot be edited)</h4>
      {(['ship_on', 'delivered_on', 'total_paid', 'currency', 'rating', 'review'] as const).map(k => <label key={k} className="grid gap-1"><span>{k}{k === 'rating' ? ' (1-5, optional)' : k === 'review' ? ' (optional; no links, contact details or names of people)' : ''}</span><input className="input" required={k !== 'rating' && k !== 'review'} type={k.endsWith('_on') ? 'date' : 'text'} value={f[k]} onChange={set(k)} /></label>)}
      <fieldset className="flex flex-wrap gap-3"><legend>Problems</legend>{['late', 'damaged', 'extra_charges', 'paperwork', 'communication', 'other'].map(p => <label key={p} className="flex min-h-11 items-center gap-2"><input type="checkbox" className="size-5 accent-(--accent)" checked={problems.includes(p)} onChange={e => setProblems(x => e.target.checked ? [...x, p] : x.filter(y => y !== p))} />{p}</label>)}</fieldset>
      <button className="btn btn-primary justify-self-start">Save outcome</button>
    </form>
  )
}

export function FindShipping({ po }: { po: string }) {
  useLang()
  const toast = useToast()
  const reqs = useFetch<{ requests: Req[] }>(`/chain/${po}/shipping-requests`)
  const dir = useFetch<{ companies: Co[] }>('/shipping/directory')
  const [pick, setPick] = useState<string[]>([])
  const [f, setF] = useState({ service: 'sea_lcl', origin: '', destination: 'Pasir Gudang', weight_kg: '', cbm: '', packages: '1', goods_description: '', ready_on: '', hs_code: '', dangerous_goods: false, needs_clearance: false })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const submit = async () => {
    try { await api('POST', `/chain/${po}/shipping-requests`, { ...f, packages: Number(f.packages), hs_code: f.hs_code || null, company_ids: pick }); setPick([]); reqs.reload() } catch (e) { toast.error(msg(e)) }
  }
  if (!reqs.data) return null
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(U.title)}>
      <h2 className="text-lg font-semibold">{t(U.title)}</h2>
      {reqs.data.requests.map(r => <div key={r.id} className="grid gap-1"><h3 className="font-semibold">{r.origin} → {r.destination} · {r.targets.map(x => `${x.company_name}${x.quoted ? ' ✓' : ''}`).join(', ')}</h3><Recommendation rid={r.id} /></div>)}
      <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void submit() }}>
        <h3 className="font-semibold">{t(U.ask)}</h3>
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="grid gap-1 text-sm"><span>Service</span><select className="input" value={f.service} onChange={set('service')}>{['sea_fcl', 'sea_lcl', 'air', 'courier', 'road_sg_jb', 'rail'].map(s => <option key={s} value={s}>{s}</option>)}</select></label>
          {(['origin', 'destination', 'weight_kg', 'cbm', 'packages', 'goods_description', 'ready_on', 'hs_code'] as const).map(k => <label key={k} className="grid gap-1 text-sm"><span>{k}</span><input className="input" required={k !== 'hs_code'} type={k === 'ready_on' ? 'date' : 'text'} value={f[k]} onChange={set(k)} /></label>)}
        </div>
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={f.dangerous_goods} onChange={e => setF(x => ({ ...x, dangerous_goods: e.target.checked }))} />dangerous goods</label>
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={f.needs_clearance} onChange={e => setF(x => ({ ...x, needs_clearance: e.target.checked }))} />need customs clearance help</label>
        <fieldset className="flex flex-wrap gap-3 text-sm"><legend>{t(U.ask)}</legend>{(dir.data?.companies ?? []).filter(c => c.contact_email && c.services.includes(f.service)).map(c => <label key={c.id} className="flex min-h-11 items-center gap-2">
          <input type="checkbox" className="size-5 accent-(--accent)" checked={pick.includes(c.id)} disabled={!pick.includes(c.id) && pick.length >= 5} onChange={e => setPick(x => e.target.checked ? [...x, c.id] : x.filter(y => y !== c.id))} />{c.name}</label>)}</fieldset>
        <button className="btn btn-primary justify-self-start" disabled={pick.length === 0}>{t(U.send)}</button>
      </form>
      <Footer />
    </section>
  )
}

// The company's page: no account. It sees the shipment only, never the business.
export function ShippingQuotePage({ token }: { token: string }) {
  useLang()
  const [v, setV] = useState<{ company: string; request: Record<string, string | number | boolean | null>; answered: boolean; closed: boolean } | null>(null)
  const [f, setF] = useState({ price: '', currency: 'MYR', transit_days: '', valid_until: '', inclusions: '', notes: '' })
  const [state, setState] = useState('loading')
  useEffect(() => { publicApi<NonNullable<typeof v>>('GET', `/public/shipping/quote/${token}`).then(x => { setV(x); setState(x.answered ? 'sent' : x.closed ? 'closed' : 'idle') }, () => setState('invalid')) }, [token])
  const send = async () => { try { await publicApi('POST', `/public/shipping/quote/${token}`, { ...f, transit_days: f.transit_days ? Number(f.transit_days) : null, inclusions: f.inclusions || null, notes: f.notes || null }); setState('sent') } catch (e) { setState(msg(e)) } }
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  if (state === 'invalid') return <main data-plain id="main" className="mx-auto max-w-xl p-4"><p role="alert">This link is not valid or has expired.</p></main>
  if (state === 'sent') return <main data-plain id="main" className="mx-auto max-w-xl p-4"><p role="status">Your quote was sent. If the business chooses you it will contact you directly.</p></main>
  if (state === 'closed') return <main data-plain id="main" className="mx-auto max-w-xl p-4"><p>This request is closed.</p></main>
  return (
    <main data-plain id="main" className="mx-auto grid max-w-xl gap-3 p-4">
      <h1 className="text-xl font-semibold">Quote request{v ? ` · ${v.company}` : ''}</h1>
      {v && <dl className="grid grid-cols-2 gap-1 text-sm">{Object.entries(v.request).filter(([k, x]) => x != null && k !== 'chosen_at').map(([k, x]) => <Fragment key={k}><dt className="text-muted">{k}</dt><dd>{String(x)}</dd></Fragment>)}</dl>}
      <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void send() }}>
        {(['price', 'currency', 'transit_days', 'valid_until', 'inclusions', 'notes'] as const).map(k => <label key={k} className="grid gap-1 text-sm"><span>{k}</span><input className="input" required={k === 'price' || k === 'currency' || k === 'valid_until'} type={k === 'valid_until' ? 'date' : 'text'} value={f[k]} onChange={set(k)} /></label>)}
        <button className="btn btn-primary justify-self-start">Send quote</button>
        {state !== 'idle' && state !== 'loading' && <p role="alert" className="text-sm">{state}</p>}
      </form>
      <p className="text-xs text-muted">LARIS is a guidance and connection platform. It is not a freight forwarder, does not book shipments and does not pay you. One quote per link.</p>
    </main>
  )
}

// The company's one public reply to a review: no account; sees the rating and text only.
export function ShippingReplyPage({ token }: { token: string }) {
  useLang()
  const [v, setV] = useState<{ company: string; rating: number | null; text: string | null; answered: boolean } | null>(null)
  const [text, setText] = useState('')
  const [state, setState] = useState('loading')
  useEffect(() => { publicApi<NonNullable<typeof v>>('GET', `/public/shipping/reply/${token}`).then(x => { setV(x); setState(x.answered ? 'sent' : 'idle') }, () => setState('invalid')) }, [token])
  const send = async () => { try { await publicApi('POST', `/public/shipping/reply/${token}`, { text }); setState('sent') } catch (e) { setState(msg(e)) } }
  if (state === 'invalid') return <main data-plain id="main" className="mx-auto max-w-xl p-4"><p role="alert">This link is not valid or has expired.</p></main>
  if (state === 'sent') return <main data-plain id="main" className="mx-auto max-w-xl p-4"><p role="status">Thank you. The reply is public and cannot be changed.</p></main>
  return (
    <main data-plain id="main" className="mx-auto grid max-w-xl gap-3 p-4">
      <h1 className="text-xl font-semibold">Feedback{v ? ` · ${v.company}` : ''}</h1>
      {v && <p>{v.rating ? `${v.rating}/5 · ` : ''}{v.text}</p>}
      <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void send() }}>
        <label className="grid gap-1 text-sm"><span>Your public reply (one only; no links, contact details or names of people)</span><textarea className="input" required maxLength={300} value={text} onChange={e => setText(e.target.value)} /></label>
        <button className="btn btn-primary justify-self-start">Post reply</button>
        {state !== 'idle' && state !== 'loading' && <p role="alert" className="text-sm">{state}</p>}
      </form>
    </main>
  )
}
