import { useEffect, useState } from 'react'
import { api } from './api'
import { OrderPage } from './Order'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'
import { Async, PageHeader, Status, msg, rm, stageLabel, useFetch } from './ui'
import { Icon } from './icons'
import { DataTable } from './kit'

import { useToast } from './Toast'
import { BuyLane } from './BuyLane'
import { PoTerms } from './Overseas'
import { ImportGuide } from './ImportGuide'
import { FindShipping } from './ShippingQuotes'
import { useFlags } from './flags'
import { docName, say, useSector } from './sectorPacks'
import type { DocKind, SectorPack } from './sectorPacks'

// Screen-reader names only.
const A = {
  newDoc: { en: 'New document', ms: 'Dokumen baharu', zh: '新单据', ta: 'புதிய ஆவணம்' },
  line: { en: 'Line', ms: 'Baris', zh: '行', ta: 'வரி' }, desc: { en: 'description', ms: 'keterangan', zh: '说明', ta: 'விளக்கம்' },
  qty: { en: 'quantity', ms: 'kuantiti', zh: '数量', ta: 'அளவு' }, price: { en: 'unit price', ms: 'harga seunit', zh: '单价', ta: 'அலகு விலை' },
  trail: { en: 'Document trail', ms: 'Jejak dokumen', zh: '单据流程', ta: 'ஆவணத் தடம்' }, lines: { en: 'Lines', ms: 'Baris', zh: '明细行', ta: 'வரிகள்' },
  docLines: { en: 'Document lines', ms: 'Baris dokumen', zh: '单据明细', ta: 'ஆவண வரிகள்' }, next: { en: 'Next steps', ms: 'Langkah seterusnya', zh: '后续步骤', ta: 'அடுத்த படிகள்' },
  history: { en: "This record's history", ms: 'Sejarah rekod ini', zh: '本记录的历史', ta: 'இந்தப் பதிவின் வரலாறு' },
} satisfies Record<string, Text>

// Deals: orders (the money and paper of an order are on its own page, Order.tsx) plus the customer PO, sales order and supplier PO in the words of the chosen sector.
// Preparation only. Payments are recorded, never taken; nothing here is filed with an authority or sent to a customer.
// The server enforces every rule (src/chain.py); the buttons below only offer what the rules allow. Demo / synthetic data only.
// #/deals/<job id> is an order; #/deals/d:<id> is one customer PO, sales order or supplier PO.
interface Ln { description: string; qty: string; uom: string; unit_price: string }
interface CDoc {
  id: string; kind: DocKind; doc_no: string; status: string; deal_id: string; parent_id: string | null; job_id: string | null; party?: string | null; ref: string | null
  lines: Ln[]; subtotal: string; discount: string; sst: string; rounding: string; total: string; note: string | null; created_at: string
}
interface Detail extends CDoc { trail: CDoc[]; history: { at: string; event: string; actor: string }[] }

const ORDER: DocKind[] = ['cpo', 'so', 'spo']
const D = {
  orders: { en: 'Orders', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்கள்' },
  ordersHint: { en: 'Each order has its own page: proforma, deposit, delivery, invoice and receipts.', ms: 'Setiap pesanan ada halamannya: proforma, deposit, penghantaran, invois dan resit.', zh: '每个订单都有自己的页面：形式发票、订金、送货、发票和收据。', ta: 'ஒவ்வொரு ஆர்டருக்கும் தனிப் பக்கம் உண்டு: புரோஃபார்மா, முன்பணம், டெலிவரி, இன்வாய்ஸ், ரசீதுகள்.' },
  noOrders: { en: 'No orders yet', ms: 'Belum ada pesanan', zh: '还没有订单', ta: 'இன்னும் ஆர்டர்கள் இல்லை' },
  order: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' }, who: { en: 'Customer', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்' },
  st: { en: 'Status', ms: 'Status', zh: '状态', ta: 'நிலை' }, total: { en: 'Total', ms: 'Jumlah', zh: '总计', ta: 'மொத்தம்' },
  open: { en: 'Open the order (money, delivery, invoice)', ms: 'Buka pesanan (wang, penghantaran, invois)', zh: '打开订单（收款、送货、发票）', ta: 'ஆர்டரைத் திற (பணம், டெலிவரி, இன்வாய்ஸ்)' },
} satisfies Record<string, Text>
// What can be made from a document, and the moves a person can ask for by hand (the server has the final say).
const MAKE: Partial<Record<DocKind, DocKind[]>> = { cpo: ['so'] }
const MOVES: Record<string, Record<string, string[]>> = {
  cpo: { received: ['confirmed', 'cancelled'], confirmed: ['cancelled'] }, so: { confirmed: ['cancelled'] },
  spo: { draft: ['pending_approval', 'cancelled'], pending_approval: ['sent', 'draft', 'cancelled'], sent: ['cancelled'], partially_received: ['cancelled'] },  // goods arriving is recorded with "Goods arrived?" (POST /chain/{id}/receive), not moved by hand
}
const OWNER_MOVES = ['spo:sent', 'so:cancelled', 'cpo:confirmed']
const NEEDS_REASON = ['void', 'cancelled', 'returned']

export function DealsView({ owner, arg }: { owner: boolean; arg?: string }) {
  useLang()
  const [pack] = useSector()
  useEffect(() => { if (!arg) location.replace('#/customers') }, [arg])  // the old Deals list lives on as Customers
  if (arg?.startsWith('d:')) return <DealDetail id={arg.slice(2)} pack={pack} owner={owner} onChanged={() => undefined} />
  if (arg) return <OrderPage id={arg} owner={owner} />
  return null
}

const B = {
  title: { en: 'Supplier orders', ms: 'Pesanan pembekal', zh: '供应商订单', ta: 'சப்ளையர் ஆர்டர்கள்' },
  desc: { en: 'What you ordered from suppliers, and what has arrived.', ms: 'Apa yang anda pesan daripada pembekal, dan apa yang telah tiba.', zh: '你向供应商订的货，以及已到的货。', ta: 'சப்ளையர்களிடம் நீங்கள் ஆர்டர் செய்தவை, வந்தவை.' },
  none: { en: 'No supplier orders yet', ms: 'Belum ada pesanan pembekal', zh: '还没有供应商订单', ta: 'இன்னும் சப்ளையர் ஆர்டர்கள் இல்லை' },
  noneHint: { en: 'Order materials from a supplier here. You approve it, tick off what arrives, and the stock count goes up by itself.', ms: 'Pesan bahan daripada pembekal di sini. Anda meluluskannya, tandakan apa yang tiba, dan kiraan stok bertambah sendiri.', zh: '在这里向供应商订购材料。您批准后，勾选到货的物品，库存会自动增加。', ta: 'சப்ளையரிடமிருந்து பொருட்களை இங்கே ஆர்டர் செய்யவும். நீங்கள் ஒப்புதல் தந்து, வந்ததைக் குறித்தால், இருப்பு தானாகவே அதிகரிக்கும்.' },
  add: { en: 'New supplier order', ms: 'Pesanan pembekal baharu', zh: '新建供应商订单', ta: 'புதிய சப்ளையர் ஆர்டர்' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' },
} satisfies Record<string, Text>

const N = {
  doc: { en: 'Document', ms: 'Dokumen', zh: '单据', ta: 'ஆவணம்' }, supplier: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' },
  item: { en: 'Item', ms: 'Item', zh: '项目', ta: 'பொருள்' }, qty: { en: 'Qty', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' },
  price: { en: 'Unit price', ms: 'Harga seunit', zh: '单价', ta: 'அலகு விலை' }, amount: { en: 'Amount', ms: 'Amaun', zh: '金额', ta: 'தொகை' },
  theirPo: { en: 'Their PO number', ms: 'Nombor PO mereka', zh: '对方的采购订单号', ta: 'அவர்களின் PO எண்' },
  addLine: { en: 'Add a line', ms: 'Tambah baris', zh: '添加一行', ta: 'வரியைச் சேர்' }, remove: { en: 'Remove line', ms: 'Buang baris', zh: '删除该行', ta: 'வரியை நீக்கு' },
  before: { en: 'Total before tax', ms: 'Jumlah sebelum cukai', zh: '税前总额', ta: 'வரிக்கு முன் மொத்தம்' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saving: { en: 'Saving...', ms: 'Menyimpan...', zh: '保存中...', ta: 'சேமிக்கிறது...' },
  saved: { en: '{0} saved.', ms: '{0} disimpan.', zh: '{0} 已保存。', ta: '{0} சேமிக்கப்பட்டது.' },
  noPeople: { en: 'Add one to your Address book first.', ms: 'Tambah satu dalam Buku alamat dahulu.', zh: '请先在通讯录中添加。', ta: 'முதலில் முகவரிப் புத்தகத்தில் ஒருவரைச் சேர்க்கவும்.' },
  customers: { en: 'Customers', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்கள்' }, order: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' },
  next: { en: 'Next step', ms: 'Langkah seterusnya', zh: '下一步', ta: 'அடுத்த படி' }, nothing: { en: 'Nothing left to do here.', ms: 'Tiada apa lagi untuk dibuat di sini.', zh: '这里没有需要做的了。', ta: 'இங்கே செய்ய எதுவும் இல்லை.' },
  make: { en: 'Make {0}', ms: 'Buat {0}', zh: '生成 {0}', ta: '{0} உருவாக்கு' }, made: { en: '{0} made.', ms: '{0} dibuat.', zh: '{0} 已生成。', ta: '{0} உருவாக்கப்பட்டது.' },
  now: { en: '{0} is now: {1}', ms: '{0} kini: {1}', zh: '{0} 现在：{1}', ta: '{0} இப்போது: {1}' },
  ownerOnly: { en: 'The owner does this step', ms: 'Pemilik melakukan langkah ini', zh: '此步骤由老板完成', ta: 'இந்தப் படியை உரிமையாளர் செய்வார்' },
  why: { en: 'Why are you cancelling it?', ms: 'Mengapa anda membatalkannya?', zh: '为什么取消？', ta: 'ஏன் ரத்து செய்கிறீர்கள்?' }, back: { en: 'Keep it', ms: 'Kekalkan', zh: '保留', ta: 'வைத்திரு' },
  history: { en: 'History', ms: 'Sejarah', zh: '记录', ta: 'வரலாறு' },
} satisfies Record<string, Text>
// What a move is called on its button: the thing the person does, not the name of the state it ends in.
const DO: Record<string, Text> = {
  confirmed: { en: 'Confirm order', ms: 'Sahkan pesanan', zh: '确认订单', ta: 'ஆர்டரை உறுதிசெய்' }, cancelled: { en: 'Cancel this', ms: 'Batalkan', zh: '取消', ta: 'இதை ரத்து செய்' },
  pending_approval: { en: 'Ask for approval', ms: 'Minta kelulusan', zh: '提交审批', ta: 'ஒப்புதல் கேள்' }, sent: { en: 'Approve and mark as ordered', ms: 'Lulus dan tanda sudah dipesan', zh: '批准并标记为已订购', ta: 'ஒப்புதல் தந்து ஆர்டர் செய்ததாகக் குறி' },
  draft: { en: 'Back to draft', ms: 'Kembali ke draf', zh: '退回草稿', ta: 'வரைவுக்குத் திரும்பு' },
}
const event = (e: string) => {  // the server writes "SPO-1: draft to sent" in English; say it in the reader's words
  const m = /^(\S+): \w+ to (\w+)$/.exec(e)
  return m ? put(N.now, m[1], stageLabel(m[2])) : e
}
const put = (x: Text, ...v: string[]) => v.reduce((a, b, i) => a.replace(`{${i}}`, b), t(x))

// Supplier POs (and the goods received against them). Customer documents are on the Customers page.
export function BuyingView({ owner, arg }: { owner: boolean; arg?: string }) {
  const [pack] = useSector()
  return arg ? <DealDetail id={arg} pack={pack} owner={owner} onChanged={() => undefined} /> : <BuyingList pack={pack} />
}

function BuyingList({ pack }: { pack: SectorPack }) {
  useLang()
  const [adding, setAdding] = useState(false)
  const list = useFetch<CDoc[]>('/chain?kind=spo')
  const rows = list.data ?? []
  return (
    <>
      <PageHeader title={t(B.title)} description={t(B.desc)} actions={<button className="btn btn-primary" onClick={() => setAdding(a => !a)}>{adding ? t(B.close) : t(B.add)}</button>} />
      {adding && <NewDoc pack={pack} only={['spo']} onDone={() => { setAdding(false); list.reload() }} />}
      <Async s={list} empty={rows.length === 0} emptyText={t(B.none)} emptyHint={t(B.noneHint)}>
        <DataTable label={t(B.title)} caption={t(B.title)} rows={rows} rowKey={d => d.id} cols={[
          { key: 'no', head: t(N.doc), mobile: 'title', cell: d => <a href={`#/buying/${d.id}`}>{d.doc_no}</a> },
          { key: 'who', head: t(N.supplier), mobile: 'sub', cell: d => d.party ?? '' },
          { key: 'st', head: t(D.st), mobile: 'badge', cell: d => <Status v={d.status} /> },
          { key: 'total', head: t(D.total), num: true, mobile: 'meta', cell: d => rm(d.total) }]} />
      </Async>
    </>
  )
}

export function NewDoc({ pack, only, onDone }: { pack: SectorPack; only?: ('cpo' | 'so' | 'spo')[]; onDone: () => void }) {
  const toast = useToast()
  const [kind, setKind] = useState<'cpo' | 'so' | 'spo'>(only?.[0] ?? (pack.quickActions[0].to as 'so') ?? 'so')
  const role = kind === 'spo' ? 'supplier' : 'customer'
  const people = useFetch<{ id: string; name: string }[]>(`/contacts?role=${role}`)
  const [who, setWho] = useState('')
  const [ref, setRef] = useState('')
  const [disc, setDisc] = useState('')
  const [round5, setRound5] = useState(pack.defaults.round5)
  const [lines, setLines] = useState([{ description: '', qty: '1', uom: 'unit', unit_price: '' }])
  const [busy, setBusy] = useState(false)
  const [terms, setTerms] = useState<{ incoterm?: string; incoterm_place?: string; currency?: string }>({})
  const xb = useFlags().crossborder_guide && kind === 'spo'
  const upd = (i: number, k: 'description' | 'qty' | 'unit_price', v: string) => setLines(ls => ls.map((l, j) => (j === i ? { ...l, [k]: v } : l)))
  const kinds = only ?? (['so', 'cpo', 'spo'] as const).filter(k => pack.docs.includes(k))
  const sum = lines.reduce((a, l) => a + (Number(l.qty) * Number(l.unit_price) || 0), 0)
  // a preview only: the server works out the real figures (src/chain.py totals)
  const off = Math.round(sum * (Number(disc) || 0)) / 100, net = sum - off, due = round5 ? Math.round(net * 20) / 20 : net
  const save = async () => {
    setBusy(true)
    try { const d = await api<CDoc>('POST', '/chain', { kind, customer_id: who || people.data?.[0]?.id, ref: ref.trim() || undefined, lines: lines.filter(l => l.description.trim() && Number(l.qty) > 0).map(l => ({ ...l, qty: Number(l.qty), unit_price: Number(l.unit_price) || 0 })), discount_pct: Number(disc) || 0, round5, ...(xb ? terms : {}) }); toast(put(N.saved, `${docName(pack, kind)} ${d.doc_no}`)); onDone() }
    catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  return (
    <form className="card mb-4 grid gap-3" onSubmit={e => { e.preventDefault(); void save() }} aria-label={t(A.newDoc)}>
      <div className="flex flex-wrap gap-3">
        {kinds.length > 1 && <label className="grid gap-1 text-sm"><span>{t(N.doc)}</span>
          <select className="input" value={kind} onChange={e => setKind(e.target.value as 'so')}>{kinds.map(k => <option key={k} value={k}>{docName(pack, k)}</option>)}</select></label>}
        <label className="grid gap-1 text-sm"><span>{kind === 'spo' ? t(N.supplier) : say(pack.terms.customer)}</span>
          <select className="input" value={who} onChange={e => setWho(e.target.value)}>{(people.data ?? []).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        {kind === 'cpo' && <label className="grid gap-1 text-sm"><span>{t(N.theirPo)}</span><input className="input" value={ref} maxLength={80} onChange={e => setRef(e.target.value)} /></label>}
      </div>
      {xb && <PoTerms supplier={who || people.data?.[0]?.id || ''} onChange={setTerms} />}
      {people.data?.length === 0 && <p className="text-sm text-warn">{t(N.noPeople)} <a className="link" href="#/contacts/new">{t(kind === 'spo' ? N.supplier : N.customers)}</a></p>}
      <div className="grid gap-2">
        <div aria-hidden="true" className="hidden grid-cols-[minmax(0,1fr)_4.5rem_6rem_2.75rem] gap-2 text-sm font-semibold md:grid"><span>{t(N.item)}</span><span>{t(N.qty)}</span><span>{t(N.price)}</span></div>
        {lines.map((l, i) => (
          <div key={i} className="grid grid-cols-[5rem_minmax(0,1fr)_2.75rem] gap-2 border-b border-hairline pb-3 md:grid-cols-[minmax(0,1fr)_4.5rem_6rem_2.75rem] md:border-0 md:pb-0">
            <input className="input col-span-full md:col-span-1" placeholder={t(N.item)} aria-label={`${t(A.line)} ${i + 1}: ${t(A.desc)}`} value={l.description} onChange={e => upd(i, 'description', e.target.value)} />
            <input className="input" aria-label={`${t(A.line)} ${i + 1}: ${t(A.qty)}`} inputMode="decimal" value={l.qty} onChange={e => upd(i, 'qty', e.target.value)} />
            <input className="input" placeholder={t(N.price)} aria-label={`${t(A.line)} ${i + 1}: ${t(A.price)}`} inputMode="decimal" value={l.unit_price} onChange={e => upd(i, 'unit_price', e.target.value)} />
            {lines.length > 1 && <button type="button" className="btn size-11 px-0" aria-label={`${t(N.remove)} ${i + 1}`} onClick={() => setLines(ls => ls.filter((_, j) => j !== i))}><Icon name="close" className="size-4" /></button>}
          </div>
        ))}
        <button type="button" className="btn btn-sm justify-self-start" onClick={() => setLines(ls => [...ls, { description: '', qty: '1', uom: 'unit', unit_price: '' }])}>{t(N.addLine)}</button>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="grid gap-1 text-sm"><span>{t(P.disc)}</span><input className="input w-24" type="number" min={0} max={100} step="0.01" value={disc} onChange={e => setDisc(e.target.value)} /></label>
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={round5} onChange={e => setRound5(e.target.checked)} />{t(P.r5)}</label>
        <span className="tabular-nums">{t(N.before)}: {rm(due.toFixed(2))}</span>
        <button className="btn btn-primary" disabled={busy || !people.data?.length || !lines.some(l => l.description.trim())}>{busy ? t(N.saving) : t(N.save)}</button>
      </div>
    </form>
  )
}

const P = {
  disc: { en: 'Discount %', ms: 'Diskaun %', zh: '折扣 %', ta: 'தள்ளுபடி %' },
  r5: { en: 'Round total to 5 sen', ms: 'Bundarkan jumlah ke 5 sen', zh: '总额舍入到 5 仙', ta: 'மொத்தத்தை 5 சென்னுக்கு முழுமையாக்கு' },
  off: { en: 'Discount', ms: 'Diskaun', zh: '折扣', ta: 'தள்ளுபடி' }, rounding: { en: 'Rounding', ms: 'Pembundaran', zh: '舍入', ta: 'முழுமையாக்கல்' },
} satisfies Record<string, Text>

// The pipeline strip: one step per document type. Filled = exists in this deal; the current one is marked.
function Pipeline({ trail, current, pack }: { trail: CDoc[]; current: string; pack: SectorPack }) {
  const steps = ORDER.filter(k => trail.some(d => d.kind === k))
  if (steps.length < 2) return null  // one document on its own has no trail to show
  return (
    <nav aria-label={t(A.trail)} className="mb-4 overflow-x-auto" data-guide="deals-pipeline">
      <ol className="flex min-w-max items-center gap-1">
        {steps.map((k, i) => {
          const docs = trail.filter(d => d.kind === k)
          const first = docs[0]
          return (
            <li key={k} className="flex items-center gap-1">
              {i > 0 && <span aria-hidden="true" className="text-muted">&rarr;</span>}
              {first && <a href={`#/deals/d:${first.id}`} aria-current={docs.some(d => d.id === current) ? 'step' : undefined}
                className={`chip ${docs.some(d => d.id === current) ? 'chip-accepted' : 'chip-approved'}`}>{docName(pack, k)}{docs.length > 1 ? ` x${docs.length}` : ''}</a>}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

function DealDetail({ id, pack, owner, onChanged }: { id: string; pack: SectorPack; owner: boolean; onChanged: () => void }) {
  const s = useFetch<Detail>(`/chain/${id}`)
  const flags = useFlags()
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const d = s.data
  const run = async (fn: () => Promise<string>) => {
    setBusy(true)
    try { toast(await fn()); s.reload(); onChanged() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const [asking, setAsking] = useState<string>()
  const [reason, setReason] = useState('')
  const move = (to: string, why?: string) => {
    void run(async () => { const r = await api<CDoc>('POST', `/chain/${id}/transition`, { to, reason: why }); setAsking(undefined); setReason(''); return put(N.now, r.doc_no, stageLabel(r.status)) })
  }
  const make = (to: DocKind) => run(async () => {
    const r = await api<CDoc>('POST', `/chain/${id}/convert`, { to })
    location.hash = `#/deals/d:${r.id}`
    return put(N.made, `${docName(pack, to)} ${r.doc_no}`)
  })
  const lane = d && <BuyLane trail={d.trail} owner={owner} onChanged={() => { s.reload(); onChanged() }} />  // for a supplier order, what arrived comes before cancelling it
  const moves = d ? MOVES[d.kind]?.[d.status] ?? [] : [], onlyCancel = moves.length === 1 && moves[0] === 'cancelled' && !(MAKE[d!.kind] ?? []).length
  return (
    <>
      <PageHeader title={d ? `${docName(pack, d.kind)} ${d.doc_no}` : t(N.order)} back={d?.kind === 'spo' ? { href: '#/buying', label: t(B.title) } : { href: '#/customers', label: t(N.customers) }} />
      <Async s={s} empty={!d}>
        {d && <>
          <Pipeline trail={d.trail} current={d.id} pack={pack} />
          <section className="card mb-4 grid gap-1">
            <p className="flex flex-wrap items-center gap-2"><Status v={d.status} />
              {d.ref && <span className="text-sm text-muted">{t(N.theirPo)}: {d.ref}</span>}{d.job_id && <a className="link text-sm" href={`#/deals/${d.job_id}`}>{t(D.open)}</a>}</p>
            <DataTable label={t(A.lines)} caption={t(A.docLines)} rows={d.lines} rowKey={(l) => l.description + l.qty} cols={[
              { key: 'd', head: t(N.item), mobile: 'title', cell: l => l.description }, { key: 'q', head: t(N.qty), num: true, mobile: 'meta', cell: l => `${l.qty} ${l.uom}` },
              { key: 'p', head: t(N.price), num: true, mobile: 'meta', cell: l => rm(l.unit_price) }, { key: 't', head: t(N.amount), num: true, mobile: 'badge', cell: l => rm(String(Number(l.qty) * Number(l.unit_price))) }]} />
            {Number(d.discount) > 0 && <p className="text-right text-sm tabular-nums">{t(P.off)} -{rm(d.discount)}</p>}
            {Number(d.rounding) !== 0 && <p className="text-right text-sm tabular-nums">{t(P.rounding)} {rm(d.rounding)}</p>}
            <p className="text-right text-lg font-semibold tabular-nums">{t(D.total)} {rm(d.total)}</p>
          </section>
          {d.kind === 'spo' && lane}
          <section aria-label={t(A.next)} className={`${onlyCancel ? '' : 'card '}mb-4 grid gap-3`} data-guide="deals-actions">
            {!onlyCancel && <h2 className="text-lg font-semibold">{t(N.next)}</h2>}
            {!(MAKE[d.kind] ?? []).some(k => pack.docs.includes(k)) && !MOVES[d.kind]?.[d.status]?.length && <p className="text-sm text-muted">{t(N.nothing)}</p>}
            <div className="flex flex-wrap items-end gap-2">
              {(MAKE[d.kind] ?? []).filter(k => pack.docs.includes(k)).map(k => (
                <span key={k} className="flex items-end gap-2">
                  <button className="btn btn-primary" disabled={busy} onClick={() => void make(k)}>{put(N.make, docName(pack, k))}</button>
                </span>
              ))}
              {Object.keys(MOVES[d.kind] ?? {}).length > 0 && (MOVES[d.kind][d.status] ?? []).map(to => {
                const locked = OWNER_MOVES.includes(`${d.kind}:${to}`) && !owner
                return <button key={to} className={`btn ${NEEDS_REASON.includes(to) ? 'btn-danger' : ['confirmed', 'sent', 'pending_approval'].includes(to) ? 'btn-primary' : ''}`} disabled={busy} aria-disabled={locked || undefined} data-locked={locked || undefined}
                  title={locked ? t(N.ownerOnly) : undefined} onClick={() => (locked ? toast.warn(t(N.ownerOnly)) : NEEDS_REASON.includes(to) ? setAsking(to) : move(to))}>{locked && <Icon name="lock" className="mr-1.5 size-4" />}{DO[to] ? t(DO[to]) : stageLabel(to)}</button>
              })}
            </div>
            {asking && <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); if (reason.trim()) move(asking, reason.trim()) }}>
              <label className="grid gap-1 text-sm"><span>{t(N.why)}</span><input className="input" autoFocus maxLength={300} value={reason} onChange={e => setReason(e.target.value)} /></label>
              <button className="btn btn-danger" disabled={busy || !reason.trim()}>{t(DO[asking] ?? DO.cancelled)}</button>
              <button type="button" className="btn btn-quiet" onClick={() => setAsking(undefined)}>{t(N.back)}</button></form>}
          </section>
          {d.kind !== 'spo' && lane}
          {d.kind === 'spo' && flags.crossborder_guide && <ImportGuide id={id} owner={owner} />}
          {d.kind === 'spo' && flags.crossborder_shipping && <FindShipping po={id} />}
          <section aria-label={t(A.history)} className="card mt-4">
            <h2 className="mb-2 text-lg font-semibold">{t(N.history)}</h2>
            <ul className="grid gap-1 text-sm">{d.history.map((h, i) => <li key={i}><span className="text-muted">{new Date(h.at).toLocaleString(locale())}</span> {event(h.event)}</li>)}</ul>
          </section>
        </>}
      </Async>
    </>
  )
}
