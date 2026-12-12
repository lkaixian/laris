import { useState } from 'react'
import { MOCK, api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Discount on a draft quote, with a limit per staff role; anything above waits for the owner (src/api/quoting.py).
const S = {
  h: { en: 'Discount', ms: 'Diskaun', zh: '折扣', ta: 'தள்ளுபடி' },
  limit: { en: 'You can give up to {0}% yourself. More goes to the owner.', ms: 'Anda boleh beri sehingga {0}%. Lebih daripada itu perlu kelulusan pemilik.', zh: '您最多可给 {0}%，超过需老板批准。', ta: 'நீங்கள் {0}% வரை தரலாம். அதற்கு மேல் உரிமையாளர் ஒப்புதல்.' },
  pct: { en: 'Discount (%)', ms: 'Diskaun (%)', zh: '折扣 (%)', ta: 'தள்ளுபடி (%)' }, why: { en: 'Reason (optional)', ms: 'Sebab (pilihan)', zh: '原因（可选）', ta: 'காரணம்' },
  apply: { en: 'Apply to every line', ms: 'Guna pada setiap baris', zh: '应用到所有行', ta: 'எல்லா வரிகளுக்கும்' },
  applied: { en: 'Discount applied.', ms: 'Diskaun digunakan.', zh: '折扣已应用。', ta: 'தள்ளுபடி பயன்படுத்தப்பட்டது.' },
  sent: { en: 'Sent to the owner to approve.', ms: 'Dihantar kepada pemilik untuk diluluskan.', zh: '已提交老板审批。', ta: 'உரிமையாளர் ஒப்புதலுக்கு அனுப்பப்பட்டது.' },
  waiting: { en: '{0} asks for {1}% discount.', ms: '{0} memohon diskaun {1}%.', zh: '{0} 申请 {1}% 折扣。', ta: '{0} {1}% தள்ளுபடி கேட்கிறார்.' },
  yes: { en: 'Approve', ms: 'Luluskan', zh: '批准', ta: 'ஒப்புதல்' }, no: { en: 'Refuse', ms: 'Tolak', zh: '拒绝', ta: 'மறு' },
  limitsH: { en: 'Discount limits by role', ms: 'Had diskaun mengikut peranan', zh: '各角色折扣上限', ta: 'பங்கு வாரியான தள்ளுபடி வரம்பு' },
  limitsHint: { en: 'The most each role may give without you. A discount below your margin floor always needs you.', ms: 'Had setiap peranan tanpa anda. Diskaun di bawah margin minimum sentiasa memerlukan anda.', zh: '各角色无需您批准的最高折扣。低于最低利润率的折扣始终需要您批准。', ta: 'உங்கள் ஒப்புதலின்றி ஒவ்வொரு பங்கும் தரக்கூடிய அதிகபட்சம்.' },
  save: { en: 'Save limits', ms: 'Simpan had', zh: '保存上限', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
} satisfies Record<string, Text>

export function DiscountPanel({ id, owner, onChanged }: { id: string; owner: boolean; onChanged: () => void }) {
  useLang()
  const toast = useToast()
  const s = useFetch<{ limit: string | null; request: { pct: string; reason: string; name: string } | null }>(`/documents/${id}/discount`)
  const [pct, setPct] = useState('')
  const [reason, setReason] = useState('')
  const d = s.data
  if (!d) return null
  const done = (text: Text) => { toast(t(text)); s.reload(); onChanged() }
  const apply = () => void api<{ status: string }>('POST', `/documents/${id}/discount`, { pct, reason }).then(r => done(r.status === 'applied' ? S.applied : S.sent)).catch(e => toast.error(msg(e)))
  const decide = (approve: boolean) => void api('POST', `/documents/${id}/discount/decide`, { approve }).then(() => done(S.saved)).catch(e => toast.error(msg(e)))
  return (
    <section className="card grid gap-2" aria-labelledby="dsc-h">
      <h2 id="dsc-h" className="text-lg font-semibold">{t(S.h)}</h2>
      {d.request && <p className="flex flex-wrap items-center gap-2" role="status">{t(S.waiting).replace('{0}', d.request.name).replace('{1}', String(Number(d.request.pct)))} {d.request.reason}
        {owner && <><button type="button" className="btn btn-primary" onClick={() => decide(true)}>{t(S.yes)}</button><button type="button" className="btn" onClick={() => decide(false)}>{t(S.no)}</button></>}</p>}
      {d.limit != null && <p className="text-sm text-muted">{t(S.limit).replace('{0}', String(Number(d.limit)))}</p>}
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); apply() }}>
        <label className="grid gap-1 text-sm"><span>{t(S.pct)}</span><input className="input w-28" type="number" min={0} max={90} step="0.01" required value={pct} onChange={e => setPct(e.target.value)} /></label>
        <label className="grid grow gap-1 text-sm"><span>{t(S.why)}</span><input className="input" maxLength={200} value={reason} onChange={e => setReason(e.target.value)} /></label>
        <button type="submit" className="btn">{t(S.apply)}</button>
      </form>
    </section>
  )
}

export function DiscountLimits() {
  useLang()
  const toast = useToast()
  const s = useFetch<{ id: string; name: string; max_discount_pct: string }[]>(MOCK ? null : '/settings/discount-limits')
  const [edit, setEdit] = useState<Record<string, string>>({})
  if (MOCK || !s.data) return null
  const save = () => void api('PUT', '/settings/discount-limits', { limits: edit }).then(() => { toast(t(S.saved)); setEdit({}); s.reload() }).catch(e => toast.error(msg(e)))
  return (
    <form className="card mt-4 grid gap-2" onSubmit={e => { e.preventDefault(); save() }} aria-label={t(S.limitsH)}>
      <h2 className="text-lg font-semibold">{t(S.limitsH)}</h2>
      <p className="text-sm text-muted">{t(S.limitsHint)}</p>
      {s.data.map(r => <label key={r.id} className="flex items-center gap-2 text-sm"><span className="w-40">{r.name}</span>
        <input className="input w-24" type="number" min={0} max={90} step="0.01" value={edit[r.id] ?? String(Number(r.max_discount_pct))} onChange={e => setEdit({ ...edit, [r.id]: e.target.value })} />%</label>)}
      <div><button type="submit" className="btn" disabled={!Object.keys(edit).length}>{t(S.save)}</button></div>
    </form>
  )
}
