import { useState } from 'react'
import type { FormEvent } from 'react'
import { MOCK, api, can, getRole } from './api'
import { ActionError, rm, useAction, useFetch, PageSetup } from './ui'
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

export function Approvals({ part }: { part: 'waiting' | 'setup' }) {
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
  if (part === 'waiting') return d.pending.length ? (
    <section className="card mb-4 grid gap-3" aria-label={t(A.waiting)}>
      <h2 className="text-md font-semibold">{t(A.waiting)}</h2><ul className="grid gap-2">{d.pending.map(p => (
        <li key={p.id} className="flex flex-wrap items-center gap-2 text-sm">
          <a className="link" href={`#/doc/${p.id}`}>{p.doc_no}</a> {p.customer} · {rm(p.total)} · {fill(A.level, String(p.level))}
          <button type="button" className="btn btn-sm" disabled={a.busy} onClick={() => act(() => api('POST', `/documents/${p.id}/signoff`))}>{t(A.sign)}</button>
        </li>))}</ul>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  ) : null
  return (
    <PageSetup title={t(A.h)} hint={t(A.hint)}>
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
    </PageSetup>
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
    <PageSetup title={t(P.h)} hint={t(P.hint)} icon="clock">
      <label className="grid gap-1 text-sm">{t(P.every)}
        <select className="input" value={s.data.every ?? ''} disabled={a.busy} onChange={e => { const v = e.target.value || null; void a.run(async () => { await api('PUT', '/settings/pdf-report', { every: v }); s.reload() }) }}>
          <option value="">{t(P.off)}</option><option value="weekly">{t(P.weekly)}</option><option value="monthly">{t(P.monthly)}</option>
        </select></label>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </PageSetup>
  )
}

const I = {
  h: T('Import a price list', 'Import senarai harga', '导入价目表', 'விலைப் பட்டியலை இறக்குமதி செய்'),
  hint: T('A supplier\'s CSV or Excel list. Match the columns, check the preview, then import. It waits for review like any supplier document; no price is used before that.', 'Senarai CSV atau Excel pembekal. Padankan lajur, semak pratonton, kemudian import. Ia menunggu semakan seperti dokumen pembekal lain.', '供应商的 CSV 或 Excel 价目表。匹配列、核对预览后导入；与其他供应商单据一样需审核后价格才生效。', 'சப்ளையரின் CSV/Excel பட்டியல். நெடுவரிசைகளைப் பொருத்தி, முன்னோட்டம் பார்த்து இறக்குமதி செய்யவும். மதிப்பாய்வுக்குப் பிறகே விலை பயன்படும்.'),
  file: T('File (up to 2 MB)', 'Fail (hingga 2 MB)', '文件（最大 2 MB）', 'கோப்பு (2 MB வரை)'), supplier: T('Supplier name', 'Nama pembekal', '供应商名称', 'சப்ளையர் பெயர்'),
  item: T('Item column', 'Lajur barang', '品名列', 'பொருள் நெடுவரிசை'), price: T('Price column', 'Lajur harga', '价格列', 'விலை நெடுவரிசை'), unit: T('Unit column', 'Lajur unit', '单位列', 'அலகு நெடுவரிசை'),
  qty: T('Quantity column', 'Lajur kuantiti', '数量列', 'அளவு நெடுவரிசை'), none: T('none (use 1 / pcs)', 'tiada (guna 1 / pcs)', '无（按 1 / pcs）', 'இல்லை (1 / pcs)'),
  ready: T('{0} lines ready, {1} skipped (no item or price).', '{0} baris sedia, {1} dilangkau (tiada barang atau harga).', '{0} 行可导入，{1} 行跳过（缺品名或价格）。', '{0} வரிகள் தயார், {1} தவிர்க்கப்பட்டன.'),
  go: T('Import {0} lines', 'Import {0} baris', '导入 {0} 行', '{0} வரிகளை இறக்குமதி செய்'), open: T('Imported. Open it to review.', 'Diimport. Buka untuk semak.', '已导入，打开审核。', 'இறக்குமதியானது. மதிப்பாய்வு செய்யத் திறக்கவும்.'),
  more: T('Only the first 200 lines are read.', 'Hanya 200 baris pertama dibaca.', '仅读取前 200 行。', 'முதல் 200 வரிகள் மட்டும்.'),
}
const NUM = /^\d+(\.\d+)?$/
const guess = (head: string[], re: RegExp) => head.findIndex(h => re.test(h))

export function PriceImport() {
  useLang()
  const a = useAction()
  const [data, setData] = useState<{ rows: string[][]; more: boolean }>()
  const [map, setMap] = useState({ item: 0, price: 1, unit: -1, qty: -1 })
  const [supplier, setSupplier] = useState('')
  const [done, setDone] = useState<string>()
  if (MOCK || !can('upload_documents')) return null
  const read = (file?: File) => {
    if (!file) return
    const f = new FormData(); f.set('file', file); setData(undefined); setDone(undefined)
    void a.run(async () => {
      const d = await api<{ rows: string[][]; more: boolean }>('POST', '/import/price-list/preview', f)
      const h = d.rows[0] ?? []
      setMap({ item: Math.max(guess(h, /item|desc|product|name|barang/i), 0), price: guess(h, /price|harga|cost|rate/i), unit: guess(h, /uom|unit(?!.*price)/i), qty: guess(h, /qty|quantity|kuantiti|moq/i) })
      setData(d)
    })
  }
  const cell = (r: string[], i: number) => (i < 0 ? '' : (r[i] ?? '').trim())
  const body = data?.rows.slice(1) ?? []
  const lines = body.flatMap(r => {
    const description = cell(r, map.item), unit_price = cell(r, map.price).replace(/^rm/i, '').replace(/[,\s]/g, ''), qty = cell(r, map.qty).replace(/,/g, '') || '1'
    return description && NUM.test(unit_price) && NUM.test(qty) && Number(qty) > 0 ? [{ description: description.slice(0, 500), qty, uom: (cell(r, map.unit) || 'pcs').slice(0, 20), unit_price }] : []
  })
  const pick = (k: keyof typeof map, optional: boolean) => (
    <label className="grid gap-1 text-sm">{t(I[k])}<select className="input" value={map[k]} onChange={e => setMap({ ...map, [k]: Number(e.target.value) })}>
      {(optional || map[k] < 0) && <option value={-1}>{optional ? t(I.none) : '-'}</option>}
      {data?.rows[0].map((h, i) => <option key={i} value={i}>{h || i + 1}</option>)}
    </select></label>)
  return (
    <PageSetup title={t(I.h)} hint={t(I.hint)} icon="upload">
      <label className="grid gap-1 text-sm">{t(I.file)}<input type="file" accept=".csv,.xlsx" className="input" onChange={e => read(e.target.files?.[0])} /></label>
      {!!data?.rows.length && <>
        <div className="flex flex-wrap items-end gap-3">
          <label className="grid gap-1 text-sm">{t(I.supplier)}<input className="input" value={supplier} maxLength={120} onChange={e => setSupplier(e.target.value)} /></label>
          {pick('item', false)}{pick('price', false)}{pick('unit', true)}{pick('qty', true)}
        </div>
        <p className="text-sm">{fill(I.ready, String(lines.length), String(body.length - lines.length))} {data.more && t(I.more)}</p>
        <div className="max-h-72 overflow-auto"><table className="w-full text-sm"><tbody>{lines.slice(0, 50).map((l, i) => <tr key={i}><td>{l.description}</td><td>{l.qty} {l.uom}</td><td>{rm(l.unit_price)}</td></tr>)}</tbody></table></div>
        <div><button type="button" className="btn" disabled={a.busy || !lines.length || !supplier.trim()} onClick={() => void a.run(async () => {
          const d = await api<{ id: string }>('POST', '/documents/manual', { supplier: supplier.trim(), lines }); setData(undefined); setDone(d.id) })}>{fill(I.go, String(lines.length))}</button></div>
      </>}
      {done && <p><a className="link" href={`#/doc/${done}`}>{t(I.open)}</a></p>}
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </PageSetup>
  )
}

const W = {
  h: T('Rules: if this, then that', 'Peraturan: jika ini, maka itu', '规则：如果…就…', 'விதிகள்: இது நடந்தால், அது'),
  hint: T('A rule only queues a suggestion. Nothing happens until you approve it. New rules are off.', 'Peraturan hanya menyediakan cadangan. Tiada apa berlaku sehingga anda luluskan. Peraturan baharu ditutup.', '规则只会生成待办，经您批准后才执行。新规则默认关闭。', 'விதி பரிந்துரையை மட்டுமே வரிசைப்படுத்தும். நீங்கள் ஒப்புதல் தரும் வரை எதுவும் நடக்காது. புதிய விதிகள் முடக்கத்தில்.'),
  if: T('If', 'Jika', '如果', 'எனில்'), then: T('then', 'maka', '则', 'பிறகு'), num: T('Days or RM', 'Hari atau RM', '天数或金额', 'நாள் அல்லது RM'), note: T('Note (optional)', 'Nota (pilihan)', '备注（选填）', 'குறிப்பு (விருப்பம்)'),
  invoice_overdue: T('an invoice is overdue by more than (days)', 'invois lewat lebih daripada (hari)', '发票逾期超过（天）', 'இன்வாய்ஸ் தாமதம் (நாட்கள்) மீறினால்'),
  order_done: T('an order is marked done', 'pesanan ditanda siap', '订单标记完成', 'ஆர்டர் முடிந்ததாகக் குறிக்கப்பட்டால்'),
  large_order: T('a new order is at least (RM)', 'pesanan baharu sekurang-kurangnya (RM)', '新订单金额达到（RM）', 'புதிய ஆர்டர் குறைந்தது (RM)'),
  raise_priority: T('make the order high priority', 'jadikan pesanan keutamaan tinggi', '把订单设为高优先级', 'ஆர்டருக்கு உயர் முன்னுரிமை'),
  add_note: T('add a note to the order', 'tambah nota pada pesanan', '在订单上加备注', 'ஆர்டரில் குறிப்புச் சேர்'),
  email_owner: T('email me a reminder', 'e-mel saya peringatan', '给我发提醒邮件', 'எனக்கு நினைவூட்டல் மின்னஞ்சல்'),
  add: T('Add rule', 'Tambah peraturan', '添加规则', 'விதி சேர்'), on: T('On', 'Hidup', '启用', 'இயக்கு'), check: T('Check now', 'Semak sekarang', '立即检查', 'இப்போது சரிபார்'),
  waiting: T('Waiting for your approval', 'Menunggu kelulusan anda', '等待您批准', 'உங்கள் ஒப்புதலுக்காக'), yes: T('Approve', 'Luluskan', '批准', 'ஒப்புதல்'), no: T('Dismiss', 'Abaikan', '忽略', 'நிராகரி'),
}
const IFS = ['invoice_overdue', 'order_done', 'large_order'] as const, THENS = ['raise_priority', 'add_note', 'email_owner'] as const
interface Rule { id: string; trigger: typeof IFS[number]; threshold: string; action: typeof THENS[number]; note: string | null; enabled: boolean }

export function Workflow({ part }: { part: 'waiting' | 'setup' }) {
  useLang()
  const s = useFetch<{ rules: Rule[]; waiting: (Omit<Rule, 'enabled'> & { ref: string; job_id: string })[] }>(!MOCK && getRole() === 'owner' ? '/workflow' : null)
  const a = useAction()
  if (!s.data) return null
  const act = (fn: () => Promise<unknown>) => void a.run(async () => { await fn(); s.reload() })
  const say = (r: { trigger: Rule['trigger']; threshold: string; action: Rule['action']; note: string | null }) =>
    `${t(W.if)} ${t(W[r.trigger])}${r.trigger === 'order_done' ? '' : ` ${Number(r.threshold)}`}, ${t(W.then)} ${t(W[r.action])}${r.note ? ` (${r.note})` : ''}`
  const add = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget, f = new FormData(form)
    act(async () => { await api('POST', '/workflow/rules', { trigger: f.get('trigger'), threshold: f.get('threshold') || '0', action: f.get('action'), note: f.get('note') || null }); form.reset() })
  }
  if (part === 'waiting') return s.data.waiting.length ? (
    <section className="card mb-4 grid gap-3" aria-label={t(W.waiting)}>
      <h2 className="text-md font-semibold">{t(W.waiting)}</h2><ul className="grid gap-2">{s.data.waiting.map(x => (
        <li key={x.id} className="flex flex-wrap items-center gap-2 text-sm"><span className="min-w-0 flex-1 basis-60"><a className="link" href={`#/deals/${x.job_id}`}>{x.ref}</a>: {say(x)}</span>
          <button type="button" className="btn btn-sm" disabled={a.busy} onClick={() => act(() => api('POST', `/workflow/runs/${x.id}`, { approve: true }))}>{t(W.yes)}</button>
          <button type="button" className="btn btn-sm" disabled={a.busy} onClick={() => act(() => api('POST', `/workflow/runs/${x.id}`, { approve: false }))}>{t(W.no)}</button></li>))}</ul>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  ) : null
  return (
    <PageSetup title={t(W.h)} hint={t(W.hint)}>
      <ul className="grid gap-2">{s.data.rules.map(x => (
        <li key={x.id} className="flex flex-wrap items-center gap-2 text-sm"><span className="min-w-0 flex-1 basis-60">{say(x)}</span>
          <label className="flex items-center gap-1"><input type="checkbox" checked={x.enabled} onChange={e => { const enabled = e.target.checked; act(() => api('POST', `/workflow/rules/${x.id}`, { enabled })) }} />{t(W.on)}</label>
          <button type="button" className="btn btn-sm" onClick={() => act(() => api('DELETE', `/workflow/rules/${x.id}`))}>{t(A.remove)}</button></li>))}</ul>
      <form onSubmit={add} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">{t(W.if)}<select name="trigger" className="input">{IFS.map(k => <option key={k} value={k}>{t(W[k])}</option>)}</select></label>
        <label className="grid gap-1 text-sm">{t(W.num)}<input name="threshold" className="input w-28" inputMode="decimal" pattern="\d+(\.\d{1,2})?" /></label>
        <label className="grid gap-1 text-sm">{t(W.then)}<select name="action" className="input">{THENS.map(k => <option key={k} value={k}>{t(W[k])}</option>)}</select></label>
        <label className="grid gap-1 text-sm">{t(W.note)}<input name="note" className="input" maxLength={200} /></label>
        <button className="btn" disabled={a.busy}>{t(W.add)}</button>
      </form>
      <div><button type="button" className="btn" disabled={a.busy} onClick={() => act(() => api('POST', '/workflow/check'))}>{t(W.check)}</button></div>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </PageSetup>
  )
}

const R = {
  h: T('Branches', 'Cawangan', '分店', 'கிளைகள்'),
  hint: T('Sort orders by branch and see each total. Everyone with access still sees all branches.', 'Susun pesanan mengikut cawangan dan lihat jumlah setiap satu. Semua yang ada akses masih nampak semua cawangan.', '按分店归类订单并查看各店合计。有权限的人仍能看到所有分店。', 'ஆர்டர்களைக் கிளை வாரியாகப் பிரித்து மொத்தத்தைப் பாருங்கள். அணுகல் உள்ளவர்கள் எல்லாக் கிளைகளையும் காண்பர்.'),
  name: T('New branch name', 'Nama cawangan baharu', '新分店名称', 'புதிய கிளைப் பெயர்'), add: T('Add branch', 'Tambah cawangan', '添加分店', 'கிளை சேர்'),
  none: T('No branch', 'Tiada cawangan', '未分店', 'கிளை இல்லை'), sum: T('{0}: {1} orders, {2} open', '{0}: {1} pesanan, {2} belum siap', '{0}：{1} 个订单，{2} 个进行中', '{0}: {1} ஆர்டர், {2} நிலுவை'),
}
interface Branches { branches: { id: string; name: string }[]; totals: { branch_id: string | null; orders: number; open: number; value?: string }[]; jobs: { id: string; ref: string; customer: string; branch_id: string | null }[] }

export function BranchesView() {
  useLang()
  const s = useFetch<Branches>(!MOCK && can('manage_contacts') ? '/branches' : null)
  const a = useAction()
  const d = s.data, owner = getRole() === 'owner'
  if (!d || (!owner && !d.branches.length)) return null
  const act = (fn: () => Promise<unknown>) => void a.run(async () => { await fn(); s.reload() })
  const add = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget
    act(async () => { await api('POST', '/branches', { name: new FormData(form).get('name') }); form.reset() })
  }
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(R.h)}>
      <h2 className="text-lg font-semibold">{t(R.h)}</h2><p className="text-muted text-sm">{t(R.hint)}</p>
      <ul className="grid gap-2">{[...d.branches, { id: null, name: t(R.none) }].map(b => {
        const x = d.totals.find(y => y.branch_id === b.id)
        return <li key={b.id ?? 'none'} className="flex flex-wrap items-center gap-2 text-sm">
          <span className="flex-1">{fill(R.sum, b.name, String(x?.orders ?? 0), String(x?.open ?? 0))}{x?.value !== undefined && ` · ${rm(x.value)}`}</span>
          {owner && b.id && <button type="button" className="btn btn-sm" onClick={() => act(() => api('DELETE', `/branches/${b.id}`))}>{t(A.remove)}</button>}
        </li>
      })}</ul>
      {owner && <form onSubmit={add} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">{t(R.name)}<input name="name" className="input" required maxLength={80} /></label>
        <button className="btn" disabled={a.busy}>{t(R.add)}</button>
      </form>}
      <ul className="grid max-h-80 gap-2 overflow-auto">{d.jobs.map(j => <li key={j.id} className="flex flex-wrap items-center gap-2 text-sm">
        <a className="link min-w-0 flex-1 basis-60" href={`#/deals/${j.id}`}>{j.ref} · {j.customer}</a>
        <select className="input" aria-label={`${t(R.h)} ${j.ref}`} value={j.branch_id ?? ''} disabled={a.busy} onChange={e => { const v = e.target.value || null; act(() => api('PUT', `/jobs/${j.id}/branch`, { branch_id: v })) }}>
          <option value="">{t(R.none)}</option>{d.branches.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
        </select></li>)}</ul>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  )
}
