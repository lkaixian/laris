import { useState } from 'react'
import { api, can } from './api'
import { Async, PageHeader, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Stock items, reorder points and the owner's approval of a reorder (src/api/stock.py). Supplier prices only come back to people who may see costs.
const S = {
  title: { en: 'Stock', ms: 'Stok', zh: '库存', ta: 'இருப்பு' },
  add: { en: 'Add item', ms: 'Tambah item', zh: '添加物品', ta: 'பொருள் சேர்' }, key: { en: 'Cost-book key', ms: 'Kunci buku kos', zh: '成本簿代码', ta: 'செலவுப் புத்தகக் குறியீடு' },
  name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' }, uom: { en: 'Unit', ms: 'Unit', zh: '单位', ta: 'அலகு' },
  point: { en: 'Reorder at', ms: 'Pesan semula pada', zh: '补货点', ta: 'மறு ஆர்டர் அளவு' }, rqty: { en: 'Order quantity', ms: 'Kuantiti pesanan', zh: '订货量', ta: 'ஆர்டர் அளவு' },
  onHand: { en: 'On hand', ms: 'Dalam simpanan', zh: '现有', ta: 'கையிருப்பு' }, counted: { en: 'Counted', ms: 'Kiraan', zh: '盘点数', ta: 'எண்ணியது' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, none: { en: 'No stock items yet.', ms: 'Belum ada item stok.', zh: '还没有库存物品。', ta: 'இருப்புப் பொருள் இல்லை.' },
  low: { en: 'Time to reorder', ms: 'Masa pesan semula', zh: '需要补货', ta: 'மறு ஆர்டர் நேரம்' }, onOrder: { en: 'On order', ms: 'Sudah dipesan', zh: '已下单', ta: 'ஆர்டரில்' },
  supplier: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' }, price: { en: 'Unit price (RM)', ms: 'Harga seunit (RM)', zh: '单价 (RM)', ta: 'அலகு விலை (RM)' },
  approve: { en: 'Approve: draft purchase order', ms: 'Lulus: draf pesanan belian', zh: '批准：生成采购订单草稿', ta: 'ஒப்புதல்: கொள்முதல் ஆர்டர் வரைவு' },
  ownerOnly: { en: 'The owner approves reorders.', ms: 'Pemilik meluluskan pesanan semula.', zh: '补货需由老板批准。', ta: 'மறு ஆர்டரை உரிமையாளர் ஒப்புதல் செய்வார்.' },
  offer: { en: 'Best offer on file', ms: 'Tawaran terbaik dalam rekod', zh: '记录中的最优报价', ta: 'பதிவிலுள்ள சிறந்த விலை' },
  days: { en: 'days to arrive', ms: 'hari untuk tiba', zh: '天到货', ta: 'நாட்களில் வரும்' },
} satisfies Record<string, Text>

export interface StockItem {
  id: string; item_key: string; name: string; uom: string; on_hand: string; available: string; reorder_point: string | null; reorder_qty: string | null
  open_po: { id: string; doc_no: string; status: string; expected_on: string | null } | null
  suggestion: { qty: string; offer: { vendor_id: string; vendor: string; packs: number; pack_label: string; pack_price: string; lead_days: number } | null } | null
}
interface Overview { items: StockItem[]; known_keys: { item_key: string; uom: string }[]; vendors: { id: string; name: string }[] }
const n = (x: string | null | undefined) => (x == null ? '' : String(Number(x)))
const blank = { item_key: '', name: '', uom: 'pcs', reorder_point: '', reorder_qty: '' }

export function StockView({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<Overview>('/stock')
  const toast = useToast()
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast(msg(e)))
  const [f, setF] = useState(blank)
  const field = (k: keyof typeof blank, label: string, extra: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label className="grid gap-1 text-sm"><span>{label}</span><input className="input w-40" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} {...extra} /></label>)
  return (
    <>
      <PageHeader title={t(S.title)} />
      <form className="card mb-4 flex flex-wrap items-end gap-2" aria-label={t(S.add)} onSubmit={e => { e.preventDefault(); void go(api('POST', '/stock/items', { ...f, reorder_point: f.reorder_point || null, reorder_qty: f.reorder_qty || null }).then(() => setF(blank))) }}>
        {field('item_key', t(S.key), { required: true, list: 'stock-keys', pattern: '[a-z][a-z0-9_]*', onChange: e => {
          const k = s.data?.known_keys.find(x => x.item_key === e.target.value)
          setF({ ...f, item_key: e.target.value, ...(k ? { uom: k.uom || f.uom, name: f.name || k.item_key.replace(/_/g, ' ') } : {}) })
        } })}
        <datalist id="stock-keys">{s.data?.known_keys.map(k => <option key={k.item_key} value={k.item_key}>{k.uom}</option>)}</datalist>
        {field('name', t(S.name), { required: true, maxLength: 120 })}{field('uom', t(S.uom), { required: true, maxLength: 20 })}
        {field('reorder_point', t(S.point), { type: 'number', min: 0, step: 'any' })}{field('reorder_qty', t(S.rqty), { type: 'number', min: 0.001, step: 'any' })}
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
      <Async s={s}>{s.data && (s.data.items.length === 0 ? <p className="text-muted">{t(S.none)}</p> :
        <ul className="grid gap-3">{s.data.items.map(x => <Row key={x.id} x={x} vendors={s.data!.vendors} owner={owner} go={go} />)}</ul>)}</Async>
    </>
  )
}

function Row({ x, vendors, owner, go }: { x: StockItem; vendors: Overview['vendors']; owner: boolean; go: (p: Promise<unknown>) => Promise<unknown> }) {
  const [count, setCount] = useState('')
  const [point, setPoint] = useState(n(x.reorder_point))
  const [rqty, setRqty] = useState(n(x.reorder_qty))
  const o = x.suggestion?.offer
  const [vendor, setVendor] = useState(o?.vendor_id ?? '')
  const [qty, setQty] = useState(n(x.suggestion?.qty))
  const [price, setPrice] = useState('')
  const input = (label: string, v: string, set: (v: string) => void, extra: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label className="grid gap-1 text-sm"><span>{label}</span><input className="input w-28" type="number" min={0} step="any" value={v} onChange={e => set(e.target.value)} {...extra} /></label>)
  const fromOffer = !!o && vendor === o.vendor_id && !price
  return (
    <li className="card grid gap-2">
      <div className="flex flex-wrap items-baseline gap-3">
        <h2 className="text-lg font-semibold">{x.name}</h2><span className="text-muted text-sm">{x.item_key}</span>
        <span className="tabular-nums">{t(S.onHand)}: {n(x.on_hand)} {x.uom}</span>
        {x.open_po && <a className="text-sm underline" href="#/buying">{t(S.onOrder)}: {x.open_po.doc_no}</a>}
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <form className="flex items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', `/stock/items/${x.id}/count`, { on_hand: count }).then(() => setCount(''))) }}>
          {input(t(S.counted), count, setCount, { required: true })}<button type="submit" className="btn">{t(S.save)}</button></form>
        <form className="flex items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('PUT', `/stock/items/${x.id}`, { name: x.name, reorder_point: point || null, reorder_qty: rqty || null })) }}>
          {input(t(S.point), point, setPoint)}{input(t(S.rqty), rqty, setRqty)}<button type="submit" className="btn">{t(S.save)}</button></form>
      </div>
      {x.suggestion && <div className="grid gap-2 border-t pt-2">
        <p className="font-semibold">{t(S.low)}: {n(x.suggestion.qty)} {x.uom}</p>
        {o && <p className="text-sm">{t(S.offer)}: {o.vendor}, {o.packs} × {o.pack_label} @ {rm(o.pack_price)}, {o.lead_days} {t(S.days)}</p>}
        {!owner ? <p className="text-muted text-sm">{t(S.ownerOnly)}</p> :
          <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', `/stock/items/${x.id}/reorder`, { vendor_id: vendor, qty, unit_price: price || null })) }}>
            <label className="grid gap-1 text-sm"><span>{t(S.supplier)}</span><select className="input" required value={vendor} onChange={e => setVendor(e.target.value)}>
              <option value="">-</option>{vendors.map(v => <option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
            {input(`${t(S.rqty)} (${x.uom})`, qty, setQty, { required: true })}
            {can('view_costs') && input(t(S.price), price, setPrice, { required: !fromOffer })}
            <button type="submit" className="btn">{t(S.approve)}</button>
          </form>}
      </div>}
    </li>
  )
}
