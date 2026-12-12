import { useState } from 'react'
import { api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's loyalty rules (src/api/customer.py checks them; db/batch_e.sql applies them to payments from now on).
export interface Reward { name: string; points: number }
interface Rules {
  enabled: boolean; points_per_rm: string; rm_per_point: string; min_redeem: number; points_per_order: number; expiry_months: number | null
  bonus: { item_key: string; points: number | string }[]; levels: { name: string; from_points: number | string; multiplier: string }[]; rewards: { name: string; points: number | string }[]
}

const S = {
  loyalty: { en: 'Loyalty points', ms: 'Mata ganjaran', zh: '积分', ta: 'விசுவாசப் புள்ளிகள்' },
  hint: { en: 'Customers earn points when you record their payments. Changes apply from now on; points already earned stay as they are. Redeeming takes the points off; give the discount or reward yourself.', ms: 'Pelanggan mendapat mata apabila anda merekod bayaran mereka. Perubahan berkuat kuasa mulai sekarang; mata yang sudah diperoleh tidak berubah. Penebusan menolak mata; berikan diskaun atau ganjaran sendiri.', zh: '记录客户付款时累积积分。修改仅从现在起生效，已获得的积分不变。兑换会扣除积分；折扣或奖励请您自行给予。', ta: 'நீங்கள் கட்டணத்தைப் பதிவு செய்யும்போது வாடிக்கையாளர் புள்ளி பெறுவார். மாற்றங்கள் இனிமேல்தான் பொருந்தும்; ஏற்கனவே பெற்ற புள்ளிகள் மாறாது. மீட்பு புள்ளிகளைக் கழிக்கும்; தள்ளுபடி அல்லது வெகுமதியை நீங்களே தாருங்கள்.' },
  on: { en: 'Use loyalty points', ms: 'Guna mata ganjaran', zh: '启用积分', ta: 'விசுவாசப் புள்ளிகளைப் பயன்படுத்து' },
  perRm: { en: 'Points per RM paid', ms: 'Mata bagi setiap RM dibayar', zh: '每支付 1 RM 获得积分', ta: 'செலுத்தும் ஒவ்வொரு RM க்கும் புள்ளிகள்' },
  perOrder: { en: 'Points per order (added with its first payment)', ms: 'Mata bagi setiap pesanan (ditambah bersama bayaran pertama)', zh: '每个订单积分（随首次付款发放）', ta: 'ஒவ்வொரு ஆர்டருக்கும் புள்ளிகள் (முதல் கட்டணத்துடன்)' },
  rmPer: { en: 'RM value of one point', ms: 'Nilai RM satu mata', zh: '每积分价值 (RM)', ta: 'ஒரு புள்ளியின் RM மதிப்பு' },
  minRedeem: { en: 'Fewest points to redeem', ms: 'Mata minimum untuk ditebus', zh: '最低兑换积分', ta: 'மீட்க குறைந்தபட்ச புள்ளிகள்' },
  expiry: { en: 'Points expire after (months, empty = never)', ms: 'Mata luput selepas (bulan, kosong = tidak luput)', zh: '积分有效期（月，留空为永久）', ta: 'புள்ளிகள் காலாவதியாகும் காலம் (மாதங்கள், வெற்று = இல்லை)' },
  bonus: { en: 'Bonus items (extra points once per order)', ms: 'Item bonus (mata tambahan sekali setiap pesanan)', zh: '奖励项目（每个订单一次额外积分）', ta: 'போனஸ் பொருட்கள் (ஒரு ஆர்டருக்கு ஒருமுறை கூடுதல் புள்ளி)' },
  itemKey: { en: 'Item key, as on your quotes', ms: 'Kod item, seperti pada sebut harga', zh: '项目代码（与报价单一致）', ta: 'பொருள் குறியீடு (மேற்கோளில் உள்ளபடி)' },
  levels: { en: 'Levels (points earned all along; earnings are multiplied)', ms: 'Tahap (mata terkumpul sepanjang masa; perolehan digandakan)', zh: '等级（按累计积分；获得积分乘以倍数）', ta: 'நிலைகள் (இதுவரை பெற்ற புள்ளிகள்; பெறுவது பெருக்கப்படும்)' },
  from: { en: 'From points', ms: 'Dari mata', zh: '起始积分', ta: 'தொடக்கப் புள்ளிகள்' }, times: { en: 'Multiply by', ms: 'Darab dengan', zh: '倍数', ta: 'பெருக்கல் காரணி' },
  rewards: { en: 'Rewards list', ms: 'Senarai ganjaran', zh: '奖励清单', ta: 'வெகுமதிப் பட்டியல்' },
  name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' }, points: { en: 'Points', ms: 'Mata', zh: '积分', ta: 'புள்ளிகள்' },
  add: { en: 'Add row', ms: 'Tambah baris', zh: '添加行', ta: 'வரிசை சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>

type Row = Record<string, string | number>
interface Col { key: string; label: Text; type: 'text' | 'number'; step?: number; min?: number; max?: number }

function Rows({ legend, cols, rows, set, max }: { legend: Text; cols: Col[]; rows: Row[]; set: (r: Row[]) => void; max: number }) {
  return (
    <fieldset className="grid gap-2"><legend className="text-sm font-semibold">{t(legend)}</legend>
      {rows.map((row, i) => <div key={i} className="flex flex-wrap items-end gap-2">
        {cols.map(c => <label key={c.key} className="grid gap-1 text-sm"><span>{t(c.label)}</span>
          <input className={c.type === 'number' ? 'input w-28' : 'input'} type={c.type} step={c.step} min={c.min} max={c.max} maxLength={c.type === 'text' ? c.max : undefined} required
            value={row[c.key]} onChange={e => set(rows.map((x, j) => (j === i ? { ...x, [c.key]: e.target.value } : x)))} /></label>)}
        <button type="button" className="btn btn-sm" onClick={() => set(rows.filter((_, j) => j !== i))}>{t(S.remove)}</button>
      </div>)}
      <div><button type="button" className="btn btn-sm" disabled={rows.length >= max} onClick={() => set([...rows, Object.fromEntries(cols.map(c => [c.key, '']))])}>{t(S.add)}</button></div>
    </fieldset>
  )
}

const num: Pick<Col, 'type' | 'step'> = { type: 'number', step: 1 }

function Form({ data, onSaved }: { data: Rules; onSaved: () => void }) {
  const toast = useToast()
  const [f, setF] = useState(data)
  const field = (key: 'points_per_rm' | 'points_per_order' | 'rm_per_point' | 'min_redeem' | 'expiry_months', label: Text, min: number, step: number, required = true) =>
    <label className="grid gap-1 text-sm"><span>{t(label)}</span><input className="input w-32" type="number" min={min} step={step} required={required} value={f[key] ?? ''} onChange={e => setF({ ...f, [key]: e.target.value })} /></label>
  const save = (e: React.FormEvent) => {
    e.preventDefault()
    // numbers stay as typed text where the server wants an exact decimal; it parses and checks every one
    void api('PUT', '/settings/loyalty', { ...f, expiry_months: f.expiry_months || null }).then(() => { toast(t(S.saved)); onSaved() }).catch(x => toast.error(msg(x)))
  }
  return (
    <form className="grid gap-3" onSubmit={save}>
      <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" className="size-5 accent-(--accent)" checked={f.enabled} onChange={e => setF({ ...f, enabled: e.target.checked })} />{t(S.on)}</label>
      {field('points_per_rm', S.perRm, 0, 0.01)}
      {field('points_per_order', S.perOrder, 0, 1)}
      {field('rm_per_point', S.rmPer, 0.0001, 0.0001)}
      {field('min_redeem', S.minRedeem, 1, 1)}
      {field('expiry_months', S.expiry, 1, 1, false)}
      <Rows legend={S.bonus} max={50} rows={f.bonus} set={r => setF({ ...f, bonus: r as Rules['bonus'] })} cols={[{ key: 'item_key', label: S.itemKey, type: 'text', max: 120 }, { key: 'points', label: S.points, min: 1, ...num }]} />
      <Rows legend={S.levels} max={10} rows={f.levels} set={r => setF({ ...f, levels: r as Rules['levels'] })} cols={[{ key: 'name', label: S.name, type: 'text', max: 40 }, { key: 'from_points', label: S.from, min: 0, ...num }, { key: 'multiplier', label: S.times, type: 'number', step: 0.01, min: 1, max: 10 }]} />
      <Rows legend={S.rewards} max={50} rows={f.rewards} set={r => setF({ ...f, rewards: r as Rules['rewards'] })} cols={[{ key: 'name', label: S.name, type: 'text', max: 120 }, { key: 'points', label: S.points, min: 1, ...num }]} />
      <div><button type="submit" className="btn">{t(S.save)}</button></div>
    </form>
  )
}

export function LoyaltyRulesCard() {
  useLang()
  const s = useFetch<Rules>('/settings/loyalty')
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(S.loyalty)}>
      <h2 className="text-lg font-semibold">{t(S.loyalty)}</h2><p className="text-muted text-sm">{t(S.hint)}</p>
      <Async s={s}>{s.data && <Form data={s.data} onSaved={s.reload} />}</Async>
    </section>
  )
}
