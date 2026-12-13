import { useEffect, useState } from 'react'
import { MOCK, api, can } from './api'
import { ActionError, useAction } from './ui'
import { t, useLang } from './i18n'
import { T, fill } from './Finance'

type Row = { n: number; name: string; phone: string; email: string; address: string; notes: string; errors: string[]; warnings: string[]; dup: { kind: string; with?: string; in_file?: number } | null }
type Prev = { rows: Row[]; truncated: boolean; max_rows: number; counts: { total: number; errors: number; duplicates: number } }
type Batch = { id: string; created_at: string; added: number; updated: number; skipped: number; undone_at: string | null; can_undo: boolean }
type Choice = 'skip' | 'update' | 'add'

const C = {
  h: T('Import customers', 'Import pelanggan', '导入客户', 'வாடிக்கையாளர்களை இறக்குமதி செய்'),
  hint: T('A CSV, Excel or phone-contacts (.vcf) file. Phone numbers are tidied to +60 form. Nothing is saved until you press Import, and an import can be undone for 24 hours.', 'Fail CSV, Excel atau kenalan telefon (.vcf). Nombor telefon dikemaskan ke bentuk +60. Tiada apa disimpan sehingga anda tekan Import, dan import boleh dibatalkan dalam 24 jam.', 'CSV、Excel 或手机通讯录（.vcf）文件。电话号码会整理为 +60 格式。按“导入”前不会保存任何内容，导入后 24 小时内可撤销。', 'CSV, Excel அல்லது தொலைபேசி தொடர்புகள் (.vcf) கோப்பு. எண்கள் +60 வடிவில் சீராக்கப்படும். இறக்குமதி அழுத்தும் வரை எதுவும் சேமிக்கப்படாது; 24 மணி நேரத்திற்குள் இறக்குமதியை மீட்டெடுக்கலாம்.'),
  file: T('File (up to 5 MB)', 'Fail (hingga 5 MB)', '文件（最大 5 MB）', 'கோப்பு (5 MB வரை)'),
  summary: T('{0} rows, {1} cannot be imported, {2} look like customers you already have.', '{0} baris, {1} tidak boleh diimport, {2} nampak seperti pelanggan sedia ada.', '共 {0} 行，{1} 行无法导入，{2} 行疑似已有客户。', '{0} வரிகள், {1} இறக்குமதி இயலாது, {2} ஏற்கனவே உள்ளவர்கள் போல.'),
  cut: T('Only the first {0} rows are read.', 'Hanya {0} baris pertama dibaca.', '仅读取前 {0} 行。', 'முதல் {0} வரிகள் மட்டும்.'),
  dupq: T('When a row matches an existing customer', 'Jika baris sama dengan pelanggan sedia ada', '遇到已有客户时', 'ஏற்கனவே உள்ள வாடிக்கையாளருடன் பொருந்தினால்'),
  skip: T('Skip it', 'Langkau', '跳过', 'தவிர்'), update: T('Update the existing one', 'Kemas kini yang sedia ada', '更新已有客户', 'உள்ளதைப் புதுப்பி'), add: T('Add it as a new customer', 'Tambah sebagai pelanggan baharu', '作为新客户添加', 'புதிய வாடிக்கையாளராகச் சேர்'),
  name: T('Name', 'Nama', '姓名', 'பெயர்'), phone: T('Phone', 'Telefon', '电话', 'தொலைபேசி'), email: T('Email', 'Emel', '邮箱', 'மின்னஞ்சல்'), note: T('Note', 'Nota', '备注', 'குறிப்பு'),
  same: T('same {0} as {1}', '{0} sama dengan {1}', '{0} 与 {1} 相同', '{0} {1} போலவே'), infile: T('repeated in this file (row {0})', 'berulang dalam fail ini (baris {0})', '文件中重复（第 {0} 行）', 'இந்தக் கோப்பில் மீண்டும் (வரி {0})'),
  go: T('Import {0} customers', 'Import {0} pelanggan', '导入 {0} 位客户', '{0} வாடிக்கையாளர்களை இறக்குமதி செய்'),
  done: T('{0} added, {1} updated, {2} skipped.', '{0} ditambah, {1} dikemas kini, {2} dilangkau.', '新增 {0}，更新 {1}，跳过 {2}。', '{0} சேர்க்கப்பட்டது, {1} புதுப்பிக்கப்பட்டது, {2} தவிர்க்கப்பட்டது.'),
  undo: T('Undo', 'Batal', '撤销', 'மீட்டெடு'), undone: T('Undone: {0} removed, {1} kept (they already have documents).', 'Dibatalkan: {0} dibuang, {1} dikekalkan (sudah ada dokumen).', '已撤销：移除 {0}，保留 {1}（已有单据）。', 'மீட்டெடுக்கப்பட்டது: {0} நீக்கம், {1} தக்கவைப்பு (ஆவணங்கள் உள்ளன).'),
  recent: T('Recent imports', 'Import terkini', '最近导入', 'சமீபத்திய இறக்குமதிகள்'),
}

export function ContactImport() {
  useLang()
  const a = useAction()
  const [prev, setPrev] = useState<Prev>()
  const [choice, setChoice] = useState<Choice>('skip')
  const [msg, setMsg] = useState<string>()
  const [recent, setRecent] = useState<Batch[]>([])
  const ok = !MOCK && can('manage_contacts')
  const load = () => { if (ok) void api<Batch[]>('GET', '/import/contacts').then(setRecent).catch(() => undefined) }
  useEffect(load, [ok]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!ok) return null
  const read = (file?: File) => {
    if (!file) return
    const f = new FormData(); f.set('file', file); setPrev(undefined); setMsg(undefined)
    void a.run(async () => { setPrev(await api<Prev>('POST', '/import/contacts/preview', f)) })
  }
  const usable = prev?.rows.filter(r => !r.errors.length) ?? []
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(C.h)}>
      <h2 className="text-lg font-semibold">{t(C.h)}</h2><p className="text-muted text-sm">{t(C.hint)}</p>
      <label className="grid gap-1 text-sm">{t(C.file)}<input type="file" accept=".csv,.xlsx,.vcf" className="input" onChange={e => read(e.target.files?.[0])} /></label>
      {prev && <>
        <p className="text-sm">{fill(C.summary, String(prev.counts.total), String(prev.counts.errors), String(prev.counts.duplicates))} {prev.truncated && fill(C.cut, String(prev.max_rows))}</p>
        {prev.counts.duplicates > 0 && <label className="grid gap-1 text-sm">{t(C.dupq)}
          <select className="input" value={choice} onChange={e => setChoice(e.target.value as Choice)}>{(['skip', 'update', 'add'] as const).map(k => <option key={k} value={k}>{t(C[k])}</option>)}</select></label>}
        <div className="max-h-72 overflow-auto"><table className="w-full text-sm"><thead><tr><th className="text-left">{t(C.name)}</th><th className="text-left">{t(C.phone)}</th><th className="text-left">{t(C.email)}</th><th className="text-left">{t(C.note)}</th></tr></thead>
          <tbody>{prev.rows.slice(0, 50).map(r => <tr key={r.n}><td>{r.name || '-'}</td><td className="tabular-nums">{r.phone}</td><td>{r.email}</td>
            <td className="text-muted">{[...r.errors, ...r.warnings, r.dup ? (r.dup.in_file ? fill(C.infile, String(r.dup.in_file)) : fill(C.same, r.dup.kind, r.dup.with ?? '')) : ''].filter(Boolean).join('; ')}</td></tr>)}</tbody></table></div>
        <div><button type="button" className="btn" disabled={a.busy || !usable.length} onClick={() => void a.run(async () => {
          const d = await api<{ added: number; updated: number; skipped: number }>('POST', '/import/contacts', { rows: prev.rows, on_duplicate: choice })
          setPrev(undefined); setMsg(fill(C.done, String(d.added), String(d.updated), String(d.skipped))); load() })}>{fill(C.go, String(usable.length))}</button></div>
      </>}
      {msg && <p role="status" className="text-sm">{msg}</p>}
      {recent.length > 0 && <div className="text-sm"><h3 className="font-semibold">{t(C.recent)}</h3><ul>{recent.map(b => <li key={b.id} className="flex flex-wrap items-center gap-2">
        <span className="tabular-nums">{b.created_at.slice(0, 16).replace('T', ' ')}</span><span>{fill(C.done, String(b.added), String(b.updated), String(b.skipped))}</span>
        {b.can_undo && <button type="button" className="btn" disabled={a.busy} onClick={() => void a.run(async () => {
          const d = await api<{ removed: number; kept: number }>('POST', `/import/contacts/${b.id}/undo`); setMsg(fill(C.undone, String(d.removed), String(d.kept))); load() })}>{t(C.undo)}</button>}</li>)}</ul></div>}
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  )
}
