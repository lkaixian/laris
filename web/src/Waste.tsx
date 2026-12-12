import { useState } from 'react'
import { api, can } from './api'
import { Async, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Waste log and its totals by reason (src/api/ops.py). Cost fields only exist for people who may see costs; the server enforces it.
const S = {
  h: { en: 'Waste, last 30 days', ms: 'Bahan terbuang, 30 hari lepas', zh: '损耗（最近 30 天）', ta: 'வீணானவை (30 நாள்)' },
  item: { en: 'Item', ms: 'Item', zh: '物品', ta: 'பொருள்' }, qty: { en: 'Quantity', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' }, uom: { en: 'Unit', ms: 'Unit', zh: '单位', ta: 'அலகு' },
  reason: { en: 'Reason', ms: 'Sebab', zh: '原因', ta: 'காரணம்' }, cost: { en: 'Cost (RM)', ms: 'Kos (RM)', zh: '成本 (RM)', ta: 'செலவு (RM)' }, entries: { en: 'Entries', ms: 'Rekod', zh: '条数', ta: 'பதிவுகள்' },
  add: { en: 'Record', ms: 'Rekod', zh: '记录', ta: 'பதிவு செய்' }, none: { en: 'Nothing recorded.', ms: 'Tiada rekod.', zh: '暂无记录。', ta: 'பதிவு இல்லை.' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  error: { en: 'Mistake', ms: 'Kesilapan', zh: '失误', ta: 'தவறு' }, damaged: { en: 'Damaged', ms: 'Rosak', zh: '损坏', ta: 'சேதம்' }, expired: { en: 'Expired', ms: 'Luput', zh: '过期', ta: 'காலாவதி' },
  offcut: { en: 'Offcut', ms: 'Sisa potongan', zh: '边角料', ta: 'வெட்டுக் கழிவு' }, rework: { en: 'Rework', ms: 'Kerja semula', zh: '返工', ta: 'மறுவேலை' }, other: { en: 'Other', ms: 'Lain-lain', zh: '其他', ta: 'மற்றவை' },
} satisfies Record<string, Text>
const REASONS = ['error', 'damaged', 'expired', 'offcut', 'rework', 'other'] as const
type Reason = (typeof REASONS)[number]
const blank = { item: '', qty: '', uom: 'pcs', reason: 'error' as Reason, cost: '' }

export function Waste({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<{ by_reason: { reason: Reason; entries: number; cost?: string | null }[]; entries: { id: string; wasted_on: string; item: string; qty: string; uom: string; reason: Reason; cost?: string | null }[] }>('/waste')
  const toast = useToast()
  const [f, setF] = useState(blank)
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  const field = (k: 'item' | 'qty' | 'uom' | 'cost', extra: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label className="grid gap-1 text-sm"><span>{t(S[k])}</span><input className={`input ${k === 'item' ? '' : 'w-28'}`} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} {...extra} /></label>)
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', '/waste', { ...f, cost: f.cost || null }).then(() => setF(blank))) }}>
        {field('item', { required: true, maxLength: 160 })}{field('qty', { required: true, type: 'number', min: 0.001, step: 'any' })}{field('uom', { required: true, maxLength: 20 })}
        <label className="grid gap-1 text-sm"><span>{t(S.reason)}</span><select className="input" value={f.reason} onChange={e => setF({ ...f, reason: e.target.value as Reason })}>{REASONS.map(r => <option key={r} value={r}>{t(S[r])}</option>)}</select></label>
        {can('view_costs') && field('cost', { type: 'number', min: 0, step: '0.01' })}
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
      <Async s={s}>{s.data && (s.data.entries.length === 0 ? <p className="text-muted">{t(S.none)}</p> : <>
        <p className="text-sm">{s.data.by_reason.map(r => `${t(S[r.reason])}: ${r.entries}${r.cost ? ` (${rm(r.cost)})` : ''}`).join(' · ')}</p>
        <ul className="grid gap-1 text-sm">{s.data.entries.map(x => <li key={x.id} className="flex flex-wrap items-center gap-2"><span className="tabular-nums">{x.wasted_on}</span><span className="font-semibold">{x.item}</span>
          <span>{x.qty} {x.uom}</span><span className="text-muted">{t(S[x.reason])}</span>{x.cost && <span>{rm(x.cost)}</span>}
          {owner && <button type="button" className="btn" aria-label={`${t(S.remove)} ${x.item}`} onClick={() => void go(api('DELETE', `/waste/${x.id}`))}>{t(S.remove)}</button>}</li>)}</ul>
      </>)}</Async>
    </section>
  )
}
