import { useEffect, useState } from 'react'
import { api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// This customer's loyalty tier and own prices; the rules engine uses them for their next quote (src/api/quoting.py, owner).
const S = {
  h: { en: 'Prices for this customer', ms: 'Harga untuk pelanggan ini', zh: '此客户的价格', ta: 'இந்த வாடிக்கையாளருக்கான விலை' },
  tier: { en: 'Loyalty tier', ms: 'Peringkat kesetiaan', zh: '会员等级', ta: 'விசுவாச நிலை' }, none: { en: 'None', ms: 'Tiada', zh: '无', ta: 'இல்லை' },
  product: { en: 'Product', ms: 'Produk', zh: '产品', ta: 'பொருள்' }, price: { en: 'Their price (RM)', ms: 'Harga mereka (RM)', zh: '客户价 (RM)', ta: 'அவர்களின் விலை (RM)' },
  add: { en: 'Add a price', ms: 'Tambah harga', zh: '添加价格', ta: 'விலை சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
} satisfies Record<string, Text>
interface Data { tier: string | null; prices: Record<string, string>; tiers: { name: string; discount_pct: string }[]; products: { key: string; name: string }[] }

export function CustomerPricing({ id }: { id: string }) {
  useLang()
  const toast = useToast()
  const s = useFetch<Data>(`/customers/${id}/prices`)
  const [tier, setTier] = useState('')
  const [rows, setRows] = useState<[string, string][]>([])
  useEffect(() => { if (s.data) { setTier(s.data.tier ?? ''); setRows(Object.entries(s.data.prices)) } }, [s.data])
  const d = s.data
  if (!d) return null
  const save = () => void api('PUT', `/customers/${id}/prices`, { tier: tier || null, prices: Object.fromEntries(rows) }).then(() => toast(t(S.saved))).catch(e => toast.error(msg(e)))
  return (
    <form className="mt-4 grid gap-2 border-t border-soft pt-3" onSubmit={e => { e.preventDefault(); save() }} aria-label={t(S.h)}>
      <h3 className="font-semibold">{t(S.h)}</h3>
      <label className="grid gap-1 text-sm"><span>{t(S.tier)}</span>
        <select className="input" value={tier} onChange={e => setTier(e.target.value)}><option value="">{t(S.none)}</option>{d.tiers.map(x => <option key={x.name} value={x.name}>{x.name} ({Number(x.discount_pct)}%)</option>)}</select></label>
      {rows.map(([k, v], i) => (
        <div key={i} className="flex flex-wrap items-end gap-2">
          <label className="grid gap-1 text-sm"><span>{t(S.product)}</span><select className="input" value={k} onChange={e => setRows(rows.map((r, j) => (j === i ? [e.target.value, v] : r)))}>{d.products.map(p => <option key={p.key} value={p.key}>{p.name}</option>)}</select></label>
          <label className="grid gap-1 text-sm"><span>{t(S.price)}</span><input className="input w-28" type="number" min={0} step="0.01" required value={v} onChange={e => setRows(rows.map((r, j) => (j === i ? [k, e.target.value] : r)))} /></label>
          <button type="button" className="btn" onClick={() => setRows(rows.filter((_, j) => j !== i))}>{t(S.remove)}</button>
        </div>))}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" onClick={() => { const next = d.products.find(p => !rows.some(r => r[0] === p.key)); if (next) setRows([...rows, [next.key, '']]) }}>{t(S.add)}</button>
        <button type="submit" className="btn">{t(S.save)}</button>
      </div>
    </form>
  )
}
