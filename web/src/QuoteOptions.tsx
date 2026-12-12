import { useState } from 'react'
import { api } from './api'
import type { QuoteOption } from './api'
import { msg, rm } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Better / best upgrades and add-ons the customer may pick on the accept link (src/api/quoting.py). Editable by the owner on a draft.
const S = {
  h: { en: 'Options and add-ons for the customer', ms: 'Pilihan dan tambahan untuk pelanggan', zh: '给客户的方案与附加项', ta: 'வாடிக்கையாளர் விருப்பங்கள்' },
  hint: { en: 'The quote as it stands is the basic choice. The price is what each one adds. The customer picks on the quote link.', ms: 'Sebut harga ini ialah pilihan asas. Harga ialah jumlah tambahan. Pelanggan memilih pada pautan sebut harga.', zh: '当前报价为基本方案。价格为额外增加的金额。客户在报价链接上选择。', ta: 'இந்த மேற்கோள் அடிப்படைத் தேர்வு. விலை என்பது கூடுதல் தொகை.' },
  tier: { en: 'Upgrade (pick one)', ms: 'Naik taraf (pilih satu)', zh: '升级方案（单选）', ta: 'மேம்பாடு (ஒன்று)' }, addon: { en: 'Add-on', ms: 'Tambahan', zh: '附加项', ta: 'கூடுதல்' },
  kind: { en: 'Type', ms: 'Jenis', zh: '类型', ta: 'வகை' }, name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' }, details: { en: 'What it includes', ms: 'Apa yang termasuk', zh: '包含内容', ta: 'உள்ளடக்கம்' },
  price: { en: 'Adds (RM)', ms: 'Tambah (RM)', zh: '加价 (RM)', ta: 'கூடுதல் (RM)' }, add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  save: { en: 'Save options', ms: 'Simpan pilihan', zh: '保存方案', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
} satisfies Record<string, Text>

export function QuoteOptions({ id, editable, saved, onSaved }: { id: string; editable: boolean; saved: QuoteOption[]; onSaved: () => void }) {
  useLang()
  const toast = useToast()
  const [rows, setRows] = useState<QuoteOption[]>(saved)
  if (!editable && saved.length === 0) return null
  const set = (i: number, p: Partial<QuoteOption>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...p } : r)))
  const save = () => void api('PUT', `/documents/${id}/options`, { options: rows.map(({ id: _, ...r }) => r) })
    .then(() => { toast(t(S.saved)); onSaved() }).catch(e => toast.error(msg(e)))
  return (
    <section className="card grid gap-3" aria-labelledby="qo-h">
      <h2 id="qo-h" className="text-lg font-semibold">{t(S.h)}</h2>
      {!editable ? <ul className="grid gap-1 text-sm">{saved.map(o => <li key={o.id}>{t(S[o.kind])}: <span className="font-semibold">{o.name}</span> {o.details} (+{rm(o.price)})</li>)}</ul> : (
        <form className="grid gap-2" onSubmit={e => { e.preventDefault(); save() }}>
          <p className="text-sm text-muted">{t(S.hint)}</p>
          {rows.map((o, i) => (
            <div key={i} className="flex flex-wrap items-end gap-2">
              <label className="grid gap-1 text-sm"><span>{t(S.kind)}</span><select className="input" value={o.kind} onChange={e => set(i, { kind: e.target.value as QuoteOption['kind'] })}><option value="tier">{t(S.tier)}</option><option value="addon">{t(S.addon)}</option></select></label>
              <label className="grid gap-1 text-sm"><span>{t(S.name)}</span><input className="input" required maxLength={80} value={o.name} onChange={e => set(i, { name: e.target.value })} /></label>
              <label className="grid grow gap-1 text-sm"><span>{t(S.details)}</span><input className="input" maxLength={300} value={o.details} onChange={e => set(i, { details: e.target.value })} /></label>
              <label className="grid gap-1 text-sm"><span>{t(S.price)}</span><input className="input w-28" type="number" min={0} step="0.01" required value={o.price} onChange={e => set(i, { price: e.target.value })} /></label>
              <button type="button" className="btn" aria-label={`${t(S.remove)} ${o.name}`} onClick={() => setRows(rows.filter((_, j) => j !== i))}>{t(S.remove)}</button>
            </div>))}
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn" disabled={rows.length >= 12} onClick={() => setRows([...rows, { kind: 'addon', name: '', details: '', price: '' }])}>{t(S.add)}</button>
            <button type="submit" className="btn">{t(S.save)}</button>
          </div>
        </form>)}
    </section>
  )
}
