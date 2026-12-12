import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { ConfirmDialog } from './kit'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Licences and permits to renew (src/api/ops.py, owner). The server emails the owner 60, 30 and 7 days before and on the day.
const S = {
  h: { en: 'Licences and permits', ms: 'Lesen dan permit', zh: '执照与许可证', ta: 'உரிமங்கள், அனுமதிகள்' },
  hint: { en: 'You are emailed 60, 30 and 7 days before each expires, and on the day.', ms: 'Anda menerima e-mel 60, 30 dan 7 hari sebelum tamat, serta pada hari itu.', zh: '到期前 60、30、7 天及当天会发邮件提醒您。', ta: 'காலாவதிக்கு 60, 30, 7 நாள் முன்பும் அன்றும் மின்னஞ்சல் வரும்.' },
  name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' }, number: { en: 'Number (optional)', ms: 'Nombor (pilihan)', zh: '编号（可选）', ta: 'எண் (விருப்பம்)' },
  expires: { en: 'Expires on', ms: 'Tamat pada', zh: '到期日', ta: 'காலாவதி' }, add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  sure: { en: 'Remove {0}?', ms: 'Buang {0}?', zh: '删除{0}？', ta: '{0} ஐ நீக்கவா?' },
  sureBody: { en: 'You will no longer be reminded before it expires.', ms: 'Anda tidak lagi akan diingatkan sebelum ia tamat.', zh: '到期前将不再提醒您。', ta: 'காலாவதிக்கு முன் இனி நினைவூட்டல் வராது.' },
  left: { en: '{0} days left', ms: '{0} hari lagi', zh: '剩余 {0} 天', ta: '{0} நாள் உள்ளது' }, over: { en: 'Expired', ms: 'Sudah tamat', zh: '已过期', ta: 'காலாவதியானது' },
} satisfies Record<string, Text>
interface Permit { id: string; name: string; number: string | null; expires_on: string; days_left: number }

export function PermitsCard() {
  useLang()
  const s = useFetch<Permit[]>('/permits')
  const toast = useToast()
  const [f, setF] = useState({ name: '', number: '', expires_on: '' })
  const [drop, setDrop] = useState<Permit>()
  const go = (p: Promise<unknown>) => p.then(() => s.reload()).catch(e => toast.error(msg(e)))
  if (MOCK) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="permit-h">
      <h2 id="permit-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s} empty={false}>{!!s.data?.length && <ul className="grid gap-2 text-sm">{s.data.map(p => (
        <li key={p.id} className="flex flex-wrap items-center gap-2"><span className="font-semibold">{p.name}</span><span className="text-muted">{p.number}</span><span className="tabular-nums">{p.expires_on}</span>
          <span className={p.days_left <= 30 ? 'text-warn' : 'text-muted'}>{p.days_left < 0 ? t(S.over) : t(S.left).replace('{0}', String(p.days_left))}</span>
          <button type="button" className="btn" aria-label={`${t(S.remove)} ${p.name}`} onClick={() => setDrop(p)}>{t(S.remove)}</button></li>))}</ul>}</Async>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', '/permits', { ...f, number: f.number || null }).then(() => setF({ name: '', number: '', expires_on: '' }))) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.name)}</span><input required className="input" maxLength={120} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.number)}</span><input className="input" maxLength={60} value={f.number} onChange={e => setF({ ...f, number: e.target.value })} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.expires)}</span><input required type="date" className="input" value={f.expires_on} onChange={e => setF({ ...f, expires_on: e.target.value })} /></label>
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
      <ConfirmDialog open={!!drop} danger title={t(S.sure).replace('{0}', drop?.name ?? '')} body={t(S.sureBody)} confirmLabel={t(S.remove)} onCancel={() => setDrop(undefined)}
        onConfirm={() => { if (drop) void go(api('DELETE', `/permits/${drop.id}`)); setDrop(undefined) }} />
    </section>
  )
}
