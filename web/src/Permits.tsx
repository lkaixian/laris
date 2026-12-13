import { useRef, useState } from 'react'
import { MOCK, api, download } from './api'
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
  type: { en: 'Document type', ms: 'Jenis dokumen', zh: '文件类型', ta: 'ஆவண வகை' }, noExp: { en: 'No expiry', ms: 'Tiada tarikh tamat', zh: '无到期日', ta: 'காலாவதி இல்லை' },
  expOpt: { en: 'Expires on (leave empty if it does not expire)', ms: 'Tamat pada (kosongkan jika tidak tamat)', zh: '到期日（不会到期则留空）', ta: 'காலாவதி (இல்லையெனில் காலி)' },
  file: { en: 'Attach file (PDF, PNG or JPEG, 2 MB)', ms: 'Lampirkan fail (PDF, PNG atau JPEG, 2 MB)', zh: '附加文件（PDF、PNG 或 JPEG，2 MB）', ta: 'கோப்பை இணை (PDF, PNG, JPEG, 2 MB)' }, download: { en: 'Download file', ms: 'Muat turun fail', zh: '下载文件', ta: 'கோப்பைப் பதிவிறக்கு' },
  dropFile: { en: 'Remove file', ms: 'Buang fail', zh: '删除文件', ta: 'கோப்பை நீக்கு' }, ownerOnly: { en: 'Only you can open the file. A buyer sees the type and whether it is valid, never the file.', ms: 'Hanya anda boleh membuka fail. Pembeli melihat jenis dan sama ada ia sah, tidak pernah failnya.', zh: '只有您能打开文件。买家只能看到类型和是否有效，看不到文件。', ta: 'கோப்பை நீங்கள் மட்டுமே திறக்க முடியும்.' },
  left: { en: '{0} days left', ms: '{0} hari lagi', zh: '剩余 {0} 天', ta: '{0} நாள் உள்ளது' }, over: { en: 'Expired', ms: 'Sudah tamat', zh: '已过期', ta: 'காலாவதியானது' },
} satisfies Record<string, Text>
const TYPES: [string, Text][] = [['ssm_certificate', { en: 'SSM certificate', ms: 'Sijil SSM', zh: 'SSM 证书', ta: 'SSM சான்றிதழ்' }], ['sst_registration', { en: 'SST registration', ms: 'Pendaftaran SST', zh: 'SST 注册', ta: 'SST பதிவு' }],
  ['bank_letter', { en: 'Bank confirmation letter', ms: 'Surat pengesahan bank', zh: '银行确认函', ta: 'வங்கி உறுதிக் கடிதம்' }], ['insurance', { en: 'Insurance', ms: 'Insurans', zh: '保险', ta: 'காப்பீடு' }],
  ['iso_certificate', { en: 'ISO certificate', ms: 'Sijil ISO', zh: 'ISO 证书', ta: 'ISO சான்றிதழ்' }], ['safety_certificate', { en: 'Safety certificate', ms: 'Sijil keselamatan', zh: '安全证书', ta: 'பாதுகாப்புச் சான்றிதழ்' }],
  ['other', { en: 'Other (licence, permit, other document)', ms: 'Lain-lain (lesen, permit, dokumen lain)', zh: '其他（执照、许可证、其他文件）', ta: 'மற்றவை' }]]
interface Permit { id: string; name: string; number: string | null; expires_on: string | null; days_left: number | null; doc_type: string; file_name: string | null }

export function PermitsCard() {
  useLang()
  const s = useFetch<Permit[]>('/permits')
  const toast = useToast()
  const [f, setF] = useState({ name: '', number: '', expires_on: '', doc_type: 'other' })
  const pick = useRef<HTMLInputElement>(null)
  const up = useRef<string>('')
  const [drop, setDrop] = useState<Permit>()
  const go = (p: Promise<unknown>) => p.then(() => s.reload()).catch(e => toast.error(msg(e)))
  if (MOCK) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="permit-h">
      <h2 id="permit-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s} empty={false}>{!!s.data?.length && <ul className="grid gap-2 text-sm">{s.data.map(p => (
        <li key={p.id} className="flex flex-wrap items-center gap-2"><span className="font-semibold">{p.name}</span><span className="text-muted">{p.number}</span><span className="chip">{t(TYPES.find(x => x[0] === p.doc_type)?.[1] ?? S.noExp)}</span><span className="tabular-nums">{p.expires_on}</span>
          <span className={p.days_left != null && p.days_left <= 30 ? 'text-warn' : 'text-muted'}>{p.days_left == null ? t(S.noExp) : p.days_left < 0 ? t(S.over) : t(S.left).replace('{0}', String(p.days_left))}</span>
          {p.file_name ? <><button type="button" className="btn" onClick={() => void download(`/permits/${p.id}/file`, p.file_name ?? 'document').catch(x => toast.error(msg(x)))}>{t(S.download)}</button><button type="button" className="btn" onClick={() => void go(api('DELETE', `/permits/${p.id}/file`))}>{t(S.dropFile)}</button></>
            : <button type="button" className="btn" onClick={() => { up.current = p.id; pick.current?.click() }}>{t(S.file)}</button>}
          <button type="button" className="btn" aria-label={`${t(S.remove)} ${p.name}`} onClick={() => setDrop(p)}>{t(S.remove)}</button></li>))}</ul>}</Async>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', '/permits', { ...f, number: f.number || null, expires_on: f.expires_on || null }).then(() => setF({ name: '', number: '', expires_on: '', doc_type: 'other' }))) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.name)}</span><input required className="input" maxLength={120} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.number)}</span><input className="input" maxLength={60} value={f.number} onChange={e => setF({ ...f, number: e.target.value })} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.type)}</span><select className="input" value={f.doc_type} onChange={e => setF({ ...f, doc_type: e.target.value })}>{TYPES.map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></label>
        <label className="grid gap-1 text-sm"><span>{t(S.expOpt)}</span><input type="date" className="input" value={f.expires_on} onChange={e => setF({ ...f, expires_on: e.target.value })} /></label>
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
      <p className="text-sm text-muted">{t(S.ownerOnly)}</p>
      <input ref={pick} type="file" accept="application/pdf,image/png,image/jpeg" className="sr-only" aria-label={t(S.file)} onChange={e => { const x = e.target.files?.[0]; e.target.value = ''; if (x) { const fd = new FormData(); fd.append('file', x); void go(api('POST', `/permits/${up.current}/file`, fd)) } }} />
      <ConfirmDialog open={!!drop} danger title={t(S.sure).replace('{0}', drop?.name ?? '')} body={t(S.sureBody)} confirmLabel={t(S.remove)} onCancel={() => setDrop(undefined)}
        onConfirm={() => { if (drop) void go(api('DELETE', `/permits/${drop.id}`)); setDrop(undefined) }} />
    </section>
  )
}
