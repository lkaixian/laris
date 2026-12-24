import { useEffect, useState } from 'react'
import { api } from './api'
import { PageSetup, rm, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { Icon } from './icons'
import { t, useLang } from './i18n'

// The supplier side of an order: what has arrived, what is left after paying the supplier, and (when there is a customer order to buy for)
// supplier quotes side by side. The comparison and margin are rules in src/buyside.py; nothing is ordered until the owner approves.
interface Doc { id: string; kind: string; doc_no: string; status: string; total: string; supplier_confirmed_at?: string | null; supplier_date?: string | null; lines: { description: string; qty: string; uom: string; unit_price: string }[] }
interface Cmp { quotes: { supplier: string; total: string; lead_days: number; on_time_pct: number; rank: number; best: boolean; why: string }[] }
interface Mg { sell: string; cost: string; profit: string; margin_pct: string; target_pct: string; state: 'ok' | 'below_target' | 'loss' }
interface Supplier { id: string; name: string }
interface Q { supplier: string; total: string; lead_days: string; on_time_pct: string }

const B = {
  days: { en: 'days', ms: 'hari', zh: '天', ta: 'நாட்கள்' },
  profit: { en: 'Deal profit', ms: 'Untung urusan', zh: '交易利润', ta: 'ஒப்பந்த இலாபம்' },
  sell: { en: 'Customer price', ms: 'Harga pelanggan', zh: '客户价格', ta: 'வாடிக்கையாளர் விலை' },
  cost: { en: 'Supplier cost', ms: 'Kos pembekal', zh: '供应商成本', ta: 'விநியோகஸ்தர் செலவு' },
  margin: { en: 'Margin', ms: 'Margin', zh: '利润率', ta: 'இலாப விகிதம்' },
  ok: { en: 'Healthy margin', ms: 'Margin sihat', zh: '利润健康', ta: 'ஆரோக்கியமான இலாபம்' },
  below: { en: 'Below your target', ms: 'Di bawah sasaran anda', zh: '低于目标', ta: 'இலக்குக்குக் கீழே' },
  loss: { en: 'Selling at a loss', ms: 'Dijual rugi', zh: '亏本', ta: 'நஷ்டத்தில் விற்பனை' },
  cmpH: { en: 'Compare supplier quotes', ms: 'Bandingkan sebut harga pembekal', zh: '比较供应商报价', ta: 'விநியோகஸ்தர் விலைப்புள்ளிகளை ஒப்பிடு' },
  cmpHint: { en: 'Type what 2 to 4 suppliers quoted. LARIS ranks by price, then speed, and says why. You choose.', ms: 'Taip sebut harga 2 hingga 4 pembekal. LARIS susun ikut harga, kemudian kelajuan, dan beritahu sebabnya. Anda yang pilih.', zh: '输入 2 至 4 家供应商的报价。LARIS 按价格再按速度排序并说明原因，由您决定。', ta: '2 முதல் 4 விநியோகஸ்தர்கள் கொடுத்த விலையை உள்ளிடுங்கள். LARIS விலை, பின்னர் வேகம் அடிப்படையில் வரிசைப்படுத்தி காரணம் சொல்லும். தேர்வு உங்களுடையது.' },
  sup: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'விநியோகஸ்தர்' },
  total: { en: 'Quoted total (RM)', ms: 'Jumlah sebut harga (RM)', zh: '报价总额（RM）', ta: 'விலைப்புள்ளி மொத்தம் (RM)' },
  lead: { en: 'Days to deliver', ms: 'Hari penghantaran', zh: '交货天数', ta: 'வழங்கும் நாட்கள்' },
  ontime: { en: 'On time %, if known', ms: 'Tepat masa %, jika tahu', zh: '准时率 %（如知道）', ta: 'நேரத்தில் %, தெரிந்தால்' },
  add: { en: 'Add supplier', ms: 'Tambah pembekal', zh: '添加供应商', ta: 'விநியோகஸ்தரைச் சேர்' },
  cmp: { en: 'Compare', ms: 'Bandingkan', zh: '比较', ta: 'ஒப்பிடு' },
  best: { en: 'Best', ms: 'Terbaik', zh: '最佳', ta: 'சிறந்தது' },
  order: { en: 'Draft purchase order from the best quote', ms: 'Draf pesanan belian daripada sebut harga terbaik', zh: '按最佳报价起草采购订单', ta: 'சிறந்த விலைப்புள்ளியிலிருந்து கொள்முதல் ஆணை வரைவு' },
  orderHint: { en: 'Made as a draft. The owner approves it before it is sent to the supplier.', ms: 'Dibuat sebagai draf. Pemilik meluluskannya sebelum dihantar kepada pembekal.', zh: '以草稿形式生成，由业主批准后才会发给供应商。', ta: 'வரைவாக உருவாக்கப்படும். விநியோகஸ்தருக்கு அனுப்பும் முன் உரிமையாளர் அனுமதிக்க வேண்டும்.' },
  pickSup: { en: 'Which supplier record is this for?', ms: 'Rekod pembekal yang mana?', zh: '属于哪位供应商记录？', ta: 'எந்த விநியோகஸ்தர் பதிவு?' },
  noSup: { en: 'Add the supplier under Address book first.', ms: 'Tambah pembekal di Kenalan dahulu.', zh: '请先在联系人中添加供应商。', ta: 'முதலில் தொடர்புகளில் விநியோகஸ்தரைச் சேர்.' },
  made: { en: 'Draft purchase order made', ms: 'Draf pesanan belian dibuat', zh: '已生成采购订单草稿', ta: 'கொள்முதல் ஆணை வரைவு உருவாக்கப்பட்டது' },
  arrH: { en: 'Goods arrived?', ms: 'Barang sudah sampai?', zh: '货到了吗？', ta: 'பொருட்கள் வந்துவிட்டனவா?' },
  arrHint: { en: 'Type what came in. A part delivery is fine: the rest stays on the list until it arrives.', ms: 'Taip apa yang sampai. Penghantaran separa tidak mengapa: baki kekal dalam senarai sehingga tiba.', zh: '填写到货数量。分批到货也可以，其余的会留在清单上直到到齐。', ta: 'வந்ததை எழுதுங்கள். பகுதி டெலிவரி சரி; மீதம் வரும் வரை பட்டியலில் இருக்கும்.' },
  arrBad: { en: 'Damaged', ms: 'Rosak', zh: '损坏', ta: 'சேதம்' },
  arrQty: { en: 'Arrived', ms: 'Sampai', zh: '到货', ta: 'வந்தது' },
  arrNote: { en: 'Note (optional), e.g. 1 spool damaged', ms: 'Nota (pilihan), cth. 1 gelendong rosak', zh: '备注（可选），例如：1 卷损坏', ta: 'குறிப்பு (விருப்பம்), எ.கா. 1 ஸ்பூல் சேதம்' },
  arrGo: { en: 'Record goods received', ms: 'Rekod barang diterima', zh: '记录收货', ta: 'பெற்ற பொருட்களைப் பதிவு செய்' },
  arrDone: { en: 'Goods received recorded', ms: 'Penerimaan barang direkodkan', zh: '收货已记录', ta: 'பெற்ற பொருட்கள் பதிவு செய்யப்பட்டன' },
  arrAll: { en: 'Everything on this purchase order has arrived.', ms: 'Semua dalam pesanan belian ini telah sampai.', zh: '这张采购订单的货已全部到齐。', ta: 'இந்தக் கொள்முதல் ஆணையின் அனைத்தும் வந்துவிட்டன.' },
  supOk: { en: 'Supplier confirmed', ms: 'Disahkan pembekal', zh: '供应商已确认', ta: 'சப்ளையர் உறுதிசெய்தார்' },
  arrLeft: { en: 'still to come', ms: 'belum sampai', zh: '未到', ta: 'வர வேண்டியது' },
  needOwner: { en: 'Only the owner can approve a purchase order.', ms: 'Hanya pemilik boleh meluluskan pesanan belian.', zh: '只有业主可以批准采购订单。', ta: 'கொள்முதல் ஆணையை உரிமையாளர் மட்டுமே அனுமதிக்கலாம்.' },
}
const blank = (): Q => ({ supplier: '', total: '', lead_days: '', on_time_pct: '' })
const sum = (d: Doc) => Number(d.total)
const ring = (pct: number) => { const r = 40, c = 2 * Math.PI * r; return { c, off: c * (1 - Math.max(0, Math.min(1, pct / 50))) } }

interface Row { no: number; description: string; uom: string; ordered: string; received: string; left: string }

// Goods arrived against a sent supplier PO: one box per line, pre-filled with what is still to come. POST /api/chain/{id}/receive (src/api/deals.py).
function Receive({ po, onChanged }: { po: Doc; onChanged: () => void }) {
  const d = useFetch<{ receiving: Row[] | null }>(`/chain/${po.id}`)
  const toast = useToast()
  const [qty, setQty] = useState<Record<number, string>>({})
  const [note, setNote] = useState('')
  const [bad, setBad] = useState<Record<number, string>>({})
  const [busy, setBusy] = useState(false)
  const rows = d.data?.receiving ?? []
  const open = rows.filter(r => Number(r.left) > 0)
  const go = async () => {
    const lines = open.map(r => ({ no: r.no, qty: qty[r.no] ?? r.left, defective: bad[r.no] || 0 })).filter(x => Number(x.qty) > 0)
    setBusy(true)
    try { await api('POST', `/chain/${po.id}/receive`, { lines, note: note.trim() || undefined }); toast(t(B.arrDone)); setQty({}); setBad({}); setNote(''); d.reload(); onChanged() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  if (!d.data) return null
  return (
    <form className="card grid gap-3" aria-label={t(B.arrH)} onSubmit={e => { e.preventDefault(); void go() }}>
      <div><h2 className="text-lg font-semibold">{t(B.arrH)} <span className="text-sm font-normal text-muted">{po.doc_no}</span>{po.supplier_confirmed_at && <span className="badge">{t(B.supOk)} {po.supplier_date}</span>}</h2>{open.length ? <p className="text-sm text-muted">{t(B.arrHint)}</p> : <p className="text-sm">{t(B.arrAll)}</p>}</div>
      {open.map(r => (
        <label key={r.no} className="grid gap-1 text-sm sm:grid-cols-[1fr_8rem_6rem] sm:items-center"><span>{r.description} <span className="text-muted">({r.received}/{r.ordered} {r.uom}; {r.left} {t(B.arrLeft)})</span></span>
          <input className="input" inputMode="decimal" aria-label={`${t(B.arrQty)}: ${r.description}`} value={qty[r.no] ?? r.left} onChange={e => setQty(q => ({ ...q, [r.no]: e.target.value }))} />
          <input className="input" inputMode="decimal" placeholder={t(B.arrBad)} aria-label={`${t(B.arrBad)}: ${r.description}`} value={bad[r.no] ?? ''} onChange={e => setBad(q => ({ ...q, [r.no]: e.target.value }))} /></label>))}
      {open.length > 0 && <>
        <label className="grid gap-1 text-sm"><span>{t(B.arrNote)}</span><input className="input" maxLength={2000} value={note} onChange={e => setNote(e.target.value)} /></label>
        <div><button className="btn btn-primary" disabled={busy}>{t(B.arrGo)}</button></div></>}
    </form>
  )
}

export function BuyLane({ trail, owner, onChanged }: { trail: Doc[]; owner: boolean; onChanged: () => void }) {
  useLang()
  const toast = useToast()
  const [qs, setQs] = useState<Q[]>([blank(), blank()])
  const [res, setRes] = useState<Cmp>()
  const [mg, setMg] = useState<Mg>()
  const [busy, setBusy] = useState(false)
  const [sup, setSup] = useState('')
  const suppliers = useFetch<Supplier[]>('/contacts?role=supplier')
  const order = trail.find(d => d.kind === 'so') ?? trail.find(d => d.kind === 'cpo')
  const spos = trail.filter(d => d.kind === 'spo' && d.status !== 'cancelled')
  const sell = order ? sum(order) : 0
  const cost = spos.reduce((a, d) => a + sum(d), 0)
  useEffect(() => {
    if (!order || !spos.length) { setMg(undefined); return }
    let live = true
    api<Mg>('POST', '/chain/buy/margin', { sell_total: sell, cost_total: cost, target_pct: 20 }).then(r => { if (live) setMg(r) }).catch(() => { if (live) setMg(undefined) })
    return () => { live = false }
  }, [order?.id, sell, cost, spos.length]) // eslint-disable-line react-hooks/exhaustive-deps
  const upd = (i: number, k: keyof Q, v: string) => setQs(a => a.map((q, j) => (j === i ? { ...q, [k]: v } : q)))
  const ready = qs.filter(q => q.supplier.trim() && Number(q.total) > 0 && q.lead_days.trim())
  const compare = async () => {
    setBusy(true)
    try {
      setRes(await api<Cmp>('POST', '/chain/buy/compare', { quotes: ready.map(q => ({ supplier: q.supplier, total: q.total, lead_days: Number(q.lead_days) || 0, on_time_pct: Number(q.on_time_pct) || 0 })) }))
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const best = res?.quotes[0]
  const draft = async () => {
    if (!order || !best || !sup) return
    setBusy(true)
    try {
      // Same lines as the customer order, priced so they add up to the chosen quote (share of the quote = share of the customer price).
      const total = Number(best.total), base = sum(order) || 1
      const lines = order.lines.map(l => ({ description: l.description, qty: l.qty, uom: l.uom, unit_price: ((Number(l.qty) * Number(l.unit_price) / base) * total / (Number(l.qty) || 1)).toFixed(4) }))
      await api('POST', '/chain', { kind: 'spo', customer_id: sup, lines, serves: order.id, note: `From supplier quote comparison: ${best.supplier}` })
      toast(t(B.made)); onChanged()
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const rg = ring(Number(mg?.margin_pct ?? 0))
  const mgLabel = mg ? t(mg.state === 'ok' ? B.ok : mg.state === 'below_target' ? B.below : B.loss) : ''
  const coming = spos.filter(d => d.status === 'sent' || d.status === 'partially_received')
  if (!order && !coming.length) return null
  return (
    <div className="mb-4 grid gap-4" data-guide="buy-lane">
      {coming.map(d => <Receive key={`${d.id}-${d.status}`} po={d} onChanged={onChanged} />)}
      {mg && <section className="card flex flex-wrap items-center gap-4" aria-label={t(B.profit)} aria-live="polite">
        <svg viewBox="0 0 100 100" className="size-24" role="img" aria-label={`${t(B.profit)}: ${mg.margin_pct}% ${mgLabel}`}>
          <circle cx="50" cy="50" r="40" fill="none" stroke="var(--hairline)" strokeWidth="9" />
          <circle cx="50" cy="50" r="40" fill="none" stroke={mg.state === 'loss' ? 'var(--warn)' : mg.state === 'below_target' ? 'var(--amber)' : 'var(--accent)'} strokeWidth="9" strokeLinecap="round"
            strokeDasharray={rg.c} strokeDashoffset={rg.off} transform="rotate(-90 50 50)" style={{ transition: 'stroke-dashoffset var(--dur-slow) var(--ease-out)' }} />
          <text x="50" y="48" textAnchor="middle" className="fill-ink" style={{ font: '700 17px var(--font-sans, sans-serif)' }}>{mg.margin_pct}%</text>
          <text x="50" y="64" textAnchor="middle" className="fill-muted" style={{ font: '500 9px var(--font-sans, sans-serif)' }}>{t(B.margin)}</text>
        </svg>
        <div className="grid gap-0.5 text-sm">
          <h2 className="text-md font-semibold">{t(B.profit)}</h2>
          <span className="tabular-nums">{t(B.sell)} {rm(mg.sell)}</span><span className="tabular-nums">{t(B.cost)} {rm(mg.cost)}</span>
          <span className="flex items-center gap-1 font-semibold"><Icon name={mg.state === 'ok' ? 'check' : 'alerts'} className="size-4" />{mgLabel}: {rm(mg.profit)}</span>
        </div>
      </section>}
      {order && <PageSetup title={t(B.cmpH)} hint={t(B.cmpHint)} icon="contacts">
        <div className="grid gap-2">
          {qs.map((q, i) => (
            <fieldset key={i} className="grid grid-cols-2 gap-2 sm:grid-cols-[1.4fr_1fr_0.8fr_0.8fr]"><legend className="sr-only">{t(B.sup)} {i + 1}</legend>
              <label className="col-span-2 grid gap-1 text-sm sm:col-span-1"><span className="text-muted">{t(B.sup)}</span><input className="input" list="buy-suppliers" maxLength={80} value={q.supplier} onChange={e => upd(i, 'supplier', e.target.value)} /></label>
              <label className="grid gap-1 text-sm"><span className="text-muted">{t(B.total)}</span><input className="input" inputMode="decimal" value={q.total} onChange={e => upd(i, 'total', e.target.value)} /></label>
              <label className="grid gap-1 text-sm"><span className="text-muted">{t(B.lead)}</span><input className="input" inputMode="numeric" value={q.lead_days} onChange={e => upd(i, 'lead_days', e.target.value)} /></label>
              <label className="grid gap-1 text-sm"><span className="text-muted">{t(B.ontime)}</span><input className="input" inputMode="numeric" value={q.on_time_pct} onChange={e => upd(i, 'on_time_pct', e.target.value)} /></label>
            </fieldset>))}
          <datalist id="buy-suppliers">{(suppliers.data ?? []).map(x => <option key={x.id} value={x.name} />)}</datalist>
        </div>
        <div className="flex flex-wrap gap-2">
          {qs.length < 4 && <button type="button" className="btn" onClick={() => setQs(a => [...a, blank()])}>{t(B.add)}</button>}
          <button type="button" className="btn btn-primary" disabled={busy || ready.length < 2} onClick={() => void compare()}>{t(B.cmp)}</button>
        </div>
        {res && best && (
          <div className="grid gap-2" role="region" aria-live="polite" aria-label={t(B.cmpH)}>
            <ul className="grid gap-2">{res.quotes.map(r => { const dp = Number(r.total) - Number(best.total), dd = r.lead_days - best.lead_days; return (
              <li key={r.supplier} className={`flex flex-wrap items-center justify-between gap-2 rounded-ui border px-3 py-2 text-sm ${r.best ? 'border-accent bg-tint' : 'border-hairline'}`}>
                <span className="flex flex-wrap items-center gap-2"><b>{r.rank}. {r.supplier}</b>{r.best && <span className="chip chip-accepted">{t(B.best)}</span>}</span>
                <span className="tabular-nums">{rm(r.total)}{dp > 0 && ` (+${rm(dp.toFixed(2))})`} &middot; {r.lead_days} {t(B.days)}{dd !== 0 && ` (${dd > 0 ? '+' : ''}${dd})`}{r.on_time_pct > 0 && ` · ${t(B.ontime)} ${r.on_time_pct}`}</span></li>) })}</ul>
            <div className="grid gap-2 sm:grid-cols-[1fr_auto] sm:items-end">
              <label className="grid gap-1 text-sm"><span>{t(B.pickSup)}</span>
                <select className="input" value={sup} onChange={e => setSup(e.target.value)}><option value="">-</option>{(suppliers.data ?? []).map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
              <button type="button" className="btn btn-primary" disabled={busy || !sup} onClick={() => void draft()}>{t(B.order)}</button>
              <p className="text-xs text-muted sm:col-span-2">{(suppliers.data ?? []).length === 0 ? t(B.noSup) : t(B.orderHint)}{!owner && ` ${t(B.needOwner)}`}</p>
            </div>
          </div>)}
      </PageSetup>}
    </div>
  )
}
