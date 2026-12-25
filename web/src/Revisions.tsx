import { useState } from 'react'
import { api } from './api'
import type { Line } from './api'
import { Status, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Versions of a quote, what changed, and making a new version (src/api/quoting.py).
const S = {
  h: { en: 'Versions', ms: 'Versi', zh: '版本', ta: 'பதிப்புகள்' },
  revise: { en: 'Revise this quote', ms: 'Semak semula sebut harga ini', zh: '修订此报价', ta: 'மேற்கோளைத் திருத்து' },
  warn: { en: 'Saving makes a new draft. A quote already sent can then no longer be accepted.', ms: 'Menyimpan akan membuat draf baharu. Sebut harga yang sudah dihantar tidak boleh diterima lagi.', zh: '保存后生成新草稿。已发送的报价将不能再被接受。', ta: 'சேமித்தால் புதிய வரைவு உருவாகும். அனுப்பிய மேற்கோளை இனி ஏற்க முடியாது.' },
  desc: { en: 'Description', ms: 'Perihal', zh: '说明', ta: 'விவரம்' }, qty: { en: 'Qty', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' }, uom: { en: 'Unit', ms: 'Unit', zh: '单位', ta: 'அலகு' },
  price: { en: 'Unit price', ms: 'Harga seunit', zh: '单价', ta: 'அலகு விலை' }, disc: { en: 'Discount %', ms: 'Diskaun %', zh: '折扣 %', ta: 'தள்ளுபடி %' },
  add: { en: 'Add a line', ms: 'Tambah baris', zh: '添加行', ta: 'வரி சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  save: { en: 'Save new version', ms: 'Simpan versi baharu', zh: '保存新版本', ta: 'புதிய பதிப்பைச் சேமி' }, cancel: { en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து' },
  changed: { en: 'Changed from the version before', ms: 'Berubah daripada versi sebelumnya', zh: '与上一版本的差异', ta: 'முந்தைய பதிப்பிலிருந்து மாற்றங்கள்' },
  added: { en: 'Added', ms: 'Ditambah', zh: '新增', ta: 'சேர்க்கப்பட்டது' }, removed: { en: 'Removed', ms: 'Dibuang', zh: '删除', ta: 'நீக்கப்பட்டது' },
  cost: { en: 'Costs you, each', ms: 'Kos anda, seunit', zh: '您的单位成本', ta: 'உங்கள் செலவு, ஒன்றுக்கு' },
  total: { en: 'Total before tax', ms: 'Jumlah sebelum cukai', zh: '税前合计', ta: 'வரிக்கு முன் மொத்தம்' },
  none: { en: 'No line changes.', ms: 'Tiada perubahan baris.', zh: '明细无变化。', ta: 'வரி மாற்றம் இல்லை.' },
} satisfies Record<string, Text>
const NAMES: Record<string, Text> = { qty: S.qty, uom: S.uom, unit_price: S.price, discount_pct: S.disc }

interface Item { description: string; qty: string; uom: string; unit_price: string }
interface Data {
  versions: { id: string; doc_no: string; status: string; total: string }[]
  diff: { added: Item[]; removed: Item[]; changed: { description: string; changes: Record<string, [string | null, string | null]> }[] } | null
}
const CAN = ['draft', 'approved', 'sent', 'read', 'rejected', 'expired']
const num = (v: string | null) => (v == null ? '-' : /^-?\d+(\.\d+)?$/.test(v) ? String(Number(v)) : v)

export interface Row { id?: string; description: string; qty: string; uom: string; unit_price: string; discount_pct: string; unit_cost?: string }
export const blankRow = (): Row => ({ description: '', qty: '1', uom: 'pcs', unit_price: '', discount_pct: '' })
export const lineBody = (rows: Row[]) => rows.map(r => ({ ...r, discount_pct: r.discount_pct || null, unit_cost: r.unit_cost || undefined }))

/** The lines of a quote as boxes: a new version here, a quote typed by hand on the Quotes page. */
export function LineRows({ rows, setRows, cost }: { rows: Row[]; setRows: (r: Row[]) => void; cost?: boolean }) {
  const set = (i: number, p: Partial<Row>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...p } : r)))
  const input = (i: number, k: 'description' | 'qty' | 'uom' | 'unit_price' | 'discount_pct' | 'unit_cost', label: Text, cls: string, extra: React.InputHTMLAttributes<HTMLInputElement>) => (
    <label className={`grid gap-1 text-sm ${cls}`}><span>{t(label)}</span><input className="input" value={rows[i][k] ?? ''} onChange={e => set(i, { [k]: e.target.value })} {...extra} /></label>)
  const total = rows.reduce((n, r) => n + Number(r.qty) * Number(r.unit_price) * (1 - Number(r.discount_pct) / 100), 0)
  return (
    <>
          {rows.map((r, i) => (
            <div key={r.id ?? `new${i}`} className="flex flex-wrap items-end gap-2">
              {input(i, 'description', S.desc, 'grow', { required: true, maxLength: 500 })}
              {input(i, 'qty', S.qty, 'w-24', { required: true, type: 'number', min: 0.001, step: 'any' })}
              {input(i, 'uom', S.uom, 'w-20', { required: true, maxLength: 20 })}
              {input(i, 'unit_price', S.price, 'w-28', { required: true, type: 'number', min: 0, step: 'any' })}
              {input(i, 'discount_pct', S.disc, 'w-24', { type: 'number', min: 0, max: 90, step: '0.01' })}
              {cost && input(i, 'unit_cost', S.cost, 'w-40', { type: 'number', min: 0, step: 'any' })}
              <button type="button" className="btn" disabled={rows.length === 1} onClick={() => setRows(rows.filter((_, j) => j !== i))}>{t(S.remove)}</button>
            </div>))}
          <div className="flex flex-wrap items-center gap-3">
            <button type="button" className="btn" onClick={() => setRows([...rows, blankRow()])}>{t(S.add)}</button>
            <p className="text-sm">{t(S.total)}: <strong className="tabular-nums">{rm(String(Number.isFinite(total) ? total.toFixed(2) : 0))}</strong></p>
          </div>
    </>
  )
}

export function Revisions({ id, status, owner, lines }: { id: string; status: string; owner: boolean; lines: Line[] }) {
  useLang()
  const toast = useToast()
  const s = useFetch<Data>(`/documents/${id}/versions`)
  const [rows, setRows] = useState<Row[] | null>(null)
  const [busy, setBusy] = useState(false)
  const v = s.data
  if (!v) return null
  const latest = v.versions[v.versions.length - 1]?.id === id
  const canRevise = owner && latest && CAN.includes(status)
  if (!canRevise && v.versions.length < 2) return null
  const start = () => setRows(lines.filter(l => !l.is_header).map(l => ({ id: l.id, description: l.description, qty: String(Number(l.qty ?? 1)), uom: l.uom, unit_price: l.unit_price == null ? '' : String(Number(l.unit_price)), discount_pct: l.discount_pct == null ? '' : String(Number(l.discount_pct)) })))
  const save = () => {
    setBusy(true)
    void api<{ id: string }>('POST', `/documents/${id}/revise`, { lines: lineBody(rows!) })
      .then(r => { location.hash = `#/doc/${r.id}` }).catch(e => toast.error(msg(e))).finally(() => setBusy(false))
  }
  const d = v.diff
  return (
    <section className="card grid gap-3" aria-labelledby="rev-h">
      <h2 id="rev-h" className="text-lg font-semibold">{t(S.h)}</h2>
      {v.versions.length > 1 && <ul className="grid gap-1 text-sm">{v.versions.map(x => (
        <li key={x.id} className="flex flex-wrap items-center gap-2">
          {x.id === id ? <span className="font-semibold" aria-current="true">{x.doc_no}</span> : <a className="link" href={`#/doc/${x.id}`}>{x.doc_no}</a>}
          <Status v={x.status} /><span className="tabular-nums">{rm(x.total)}</span></li>))}</ul>}
      {d && <div className="grid gap-1 text-sm">
        <h3 className="font-semibold">{t(S.changed)}</h3>
        {d.added.length + d.removed.length + d.changed.length === 0 && <p className="text-muted">{t(S.none)}</p>}
        {d.added.map((x, i) => <p key={`a${i}`}>{t(S.added)}: {x.description} ({num(x.qty)} {x.uom} x {rm(x.unit_price)})</p>)}
        {d.removed.map((x, i) => <p key={`r${i}`}>{t(S.removed)}: <span className="line-through">{x.description}</span> ({num(x.qty)} {x.uom} x {rm(x.unit_price)})</p>)}
        {d.changed.map((x, i) => <p key={`c${i}`}>{x.description}: {Object.entries(x.changes).map(([k, [a, b]]) => `${t(NAMES[k])} ${num(a)} → ${num(b)}`).join(', ')}</p>)}
      </div>}
      {canRevise && !rows && <div><button type="button" className="btn" onClick={start}>{t(S.revise)}</button></div>}
      {canRevise && rows && (
        <form className="grid gap-3" onSubmit={e => { e.preventDefault(); save() }}>
          <p className="text-sm text-muted">{t(S.warn)}</p>
          <LineRows rows={rows} setRows={setRows} />
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn btn-primary" disabled={busy}>{t(S.save)}</button>
            <button type="button" className="btn" onClick={() => setRows(null)}>{t(S.cancel)}</button>
          </div>
        </form>)}
    </section>
  )
}
