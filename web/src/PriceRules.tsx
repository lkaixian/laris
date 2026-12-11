import { useEffect, useState } from 'react'
import { MOCK, api } from './api'
import { msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's pricing rules and a calculator that runs the same engine as real quotes (src/api/quoting.py).
const S = {
  h: { en: 'Pricing rules', ms: 'Peraturan harga', zh: '定价规则', ta: 'விலை விதிகள்' },
  min: { en: 'Minimum charge per quote (RM)', ms: 'Caj minimum setiap sebut harga (RM)', zh: '每单最低收费 (RM)', ta: 'குறைந்தபட்ச கட்டணம் (RM)' },
  rush: { en: 'Rush charge (%)', ms: 'Caj segera (%)', zh: '加急费 (%)', ta: 'அவசரக் கட்டணம் (%)' },
  peak: { en: 'Peak season charge (%)', ms: 'Caj musim puncak (%)', zh: '旺季附加费 (%)', ta: 'உச்சப் பருவக் கட்டணம் (%)' },
  from: { en: 'Peak from (MM-DD)', ms: 'Puncak dari (BB-HH)', zh: '旺季开始 (月-日)', ta: 'தொடக்கம் (MM-DD)' }, to: { en: 'Peak to (MM-DD)', ms: 'Puncak hingga (BB-HH)', zh: '旺季结束 (月-日)', ta: 'முடிவு (MM-DD)' },
  loyalty: { en: 'Loyalty tiers (discount on every item)', ms: 'Peringkat kesetiaan (diskaun setiap item)', zh: '会员等级（每项折扣）', ta: 'விசுவாச நிலைகள் (தள்ளுபடி)' },
  markup: { en: 'Markup on cost (%, empty = your trade default)', ms: 'Tokokan atas kos (%, kosong = lalai perniagaan)', zh: '成本加价率 (%，留空为行业默认)', ta: 'செலவின் மீதான கூட்டு விலை (%, வெற்று = தொழில் இயல்பு)' },
  volume: { en: 'Order-size discount (not added to a loyalty discount: the larger applies)', ms: 'Diskaun saiz pesanan (tidak ditambah pada diskaun kesetiaan: yang lebih besar digunakan)', zh: '订单金额折扣（不与会员折扣叠加，取较大者）', ta: 'ஆர்டர் அளவுத் தள்ளுபடி (விசுவாசத் தள்ளுபடியுடன் சேராது: பெரியது பொருந்தும்)' }, over: { en: 'Items from (RM)', ms: 'Item dari (RM)', zh: '商品金额满 (RM)', ta: 'பொருள் தொகை (RM) முதல்' },
  tierName: { en: 'Tier name', ms: 'Nama peringkat', zh: '等级名称', ta: 'நிலைப் பெயர்' }, off: { en: 'Discount (%)', ms: 'Diskaun (%)', zh: '折扣 (%)', ta: 'தள்ளுபடி (%)' }, addTier: { en: 'Add a tier', ms: 'Tambah peringkat', zh: '添加等级', ta: 'நிலை சேர்' },
  area: { en: 'Products priced by width x height', ms: 'Produk berharga ikut lebar x tinggi', zh: '按宽 x 高计价的产品', ta: 'அகலம் x உயரம் விலைப் பொருட்கள்' },
  name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' }, unit: { en: 'Per', ms: 'Setiap', zh: '单位', ta: 'அலகு' }, rate: { en: 'Price (RM)', ms: 'Harga (RM)', zh: '价格 (RM)', ta: 'விலை (RM)' },
  askDetails: { en: 'Ask the customer for (optional)', ms: 'Tanya pelanggan tentang (pilihan)', zh: '向客户询问（可选）', ta: 'வாடிக்கையாளரிடம் கேட்க (விருப்பம்)' },
  cost: { en: 'Your cost (RM, optional)', ms: 'Kos anda (RM, pilihan)', zh: '成本 (RM，可选)', ta: 'செலவு (RM)' }, minArea: { en: 'Smallest area billed', ms: 'Luas minimum dicaj', zh: '最小计费面积', ta: 'குறைந்த பரப்பு' },
  add: { en: 'Add a product', ms: 'Tambah produk', zh: '添加产品', ta: 'பொருள் சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  save: { en: 'Save pricing rules', ms: 'Simpan peraturan harga', zh: '保存定价规则', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
  calc: { en: 'Try a price', ms: 'Cuba harga', zh: '试算价格', ta: 'விலையைச் சோதி' }, product: { en: 'Product', ms: 'Produk', zh: '产品', ta: 'பொருள்' }, qty: { en: 'Quantity', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' },
  w: { en: 'Width', ms: 'Lebar', zh: '宽', ta: 'அகலம்' }, hh: { en: 'Height', ms: 'Tinggi', zh: '高', ta: 'உயரம்' }, isRush: { en: 'Rush job', ms: 'Kerja segera', zh: '加急', ta: 'அவசரம்' },
  run: { en: 'Calculate', ms: 'Kira', zh: '计算', ta: 'கணக்கிடு' }, total: { en: 'Total', ms: 'Jumlah', zh: '总计', ta: 'மொத்தம்' },
  low: { en: 'Below your margin floor', ms: 'Bawah margin minimum anda', zh: '低于最低利润率', ta: 'குறைந்தபட்ச லாபத்திற்குக் கீழ்' },
} satisfies Record<string, Text>

interface Area { key?: string | null; name: string; unit: 'sqft' | 'm2'; rate: string; cost: string | null; min_area: string; ask?: string[]; askText?: string }
const askList = (s: string) => [...new Set(s.split(/[,\n]/).map(x => x.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')).filter(Boolean))].slice(0, 5)
interface Rules { markup_pct: string | null; volume: { min_subtotal: string; discount_pct: string }[]; minimum_charge: string; rush_pct: string; peak_pct: string; peak_from: string | null; peak_to: string | null; area: Area[]; loyalty: { name: string; discount_pct: string }[] }
interface Data { rules: Rules; products: { key: string; name: string; by_area: boolean }[] }
interface Result { lines: { description: string; qty: string; line_total: string }[]; total: string; below_margin_floor: boolean }

function Field({ label, value, onChange, ...rest }: { label: string; value: string; onChange: (v: string) => void } & Omit<React.InputHTMLAttributes<HTMLInputElement>, 'onChange'>) {
  return <label className="grid gap-1 text-sm"><span>{label}</span><input className="input w-36" value={value} onChange={e => onChange(e.target.value)} {...rest} /></label>
}
const num = { type: 'number', min: 0, step: '0.01' }

export function PriceRulesCard() {
  useLang()
  const toast = useToast()
  const s = useFetch<Data>(MOCK ? null : '/settings/price-rules')
  const [f, setF] = useState<Rules>()
  const [products, setProducts] = useState<Data['products']>([])
  const [c, setC] = useState({ key: '', qty: '1', width: '', height: '', size_unit: 'ft', rush: false })
  const [out, setOut] = useState<Result>()
  const withText = (r: Rules): Rules => ({ ...r, area: r.area.map(a => ({ ...a, askText: (a.ask ?? []).join(', ') })) })
  useEffect(() => { if (s.data) { setF(withText(s.data.rules)); setProducts(s.data.products) } }, [s.data])
  if (MOCK || !f) return null
  const set = (patch: Partial<Rules>) => setF({ ...f, ...patch })
  const setArea = (i: number, patch: Partial<Area>) => set({ area: f.area.map((a, j) => (j === i ? { ...a, ...patch } : a)) })
  const save = () => void api<Data>('PUT', '/settings/price-rules', {
    ...f, markup_pct: f.markup_pct || null, minimum_charge: f.minimum_charge || '0', rush_pct: f.rush_pct || '0', peak_pct: f.peak_pct || '0',
    area: f.area.map(({ askText, ...a }) => ({ ...a, cost: a.cost || null, min_area: a.min_area || '0', ask: askList(askText ?? (a.ask ?? []).join(', ')) })),
  }).then(d => { setF(withText(d.rules)); setProducts(d.products); toast(t(S.saved)) }).catch(e => toast(msg(e)))
  const key = c.key || products[0]?.key || ''
  const byArea = products.find(p => p.key === key)?.by_area
  const calc = () => void api<Result>('POST', '/price-preview', { rush: c.rush, items: [{ key, qty: c.qty, ...(byArea ? { width: c.width, height: c.height, size_unit: c.size_unit } : {}) }] })
    .then(setOut).catch(e => { setOut(undefined); toast(msg(e)) })
  return (
    <section className="card mt-4 grid gap-4" aria-labelledby="pr-h">
      <h2 id="pr-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <form className="grid gap-3" onSubmit={e => { e.preventDefault(); save() }}>
        <div className="flex flex-wrap items-end gap-2">
          <Field label={t(S.min)} value={f.minimum_charge} onChange={v => set({ minimum_charge: v })} {...num} />
          <Field label={t(S.rush)} value={f.rush_pct} onChange={v => set({ rush_pct: v })} {...num} max={300} />
          <Field label={t(S.peak)} value={f.peak_pct} onChange={v => set({ peak_pct: v })} {...num} max={300} />
          <Field label={t(S.from)} value={f.peak_from ?? ''} onChange={v => set({ peak_from: v || null })} placeholder="11-01" pattern="\d\d-\d\d" />
          <Field label={t(S.to)} value={f.peak_to ?? ''} onChange={v => set({ peak_to: v || null })} placeholder="12-31" pattern="\d\d-\d\d" />
        </div>
        <Field label={t(S.markup)} value={f.markup_pct ?? ''} onChange={v => set({ markup_pct: v || null })} {...num} max={1000} />
        <h3 className="font-semibold">{t(S.volume)}</h3>
        {f.volume.map((l, i) => (
          <div key={i} className="flex flex-wrap items-end gap-2">
            <Field label={t(S.over)} value={l.min_subtotal} onChange={v => set({ volume: f.volume.map((x, j) => (j === i ? { ...x, min_subtotal: v } : x)) })} {...num} min={0.01} required />
            <Field label={t(S.off)} value={l.discount_pct} onChange={v => set({ volume: f.volume.map((x, j) => (j === i ? { ...x, discount_pct: v } : x)) })} {...num} min={0.01} max={90} required />
            <button type="button" className="btn" aria-label={`${t(S.remove)} ${l.min_subtotal}`} onClick={() => set({ volume: f.volume.filter((_, j) => j !== i) })}>{t(S.remove)}</button>
          </div>))}
        <div><button type="button" className="btn" disabled={f.volume.length >= 10} onClick={() => set({ volume: [...f.volume, { min_subtotal: '', discount_pct: '' }] })}>{t(S.addTier)}</button></div>
        <h3 className="font-semibold">{t(S.loyalty)}</h3>
        {f.loyalty.map((l, i) => (
          <div key={i} className="flex flex-wrap items-end gap-2">
            <Field label={t(S.tierName)} value={l.name} onChange={v => set({ loyalty: f.loyalty.map((x, j) => (j === i ? { ...x, name: v } : x)) })} required maxLength={40} />
            <Field label={t(S.off)} value={l.discount_pct} onChange={v => set({ loyalty: f.loyalty.map((x, j) => (j === i ? { ...x, discount_pct: v } : x)) })} {...num} max={90} required />
            <button type="button" className="btn" aria-label={`${t(S.remove)} ${l.name}`} onClick={() => set({ loyalty: f.loyalty.filter((_, j) => j !== i) })}>{t(S.remove)}</button>
          </div>))}
        <div><button type="button" className="btn" onClick={() => set({ loyalty: [...f.loyalty, { name: '', discount_pct: '' }] })}>{t(S.addTier)}</button></div>
        <h3 className="font-semibold">{t(S.area)}</h3>
        {f.area.map((a, i) => (
          <div key={i} className="flex flex-wrap items-end gap-2">
            <Field label={t(S.name)} value={a.name} onChange={v => setArea(i, { name: v })} required maxLength={60} />
            <label className="grid gap-1 text-sm"><span>{t(S.unit)}</span><select className="input" value={a.unit} onChange={e => setArea(i, { unit: e.target.value as Area['unit'] })}><option value="sqft">sq ft</option><option value="m2">m²</option></select></label>
            <Field label={t(S.rate)} value={a.rate} onChange={v => setArea(i, { rate: v })} {...num} required />
            <Field label={t(S.cost)} value={a.cost ?? ''} onChange={v => setArea(i, { cost: v })} {...num} />
            <Field label={t(S.minArea)} value={a.min_area} onChange={v => setArea(i, { min_area: v })} {...num} />
            <Field label={t(S.askDetails)} value={a.askText ?? ''} onChange={v => setArea(i, { askText: v })} placeholder="colour, delivery date" maxLength={120} />
            <button type="button" className="btn" aria-label={`${t(S.remove)} ${a.name}`} onClick={() => set({ area: f.area.filter((_, j) => j !== i) })}>{t(S.remove)}</button>
          </div>))}
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn" onClick={() => set({ area: [...f.area, { name: '', unit: 'sqft', rate: '', cost: '', min_area: '0', askText: '' }] })}>{t(S.add)}</button>
          <button type="submit" className="btn">{t(S.save)}</button>
        </div>
      </form>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); calc() }} aria-label={t(S.calc)}>
        <h3 className="w-full font-semibold">{t(S.calc)}</h3>
        <label className="grid gap-1 text-sm"><span>{t(S.product)}</span><select className="input" value={key} onChange={e => setC({ ...c, key: e.target.value })}>{products.map(p => <option key={p.key} value={p.key}>{p.name}</option>)}</select></label>
        <Field label={t(S.qty)} value={c.qty} onChange={v => setC({ ...c, qty: v })} {...num} required />
        {byArea && <>
          <Field label={t(S.w)} value={c.width} onChange={v => setC({ ...c, width: v })} {...num} required />
          <Field label={t(S.hh)} value={c.height} onChange={v => setC({ ...c, height: v })} {...num} required />
          <label className="grid gap-1 text-sm"><span>{t(S.unit)}</span><select className="input" value={c.size_unit} onChange={e => setC({ ...c, size_unit: e.target.value })}>{['mm', 'cm', 'm', 'in', 'ft'].map(u => <option key={u}>{u}</option>)}</select></label>
        </>}
        <label className="flex items-center gap-2 py-2 text-sm"><input type="checkbox" checked={c.rush} onChange={e => setC({ ...c, rush: e.target.checked })} />{t(S.isRush)}</label>
        <button type="submit" className="btn">{t(S.run)}</button>
      </form>
      {out && <ul className="grid gap-1 text-sm" aria-live="polite">{out.lines.map((l, i) => <li key={i}>{l.description} x {l.qty}: <span className="tabular-nums">{rm(l.line_total)}</span></li>)}
        <li className="font-semibold">{t(S.total)}: {rm(out.total)}</li>{out.below_margin_floor && <li className="chip chip-warn">{t(S.low)}</li>}</ul>}
    </section>
  )
}
