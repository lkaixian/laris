import { useState } from 'react'
import { api } from './api'
import { Async, PageHeader, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Upload an STL, price it by the business's rates, and make a draft quote (src/api/print3d.py).
const S = {
  title: { en: '3D print quote', ms: 'Sebut harga cetakan 3D', zh: '3D 打印报价', ta: '3D அச்சு மேற்கோள்' },
  file: { en: 'STL file (up to {0} MB)', ms: 'Fail STL (sehingga {0} MB)', zh: 'STL 文件（最大 {0} MB）', ta: 'STL கோப்பு ({0} MB வரை)' },
  unit: { en: 'File unit', ms: 'Unit fail', zh: '文件单位', ta: 'கோப்பு அலகு' }, material: { en: 'Material', ms: 'Bahan', zh: '材料', ta: 'பொருள்' },
  colour: { en: 'Colour', ms: 'Warna', zh: '颜色', ta: 'நிறம்' }, layer: { en: 'Layer height (mm)', ms: 'Tinggi lapisan (mm)', zh: '层高 (mm)', ta: 'அடுக்கு உயரம்' },
  infill: { en: 'Infill (%)', ms: 'Isian (%)', zh: '填充率 (%)', ta: 'நிரப்பு (%)' }, qty: { en: 'Quantity', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' },
  supports: { en: 'Needs supports', ms: 'Perlu sokongan', zh: '需要支撑', ta: 'ஆதரவு தேவை' }, finishing: { en: 'Finishing', ms: 'Kemasan', zh: '后处理', ta: 'இறுதி வேலை' },
  rush: { en: 'Speed', ms: 'Kelajuan', zh: '加急', ta: 'வேகம்' }, delivery: { en: 'Delivery', ms: 'Penghantaran', zh: '交付', ta: 'விநியோகம்' },
  estimate: { en: 'Estimate price', ms: 'Anggar harga', zh: '估价', ta: 'விலை மதிப்பிடு' },
  price: { en: 'Price before tax', ms: 'Harga sebelum cukai', zh: '税前价格', ta: 'வரிக்கு முன் விலை' },
  facts: { en: 'About {0} g, {1} print hours, ready in about {2} days. Estimates, about plus or minus {3}%.', ms: 'Kira-kira {0} g, {1} jam cetak, siap dalam {2} hari. Anggaran, lebih kurang {3}%.', zh: '约 {0} 克，打印 {1} 小时，约 {2} 天完成。为估算值，误差约 {3}%。', ta: 'சுமார் {0} கி, {1} மணி, {2} நாளில். மதிப்பீடு ±{3}%.' },
  size: { en: 'Size {0} mm', ms: 'Saiz {0} mm', zh: '尺寸 {0} mm', ta: 'அளவு {0} mm' },
  cost: { en: 'Your cost {0}, margin {1}%', ms: 'Kos anda {0}, margin {1}%', zh: '成本 {0}，利润率 {1}%', ta: 'செலவு {0}, லாபம் {1}%' },
  customer: { en: 'Customer name', ms: 'Nama pelanggan', zh: '客户名称', ta: 'வாடிக்கையாளர் பெயர்' }, make: { en: 'Make a draft quote', ms: 'Buat draf sebut harga', zh: '生成报价草稿', ta: 'வரைவு மேற்கோள்' },
  sample: { en: 'These are sample rates, not yours. Prices are for trying out only until the owner saves the business rates below.', ms: 'Ini kadar contoh, bukan kadar anda. Harga untuk cubaan sahaja sehingga pemilik menyimpan kadar di bawah.', zh: '当前为示例费率，并非您的费率。老板保存下方费率前，价格仅供试用。', ta: 'இவை மாதிரி விகிதங்கள். உரிமையாளர் சேமிக்கும் வரை சோதனைக்கு மட்டும்.' },
  rates: { en: 'Your rates', ms: 'Kadar anda', zh: '您的费率', ta: 'உங்கள் விகிதங்கள்' }, save: { en: 'Save rates', ms: 'Simpan kadar', zh: '保存费率', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
  target_margin_pct: { en: 'Margin (%)', ms: 'Margin (%)', zh: '利润率 (%)', ta: 'லாபம் (%)' }, labour_rate_hour: { en: 'Labour (RM/hour)', ms: 'Upah (RM/jam)', zh: '人工 (RM/小时)', ta: 'கூலி (RM/மணி)' },
  design_rate_hour: { en: 'Design (RM/hour)', ms: 'Reka bentuk (RM/jam)', zh: '设计 (RM/小时)', ta: 'வடிவமைப்பு (RM/மணி)' }, min_order_charge: { en: 'Minimum order (RM)', ms: 'Pesanan minimum (RM)', zh: '最低订单 (RM)', ta: 'குறைந்தபட்சம் (RM)' },
  perKg: { en: '{0} (RM/kg)', ms: '{0} (RM/kg)', zh: '{0} (RM/公斤)', ta: '{0} (RM/கிலோ)' }, perHour: { en: '{0} (RM/hour)', ms: '{0} (RM/jam)', zh: '{0} (RM/小时)', ta: '{0} (RM/மணி)' },
} satisfies Record<string, Text>
const fill = (x: Text, ...v: string[]) => v.reduce((s, a, i) => s.replace(`{${i}}`, a), t(x))

type Simple = 'target_margin_pct' | 'labour_rate_hour' | 'design_rate_hour' | 'min_order_charge'
type Rates = Record<Simple, number | string> & { price_per_kg: Record<string, number | string>; rate_hour: Record<string, number | string> }
interface Options {
  sample_rates: boolean; finishing: Record<string, string>; rush: string[]; delivery: string[]; max_mb: number
  materials: Record<string, { name: string; colours: string[]; layer_heights: number[] }>; rates?: Rates; printer_names?: Record<string, string>
}
interface Result {
  model: { size_mm: number[]; warnings: string[] }; sample_rates: boolean
  quote: { price_ex_tax: string; weight_g: number; print_hours: number; lead_days: number; estimate_accuracy_pct: number; warnings: string[]; cost_total?: string; margin_pct?: number }
}

export function StlView({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<Options>('/print3d/options')
  return (
    <>
      <PageHeader title={t(S.title)} />
      <Async s={s}>{s.data && <StlForm o={s.data} owner={owner} reload={s.reload} />}</Async>
    </>
  )
}

function StlForm({ o, owner, reload }: { o: Options; owner: boolean; reload: () => void }) {
  const toast = useToast()
  const [file, setFile] = useState<File>()
  const [unit, setUnit] = useState('mm')
  const [spec, setSpec] = useState({ material: Object.keys(o.materials)[0], colour: '', layer_height: 0, infill_pct: 20, quantity: 1, supports: false, finishing: [] as string[], rush: 'standard', delivery: 'pickup' })
  const [out, setOut] = useState<Result>()
  const [customer, setCustomer] = useState('')
  const [busy, setBusy] = useState(false)
  const m = o.materials[spec.material]
  const colour = m.colours.includes(spec.colour) ? spec.colour : m.colours[0]
  const layer = m.layer_heights.includes(spec.layer_height) ? spec.layer_height : m.layer_heights.includes(0.2) ? 0.2 : m.layer_heights[0]
  const set = (p: Partial<typeof spec>) => { setSpec({ ...spec, ...p }); setOut(undefined) }
  const body = () => { const f = new FormData(); f.append('file', file!); f.append('unit', unit); f.append('spec', JSON.stringify({ ...spec, colour, layer_height: layer })); return f }
  const run = (p: () => Promise<unknown>) => { setBusy(true); void p().catch(e => toast.error(msg(e))).finally(() => setBusy(false)) }
  const select = (label: Text, value: string, onChange: (v: string) => void, options: [string, string][]) => (
    <label className="grid gap-1 text-sm"><span>{t(label)}</span><select className="input" value={value} onChange={e => onChange(e.target.value)}>{options.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>)
  return (
    <div className="grid gap-4">
      {o.sample_rates && <p className="card border-l-4 border-l-accent" role="note">{t(S.sample)}</p>}
      <form className="card grid gap-3" onSubmit={e => { e.preventDefault(); run(() => api<Result>('POST', '/print3d/estimate', body()).then(setOut)) }}>
        <label className="grid gap-1 text-sm"><span>{fill(S.file, String(o.max_mb))}</span><input className="input py-2" type="file" accept=".stl" required onChange={e => { setFile(e.target.files?.[0]); setOut(undefined) }} /></label>
        <div className="flex flex-wrap items-end gap-2">
          {select(S.unit, unit, v => { setUnit(v); setOut(undefined) }, ['mm', 'cm', 'in', 'm'].map(u => [u, u]))}
          {select(S.material, spec.material, v => set({ material: v }), Object.entries(o.materials).map(([k, v]) => [k, v.name]))}
          {select(S.colour, colour, v => set({ colour: v }), m.colours.map(c => [c, c]))}
          {select(S.layer, String(layer), v => set({ layer_height: Number(v) }), m.layer_heights.map(h => [String(h), String(h)]))}
          <label className="grid gap-1 text-sm"><span>{t(S.infill)}</span><input className="input w-24" type="number" min={5} max={100} value={spec.infill_pct} onChange={e => set({ infill_pct: Number(e.target.value) })} /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.qty)}</span><input className="input w-24" type="number" min={1} max={10000} step={1} value={spec.quantity} onChange={e => set({ quantity: Number(e.target.value) })} /></label>
          {select(S.rush, spec.rush, v => set({ rush: v }), o.rush.map(x => [x, x]))}
          {select(S.delivery, spec.delivery, v => set({ delivery: v }), o.delivery.map(x => [x, x]))}
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" checked={spec.supports} onChange={e => set({ supports: e.target.checked })} />{t(S.supports)}</label>
          <span className="font-semibold">{t(S.finishing)}:</span>
          {Object.entries(o.finishing).map(([k, v]) => <label key={k} className="flex items-center gap-2"><input type="checkbox" checked={spec.finishing.includes(k)} onChange={e => set({ finishing: e.target.checked ? [...spec.finishing, k] : spec.finishing.filter(x => x !== k) })} />{v}</label>)}
        </div>
        <div><button type="submit" className="btn btn-primary" disabled={busy || !file}>{t(S.estimate)}</button></div>
      </form>
      {out && <section className="card grid gap-2" aria-live="polite">
        <p className="text-lg font-semibold">{t(S.price)}: {rm(out.quote.price_ex_tax)}</p>
        <p className="text-sm">{fill(S.facts, String(out.quote.weight_g), String(out.quote.print_hours), String(out.quote.lead_days), String(out.quote.estimate_accuracy_pct))}</p>
        <p className="text-sm">{fill(S.size, out.model.size_mm.join(' x '))}</p>
        {out.quote.cost_total != null && <p className="text-sm text-muted">{fill(S.cost, rm(out.quote.cost_total), String(out.quote.margin_pct))}</p>}
        {[...out.model.warnings, ...out.quote.warnings].map(w => <span key={w} className="chip chip-warn w-fit">{w.replace(/_/g, ' ')}</span>)}
        {!out.sample_rates && <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); const f = body(); f.append('customer', customer); run(() => api<{ doc_id: string }>('POST', '/print3d/quote', f).then(r => { location.hash = `#/doc/${r.doc_id}` })) }}>
          <label className="grid gap-1 text-sm"><span>{t(S.customer)}</span><input className="input" required maxLength={120} value={customer} onChange={e => setCustomer(e.target.value)} /></label>
          <button type="submit" className="btn" disabled={busy}>{t(S.make)}</button>
        </form>}
      </section>}
      {owner && o.rates && <RatesForm rates={o.rates} printers={o.printer_names ?? {}} materials={o.materials} onSaved={() => { setOut(undefined); reload() }} />}
    </div>
  )
}

function RatesForm({ rates, printers, materials, onSaved }: { rates: Rates; printers: Record<string, string>; materials: Options['materials']; onSaved: () => void }) {
  const toast = useToast()
  const [r, setR] = useState(rates)
  const save = () => void api('PUT', '/print3d/rates', r).then(() => { toast(t(S.saved)); onSaved() }).catch(e => toast.error(msg(e)))
  const input = (label: string, value: number | string, onChange: (v: string) => void, key: string) => (
    <label key={key} className="grid gap-1 text-sm"><span>{label}</span><input className="input w-40" type="number" min={0} step="0.01" required value={value} onChange={e => onChange(e.target.value)} /></label>)
  return (
    <form className="card grid gap-3" onSubmit={e => { e.preventDefault(); save() }} aria-label={t(S.rates)}>
      <h2 className="text-lg font-semibold">{t(S.rates)}</h2>
      <div className="flex flex-wrap gap-2">{(['target_margin_pct', 'labour_rate_hour', 'design_rate_hour', 'min_order_charge'] as const).map(k => input(t(S[k]), r[k], v => setR({ ...r, [k]: v }), k))}</div>
      <div className="flex flex-wrap gap-2">{Object.entries(r.price_per_kg).map(([k, v]) => input(fill(S.perKg, materials[k]?.name ?? k), v, x => setR({ ...r, price_per_kg: { ...r.price_per_kg, [k]: x } }), k))}</div>
      <div className="flex flex-wrap gap-2">{Object.entries(r.rate_hour).map(([k, v]) => input(fill(S.perHour, printers[k] ?? k), v, x => setR({ ...r, rate_hour: { ...r.rate_hour, [k]: x } }), k))}</div>
      <div><button type="submit" className="btn">{t(S.save)}</button></div>
    </form>
  )
}
