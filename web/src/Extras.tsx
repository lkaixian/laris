import type { FormEvent } from 'react'
import { MOCK, api, getRole } from './api'
import { ActionError, rm, useAction, useFetch } from './ui'
import { t, useLang } from './i18n'
import { T, fill } from './Finance'

// Batch D screens (src/api/extras.py).
const A = {
  h: T('Approval levels', 'Peringkat kelulusan', '分级审批', 'ஒப்புதல் நிலைகள்'),
  hint: T('A quote of this amount or more needs the named person to sign off before it can be approved.', 'Sebut harga bernilai ini atau lebih perlu ditandatangani orang dinamakan sebelum diluluskan.', '达到此金额的报价须先由指定人员会签，才能批准。', 'இந்தத் தொகை அல்லது அதிகமான மேற்கோளுக்கு ஒப்புதலுக்கு முன் குறிப்பிட்டவர் கையொப்பம் தேவை.'),
  from: T('From (RM)', 'Dari (RM)', '起始金额 (RM)', 'தொடக்கம் (RM)'), who: T('Person', 'Orang', '人员', 'நபர்'), level: T('Level {0}', 'Peringkat {0}', '第 {0} 级', 'நிலை {0}'),
  save: T('Save levels', 'Simpan peringkat', '保存分级', 'நிலைகளைச் சேமி'), waiting: T('Waiting for your sign-off', 'Menunggu tandatangan anda', '等待您会签', 'உங்கள் கையொப்பத்துக்காகக் காத்திருக்கின்றன'),
  sign: T('Sign off', 'Tandatangan', '会签', 'கையொப்பமிடு'), hand: T('Hand your approvals to someone', 'Serahkan kelulusan anda', '委托他人审批', 'உங்கள் ஒப்புதலை ஒருவரிடம் ஒப்படை'),
  start: T('From date', 'Dari tarikh', '开始日期', 'தொடக்க நாள்'), end: T('To date', 'Hingga tarikh', '结束日期', 'முடிவு நாள்'), add: T('Delegate', 'Wakilkan', '委托', 'ஒப்படை'), remove: T('Remove', 'Buang', '删除', 'நீக்கு'),
}
interface Setup { approver: boolean; me?: string; levels: { level: number; min_total: string; user_id: string }[]; people: { id: string; name: string }[]
  delegations: { id: string; from_user: string; to_user: string; starts_on: string; ends_on: string }[]; pending: { id: string; doc_no: string; customer: string | null; total: string; level: number }[] }

export function Approvals() {
  useLang()
  const s = useFetch<Setup>(MOCK ? null : '/approvals/setup')
  const a = useAction()
  const d = s.data, owner = getRole() === 'owner'
  if (!d || !(owner || d.approver)) return null
  const act = (fn: () => Promise<unknown>) => void a.run(async () => { await fn(); s.reload() })
  const name = (id: string) => d.people.find(p => p.id === id)?.name ?? '?'
  const people = d.people.map(p => <option key={p.id} value={p.id}>{p.name}</option>)
  const saveLevels = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const levels = [1, 2, 3].flatMap(n => (f.get(`min${n}`) && f.get(`who${n}`) ? [{ min_total: f.get(`min${n}`), user_id: f.get(`who${n}`) }] : []))
    act(() => api('PUT', '/settings/approval-levels', { levels }))
  }
  const delegate = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    act(() => api('POST', '/approval-delegations', { to_user: f.get('to'), starts_on: f.get('start'), ends_on: f.get('end') }))
  }
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(A.h)}>
      <h2 className="text-lg font-semibold">{t(A.h)}</h2><p className="text-muted text-sm">{t(A.hint)}</p>
      {!!d.pending.length && <><h3 className="font-semibold">{t(A.waiting)}</h3><ul className="grid gap-2">{d.pending.map(p => (
        <li key={p.id} className="flex flex-wrap items-center gap-2 text-sm">
          <a className="link" href={`#/doc/${p.id}`}>{p.doc_no}</a> {p.customer} · {rm(p.total)} · {fill(A.level, String(p.level))}
          <button type="button" className="btn btn-sm" disabled={a.busy} onClick={() => act(() => api('POST', `/documents/${p.id}/signoff`))}>{t(A.sign)}</button>
        </li>))}</ul></>}
      {owner && <form onSubmit={saveLevels} className="grid gap-2" key={JSON.stringify(d.levels)}>
        {[1, 2, 3].map(n => <div key={n} className="flex flex-wrap items-end gap-3">
          <span className="text-sm">{fill(A.level, String(n))}</span>
          <label className="grid gap-1 text-sm">{t(A.from)}<input name={`min${n}`} className="input" inputMode="decimal" pattern="\d+(\.\d{1,2})?" defaultValue={d.levels[n - 1]?.min_total ?? ''} /></label>
          <label className="grid gap-1 text-sm">{t(A.who)}<select name={`who${n}`} className="input" defaultValue={d.levels[n - 1]?.user_id ?? ''}><option value="">-</option>{people}</select></label>
        </div>)}
        <div><button className="btn" disabled={a.busy}>{t(A.save)}</button></div>
      </form>}
      <h3 className="font-semibold">{t(A.hand)}</h3>
      <ul className="grid gap-1">{d.delegations.map(x => <li key={x.id} className="flex flex-wrap items-center gap-2 text-sm">{name(x.from_user)} → {name(x.to_user)}, {x.starts_on} - {x.ends_on}
        <button type="button" className="btn btn-sm" onClick={() => act(() => api('DELETE', `/approval-delegations/${x.id}`))}>{t(A.remove)}</button></li>)}</ul>
      <form onSubmit={delegate} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">{t(A.who)}<select name="to" className="input" required>{d.people.filter(p => p.id !== d.me).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label className="grid gap-1 text-sm">{t(A.start)}<input name="start" type="date" className="input" required /></label>
        <label className="grid gap-1 text-sm">{t(A.end)}<input name="end" type="date" className="input" required /></label>
        <button className="btn" disabled={a.busy}>{t(A.add)}</button>
      </form>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  )
}

const P = {
  h: T('Report by email', 'Laporan melalui e-mel', '邮件报告', 'மின்னஞ்சல் அறிக்கை'),
  hint: T('A PDF of sales, profit and money owed, sent to the owner\'s email after each week or month. Off unless you choose one.', 'PDF jualan, untung dan hutang pelanggan dihantar ke e-mel pemilik selepas setiap minggu atau bulan. Tutup melainkan anda pilih.', '每周或每月结束后，把销售、利润和应收款的 PDF 发到老板邮箱。默认关闭。', 'ஒவ்வொரு வாரம்/மாதம் முடிந்ததும் விற்பனை, லாபம், நிலுவை PDF உரிமையாளர் மின்னஞ்சலுக்கு. நீங்கள் தேர்ந்தெடுக்காவிட்டால் முடக்கம்.'),
  every: T('Send', 'Hantar', '发送频率', 'அனுப்பு'), off: T('Off', 'Tutup', '关闭', 'முடக்கு'), weekly: T('Every week', 'Setiap minggu', '每周', 'வாரந்தோறும்'), monthly: T('Every month', 'Setiap bulan', '每月', 'மாதந்தோறும்'),
}

export function ReportSchedule() {
  useLang()
  const s = useFetch<{ every: string | null }>(!MOCK && getRole() === 'owner' ? '/settings/pdf-report' : null)
  const a = useAction()
  if (!s.data) return null
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(P.h)}>
      <h2 className="text-lg font-semibold">{t(P.h)}</h2><p className="text-muted text-sm">{t(P.hint)}</p>
      <label className="grid gap-1 text-sm">{t(P.every)}
        <select className="input" value={s.data.every ?? ''} disabled={a.busy} onChange={e => { const v = e.target.value || null; void a.run(async () => { await api('PUT', '/settings/pdf-report', { every: v }); s.reload() }) }}>
          <option value="">{t(P.off)}</option><option value="weekly">{t(P.weekly)}</option><option value="monthly">{t(P.monthly)}</option>
        </select></label>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  )
}
