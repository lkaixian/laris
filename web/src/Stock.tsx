import { useState } from 'react'
import { api, can } from './api'
import { Async, PageHeader, msg, rm, useFetch, EmptyState, PageSetup } from './ui'
import { useToast } from './Toast'
import { Scan } from './Scan'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Stock items, reorder points and the owner's approval of a reorder (src/api/stock.py). Supplier prices only come back to people who may see costs.
const S = {
  title: { en: 'Stock', ms: 'Stok', zh: '库存', ta: 'இருப்பு' },
  desc: { en: 'What is on the shelf, and what to reorder.', ms: 'Apa yang ada di rak, dan apa yang perlu dipesan semula.', zh: '货架上有什么，以及需要补什么货。', ta: 'அலமாரியில் என்ன உள்ளது, எதை மீண்டும் ஆர்டர் செய்ய வேண்டும்.' },
  noneHint: { en: 'Add the materials you keep on the shelf. LARIS then counts what each job uses and tells you when to reorder.', ms: 'Tambah bahan yang anda simpan. LARIS kemudian mengira penggunaan setiap kerja dan memberitahu bila perlu memesan semula.', zh: '添加您库存的材料。之后 LARIS 会计算每个工单的用量，并提醒您何时补货。', ta: 'நீங்கள் வைத்திருக்கும் பொருட்களைச் சேர்க்கவும். ஒவ்வொரு வேலையும் பயன்படுத்துவதை LARIS கணக்கிட்டு, எப்போது மீண்டும் ஆர்டர் செய்வது என்று சொல்லும்.' },
  addHint: { en: 'The item key links it to your supplier prices. Pick one from the list, or type a new one like acrylic_3mm.', ms: 'Kunci item menghubungkannya dengan harga pembekal anda. Pilih daripada senarai, atau taip yang baharu seperti acrylic_3mm.', zh: '代码把它与您的供应商价格关联。从列表中选择，或输入新代码，例如 acrylic_3mm。', ta: 'இந்தக் குறியீடு அதை உங்கள் சப்ளையர் விலைகளுடன் இணைக்கிறது. பட்டியலிலிருந்து தேர்ந்தெடுக்கவும், அல்லது acrylic_3mm போன்று புதியதைத் தட்டச்சு செய்யவும்.' },
  placeHint: { en: 'A shelf, a room or a second shop, so you know where things are.', ms: 'Rak, bilik atau kedai kedua, supaya anda tahu di mana barang berada.', zh: '货架、房间或第二家店，方便知道东西放在哪里。', ta: 'ஒரு அலமாரி, அறை அல்லது இரண்டாவது கடை; பொருட்கள் எங்கே உள்ளன என்று தெரியும்.' },
  add: { en: 'Add item', ms: 'Tambah item', zh: '添加物品', ta: 'பொருள் சேர்' }, key: { en: 'Item key', ms: 'Kunci item', zh: '成本簿代码', ta: 'செலவுப் புத்தகக் குறியீடு' },
  name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' }, uom: { en: 'Unit', ms: 'Unit', zh: '单位', ta: 'அலகு' },
  point: { en: 'Reorder at', ms: 'Pesan semula pada', zh: '补货点', ta: 'மறு ஆர்டர் அளவு' }, rqty: { en: 'Order quantity', ms: 'Kuantiti pesanan', zh: '订货量', ta: 'ஆர்டர் அளவு' },
  onHand: { en: 'On hand', ms: 'Dalam simpanan', zh: '现有', ta: 'கையிருப்பு' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, none: { en: 'No stock items yet.', ms: 'Belum ada item stok.', zh: '还没有库存物品。', ta: 'இருப்புப் பொருள் இல்லை.' },
  low: { en: 'Time to reorder', ms: 'Masa pesan semula', zh: '需要补货', ta: 'மறு ஆர்டர் நேரம்' }, onOrder: { en: 'On order', ms: 'Sudah dipesan', zh: '已下单', ta: 'ஆர்டரில்' },
  supplier: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' }, price: { en: 'Unit price (RM)', ms: 'Harga seunit (RM)', zh: '单价 (RM)', ta: 'அலகு விலை (RM)' },
  approve: { en: 'Approve: draft purchase order', ms: 'Lulus: draf pesanan belian', zh: '批准：生成采购订单草稿', ta: 'ஒப்புதல்: கொள்முதல் ஆர்டர் வரைவு' },
  ownerOnly: { en: 'The owner approves reorders.', ms: 'Pemilik meluluskan pesanan semula.', zh: '补货需由老板批准。', ta: 'மறு ஆர்டரை உரிமையாளர் ஒப்புதல் செய்வார்.' },
  offer: { en: 'Best offer on file', ms: 'Tawaran terbaik dalam rekod', zh: '记录中的最优报价', ta: 'பதிவிலுள்ள சிறந்த விலை' },
  reserved: { en: 'Reserved for orders', ms: 'Ditempah untuk pesanan', zh: '订单预留', ta: 'ஆர்டர்களுக்கு ஒதுக்கியது' }, available: { en: 'Available', ms: 'Boleh digunakan', zh: '可用', ta: 'கிடைக்கக்கூடியது' },
  barcode: { en: 'Barcode', ms: 'Kod bar', zh: '条码', ta: 'பார்கோடு' },
  unknown: { en: 'No item has this code. Type it in the Barcode box of an item, or add a new item with it.', ms: 'Tiada item dengan kod ini. Taip dalam kotak Kod bar pada item, atau tambah item baharu.', zh: '没有物品使用此条码。请填入某个物品的条码栏，或新增物品。', ta: 'இந்தக் குறியீட்டில் பொருள் இல்லை. ஒரு பொருளின் பார்கோடு பெட்டியில் இடுங்கள் அல்லது புதிய பொருளைச் சேர்க்கவும்.' },
  forecast: { en: 'Demand forecast', ms: 'Ramalan permintaan', zh: '需求预测', ta: 'தேவை முன்கணிப்பு' },
  forecastHow: { en: 'The average of what was used in each of the last four weeks (fewer if the item is newer). It does not know about seasons or one-off orders.', ms: 'Purata penggunaan setiap minggu dalam empat minggu lepas (kurang jika item lebih baharu). Ia tidak mengambil kira musim atau pesanan sekali sahaja.', zh: '最近四周每周用量的平均值（较新的物品按实际周数）。不考虑季节或一次性订单。', ta: 'கடந்த நான்கு வாரங்களின் வாராந்திரப் பயன்பாட்டின் சராசரி (புதிய பொருளுக்குக் குறைவான வாரங்கள்). பருவகாலம் அல்லது ஒருமுறை ஆர்டர்களைக் கணக்கில் கொள்ளாது.' },
  forecastNone: { en: 'Nothing has been used from stock yet.', ms: 'Belum ada stok digunakan.', zh: '库存尚无领用记录。', ta: 'இருப்பிலிருந்து இன்னும் எதுவும் பயன்படுத்தப்படவில்லை.' },
  usedWeeks: { en: 'Used per week, oldest first', ms: 'Diguna seminggu, paling lama dahulu', zh: '每周用量（从早到晚）', ta: 'வாரப் பயன்பாடு, பழையது முதலில்' },
  average: { en: 'Average a week', ms: 'Purata seminggu', zh: '周均用量', ta: 'வார சராசரி' }, lasts: { en: 'Weeks the available stock lasts', ms: 'Minggu stok tersedia bertahan', zh: '可用库存可撑周数', ta: 'கிடைக்கும் இருப்பு நீடிக்கும் வாரங்கள்' },
  suggestPoint: { en: 'Usage while an order is on the way (a reorder point to consider)', ms: 'Penggunaan semasa pesanan dalam perjalanan (titik pesan semula untuk dipertimbang)', zh: '到货前的预计用量（可作补货点参考）', ta: 'ஆர்டர் வரும் வரை பயன்பாடு (மறு ஆர்டர் அளவாகக் கருதலாம்)' },
  receive: { en: 'Receive', ms: 'Terima', zh: '入库', ta: 'பெறு' }, use: { en: 'Use', ms: 'Guna', zh: '出库', ta: 'பயன்படுத்து' },
  count: { en: 'Count', ms: 'Kira', zh: '盘点', ta: 'எண்ணு' }, transfer: { en: 'Transfer', ms: 'Pindah', zh: '调拨', ta: 'இடமாற்று' },
  action: { en: 'Action', ms: 'Tindakan', zh: '操作', ta: 'செயல்' }, qty: { en: 'Quantity', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' },
  place: { en: 'Place', ms: 'Tempat', zh: '库位', ta: 'இடம்' }, toPlace: { en: 'Move to', ms: 'Pindah ke', zh: '移至', ta: 'எங்கு' }, batch: { en: 'Batch', ms: 'Kelompok', zh: '批次', ta: 'தொகுதி' },
  expires: { en: 'Expires', ms: 'Luput', zh: '到期日', ta: 'காலாவதி' }, expired: { en: 'Expired', ms: 'Sudah luput', zh: '已过期', ta: 'காலாவதியானது' },
  soon: { en: 'Expires soon', ms: 'Hampir luput', zh: '即将过期', ta: 'விரைவில் காலாவதி' }, history: { en: 'History', ms: 'Sejarah', zh: '记录', ta: 'வரலாறு' },
  newPlace: { en: 'New storage place', ms: 'Tempat simpanan baharu', zh: '新增库位', ta: 'புதிய சேமிப்பிடம்' }, bom: { en: 'Used on a job', ms: 'Diguna untuk kerja', zh: '工单领料', ta: 'வேலைக்கு பயன்பட்டது' },
  days: { en: 'days to arrive', ms: 'hari untuk tiba', zh: '天到货', ta: 'நாட்களில் வரும்' },
} satisfies Record<string, Text>

export interface StockItem {
  id: string; item_key: string; barcode: string | null; name: string; uom: string; on_hand: string; reserved: string; available: string; reorder_point: string | null; reorder_qty: string | null
  lots: Lot[]
  open_po: { id: string; doc_no: string; status: string; expected_on: string | null } | null
  suggestion: { qty: string; offer: { vendor_id: string; vendor: string; packs: number; pack_label: string; pack_price: string; lead_days: number } | null } | null
}
interface Lot { location_id: string; location: string; batch: string; expires_on: string | null; qty: string }
interface Place { id: string; name: string }
interface Overview { locations: Place[]; today: string; items: StockItem[]; known_keys: { item_key: string; uom: string }[]; vendors: { id: string; name: string }[] }
const n = (x: string | null | undefined) => (x == null ? '' : String(Number(x)))
const blank = { item_key: '', name: '', uom: 'pcs', reorder_point: '', reorder_qty: '', barcode: '' }

export function StockView({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<Overview>('/stock')
  const toast = useToast()
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  const [f, setF] = useState(blank)
  const [code, setCode] = useState('')
  const shown = (s.data?.items ?? []).filter(x => !code || x.barcode === code || x.item_key === code)
  const field = (k: keyof typeof blank, label: string, extra: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label className="grid gap-1 text-sm"><span>{label}</span><input className="input w-40" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} {...extra} /></label>)
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      <Scan onCode={c => { setCode(c); if (c && !s.data?.items.some(x => x.barcode === c || x.item_key === c)) setF(v => ({ ...v, barcode: c })) }} />
      {code && s.data && shown.length === 0 && <p role="status" className="mb-4 text-sm">{t(S.unknown)}</p>}
      <Async s={s}>{s.data && (s.data.items.length === 0 ? <EmptyState title={t(S.none)} hint={t(S.noneHint)} /> :
        <ul className="grid gap-3">{(shown.length ? shown : s.data.items).map(x => <Row key={x.id} x={x} vendors={s.data!.vendors} places={s.data!.locations} today={s.data!.today} owner={owner} go={go} />)}</ul>)}</Async>
      {s.data && <PageSetup key={String(s.data.items.length === 0)} title={t(S.add)} hint={t(S.addHint)} icon="plus" open={s.data.items.length === 0 || !!f.barcode}>
      <form className="flex flex-wrap items-end gap-2" aria-label={t(S.add)} onSubmit={e => { e.preventDefault(); void go(api('POST', '/stock/items', { ...f, reorder_point: f.reorder_point || null, reorder_qty: f.reorder_qty || null, barcode: f.barcode || null }).then(() => setF(blank))) }}>
        {field('item_key', t(S.key), { required: true, list: 'stock-keys', pattern: '[a-z][a-z0-9_]*', onChange: e => {
          const k = s.data?.known_keys.find(x => x.item_key === e.target.value)
          setF({ ...f, item_key: e.target.value, ...(k ? { uom: k.uom || f.uom, name: f.name || k.item_key.replace(/_/g, ' ') } : {}) })
        } })}
        <datalist id="stock-keys">{s.data?.known_keys.map(k => <option key={k.item_key} value={k.item_key}>{k.uom}</option>)}</datalist>
        {field('name', t(S.name), { required: true, maxLength: 120 })}{field('uom', t(S.uom), { required: true, maxLength: 20 })}
        {field('reorder_point', t(S.point), { type: 'number', min: 0, step: 'any' })}{field('reorder_qty', t(S.rqty), { type: 'number', min: 0.001, step: 'any' })}
        {field('barcode', t(S.barcode), { maxLength: 100 })}
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
      </PageSetup>}
      <PageSetup title={t(S.newPlace)} hint={t(S.placeHint)}>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); const form = e.currentTarget; void go(api('POST', '/stock/locations', { name: new FormData(form).get('name') }).then(() => form.reset())) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.newPlace)}</span><input className="input w-40" name="name" required maxLength={60} /></label>
        <button type="submit" className="btn">{t(S.save)}</button>
      </form>
      </PageSetup>
      <Forecast />
    </>
  )
}

function Forecast() {
  const [open, setOpen] = useState(false)
  const s = useFetch<{ id: string; name: string; uom: string; weekly: string[]; per_week: string; weeks_left: string; lead_days: number | null; suggested_point: string | null }[]>(open ? '/stock/forecast' : null)
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(S.forecast)}>
      <div><button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>{t(S.forecast)}</button></div>
      {open && <><p className="text-muted text-sm">{t(S.forecastHow)}</p>
        <Async s={s}>{s.data && (s.data.length === 0 ? <p className="text-muted">{t(S.forecastNone)}</p> : <ul className="grid gap-2 text-sm">{s.data.map(x => <li key={x.id} className="border-t pt-2">
          <p className="font-semibold">{x.name}</p>
          <p className="tabular-nums">{t(S.usedWeeks)}: {x.weekly.map(w => n(w)).join(', ')} {x.uom}. {t(S.average)}: {n(x.per_week)} {x.uom}. {t(S.lasts)}: {n(x.weeks_left)}</p>
          {x.suggested_point && <p className="tabular-nums">{t(S.suggestPoint)}: {n(x.suggested_point)} {x.uom} ({x.lead_days} {t(S.days)})</p>}
        </li>)}</ul>)}</Async></>}
    </section>
  )
}

const ACTIONS = ['receive', 'use', 'count', 'transfer'] as const
const noMove = { action: 'receive' as (typeof ACTIONS)[number], qty: '', location_id: '', to_location_id: '', batch: '', expires_on: '' }

function Movements({ x, places, today, go }: { x: StockItem; places: Place[]; today: string; go: (p: Promise<unknown>) => Promise<unknown> }) {
  const [m, setM] = useState(noMove)
  const [open, setOpen] = useState(false)
  const set = (k: keyof typeof noMove) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setM({ ...m, [k]: e.target.value })
  const soon = new Date(Date.parse(today) + 30 * 86_400_000).toISOString().slice(0, 10)
  const select = (k: 'location_id' | 'to_location_id', label: string) => (
    <label className="grid gap-1 text-sm"><span>{label}</span><select className="input" value={m[k]} onChange={set(k)} required={k === 'to_location_id'}>
      <option value="">{k === 'location_id' ? places[0]?.name ?? '-' : '-'}</option>{places.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>)
  return (
    <>
      {x.lots.length > 0 && <ul className="grid gap-1 text-sm">{x.lots.map(l => <li key={l.location_id + l.batch} className="flex flex-wrap gap-2">
        <span>{l.location}</span>{l.batch && <span>{t(S.batch)} {l.batch}</span>}<span className="tabular-nums">{n(l.qty)} {x.uom}</span>
        {l.expires_on && <span className={l.expires_on <= soon ? 'font-semibold' : 'text-muted'}>{t(l.expires_on < today ? S.expired : l.expires_on <= soon ? S.soon : S.expires)}: {l.expires_on}</span>}</li>)}</ul>}
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', `/stock/items/${x.id}/move`, { ...m, location_id: m.location_id || null, to_location_id: m.to_location_id || null, expires_on: m.expires_on || null }).then(() => setM(noMove))) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.action)}</span><select className="input" value={m.action} onChange={set('action')}>{ACTIONS.map(a => <option key={a} value={a}>{t(S[a])}</option>)}</select></label>
        <label className="grid gap-1 text-sm"><span>{t(S.qty)}</span><input className="input w-28" type="number" min={0} step="any" required value={m.qty} onChange={set('qty')} /></label>
        {select('location_id', t(S.place))}{m.action === 'transfer' && select('to_location_id', t(S.toPlace))}
        <label className="grid gap-1 text-sm"><span>{t(S.batch)}</span><input className="input w-32" maxLength={60} value={m.batch} onChange={set('batch')} /></label>
        {(m.action === 'receive' || m.action === 'count') && <label className="grid gap-1 text-sm"><span>{t(S.expires)}</span><input className="input" type="date" value={m.expires_on} onChange={set('expires_on')} /></label>}
        <button type="submit" className="btn">{t(S.save)}</button>
        <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>{t(S.history)}</button>
      </form>
      {open && <History id={x.id} uom={x.uom} stamp={x.on_hand} />}
    </>
  )
}

function History({ id, uom, stamp }: { id: string; uom: string; stamp: string }) {
  const s = useFetch<{ created_at: string; kind: (typeof ACTIONS)[number] | 'bom'; qty: string; batch: string; location: string; by: string | null }[]>(`/stock/items/${id}/moves?v=${stamp}`)
  return <Async s={s}><ul className="grid gap-1 text-sm">{s.data?.map((h, i) => <li key={i} className="flex flex-wrap gap-2"><span className="tabular-nums">{h.created_at.slice(0, 10)}</span>
    <span>{t(S[h.kind])}</span><span className="tabular-nums">{n(h.qty)} {uom}</span><span className="text-muted">{h.location} {h.batch} {h.by}</span></li>)}</ul></Async>
}

function Row({ x, vendors, places, today, owner, go }: { x: StockItem; vendors: Overview['vendors']; places: Place[]; today: string; owner: boolean; go: (p: Promise<unknown>) => Promise<unknown> }) {
  const [point, setPoint] = useState(n(x.reorder_point))
  const [rqty, setRqty] = useState(n(x.reorder_qty))
  const [barcode, setBarcode] = useState(x.barcode ?? '')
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
        {Number(x.reserved) > 0 && <span className="tabular-nums text-sm">{t(S.reserved)}: {n(x.reserved)} · <span className={Number(x.available) < 0 ? 'font-semibold' : ''}>{t(S.available)}: {n(x.available)}</span></span>}
        {x.open_po && <a className="text-sm underline" href="#/buying">{t(S.onOrder)}: {x.open_po.doc_no}</a>}
      </div>
      <Movements x={x} places={places} today={today} go={go} />
      <div className="flex flex-wrap items-end gap-2">
        <form className="flex items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('PUT', `/stock/items/${x.id}`, { name: x.name, reorder_point: point || null, reorder_qty: rqty || null, barcode: barcode || null })) }}>
          {input(t(S.point), point, setPoint)}{input(t(S.rqty), rqty, setRqty)}
          <label className="grid gap-1 text-sm"><span>{t(S.barcode)}</span><input className="input w-40" maxLength={100} value={barcode} onChange={e => setBarcode(e.target.value)} /></label><button type="submit" className="btn">{t(S.save)}</button></form>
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
