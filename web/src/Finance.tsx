import { useState } from 'react'
import type { FormEvent } from 'react'
import { MOCK, api, can, getRole } from './api'
import { ActionError, rm, useAction, useFetch, PageSetup } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Batch D money tools (src/api/finance.py). Amounts arrive as strings and are shown as they came.
export const T = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  credit: T('Credit limit and terms', 'Had kredit dan tempoh bayaran', '信用额度与账期', 'கடன் வரம்பு மற்றும் காலக்கெடு'),
  limit: T('Credit limit (RM, blank for none)', 'Had kredit (RM, kosong jika tiada)', '信用额度（RM，留空为不限）', 'கடன் வரம்பு (RM, இல்லையெனில் காலி)'),
  days: T('Days to pay (blank to use the quote wording)', 'Hari untuk bayar (kosong ikut sebut harga)', '付款天数（留空则按报价条款）', 'செலுத்த நாட்கள் (காலி எனில் மேற்கோள் படி)'),
  owes: T('Owes {0}, overdue {1}', 'Berhutang {0}, lewat {1}', '欠款 {0}，逾期 {1}', 'நிலுவை {0}, தாமதம் {1}'),
  save: T('Save', 'Simpan', '保存', 'சேமி'), saved: T('Saved', 'Disimpan', '已保存', 'சேமிக்கப்பட்டது'),
  held: T('On credit hold: the customer is over their limit or has an overdue invoice. Work and delivery wait for the owner.', 'Ditahan kredit: pelanggan melebihi had atau ada invois lewat. Kerja dan penghantaran menunggu pemilik.', '信用冻结：客户超出额度或有逾期发票。生产和送货需等老板放行。', 'கடன் நிறுத்தம்: வாடிக்கையாளர் வரம்பை மீறியுள்ளார் அல்லது தாமத இன்வாய்ஸ் உள்ளது. வேலையும் விநியோகமும் உரிமையாளருக்காகக் காத்திருக்கின்றன.'),
  release: T('Release this order', 'Lepaskan pesanan ini', '放行此订单', 'இந்த ஆர்டரை விடுவி'),
}
export const fill = (x: Text, ...a: string[]) => a.reduce((s, v, i) => s.replace(`{${i}}`, v), t(x))

export function CreditTerms({ pid }: { pid: string }) {
  useLang()
  const s = useFetch<{ credit_limit: string | null; payment_terms_days: number | null; owed: string; overdue: string }>(!MOCK && can('record_payments') ? `/contacts/${pid}/credit` : null)
  const toast = useToast()
  const a = useAction()
  const d = s.data
  if (!d) return null
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    void a.run(async () => { await api('PUT', `/contacts/${pid}/credit`, { credit_limit: f.get('limit') || null, payment_terms_days: f.get('days') ? Number(f.get('days')) : null }); toast(t(S.saved)); s.reload() })
  }
  return (
    <section className="card mt-3" aria-label={t(S.credit)}>
      <h2 className="mb-1 text-md font-semibold">{t(S.credit)}</h2>
      <p className="text-muted mb-2 text-sm">{fill(S.owes, rm(d.owed), rm(d.overdue))}</p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3" key={`${d.credit_limit}${d.payment_terms_days}`}>
        <label className="grid gap-1 text-sm">{t(S.limit)}<input name="limit" className="input" inputMode="decimal" pattern="\d+(\.\d{1,2})?" defaultValue={d.credit_limit ?? ''} disabled={getRole() !== 'owner'} /></label>
        <label className="grid gap-1 text-sm">{t(S.days)}<input name="days" className="input" type="number" min={0} max={365} defaultValue={d.payment_terms_days ?? ''} disabled={getRole() !== 'owner'} /></label>
        {getRole() === 'owner' && <button className="btn" disabled={a.busy}>{t(S.save)}</button>}
      </form>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  )
}

export function CreditHold({ jobId, stamp }: { jobId: string; stamp?: string }) {
  useLang()
  const s = useFetch<{ held: boolean }>(!MOCK && can('manage_contacts') ? `/jobs/${jobId}/credit?s=${stamp ?? ''}` : null)
  const a = useAction()
  if (!s.data?.held) return null
  return (
    <section role="alert" className="card mt-3 border-warn bg-warn-bg">
      <p className="text-warn">{t(S.held)}</p>
      {getRole() === 'owner' && <button type="button" className="btn mt-2" disabled={a.busy} onClick={() => void a.run(async () => { await api('POST', `/jobs/${jobId}/credit-release`); s.reload() })}>{t(S.release)}</button>}
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </section>
  )
}

const R = {
  h: T('Recurring invoices and retainers', 'Invois berulang dan retainer', '定期发票与服务费', 'தொடர் இன்வாய்ஸ்கள்'),
  hint: T('An invoice is raised for each period. Nothing is sent to the customer.', 'Satu invois dibuat setiap tempoh. Tiada apa dihantar kepada pelanggan.', '每期生成一张发票，不会发送给客户。', 'ஒவ்வொரு காலத்துக்கும் இன்வாய்ஸ் உருவாகும். வாடிக்கையாளருக்கு எதுவும் அனுப்பப்படாது.'),
  customer: T('Customer', 'Pelanggan', '客户', 'வாடிக்கையாளர்'), title: T('What for', 'Untuk apa', '项目', 'எதற்காக'),
  amount: T('Amount (RM)', 'Jumlah (RM)', '金额 (RM)', 'தொகை (RM)'), months: T('Every (months)', 'Setiap (bulan)', '每（月）', 'ஒவ்வொரு (மாதம்)'),
  next: T('Next date', 'Tarikh seterusnya', '下次日期', 'அடுத்த தேதி'), add: T('Add', 'Tambah', '添加', 'சேர்'),
  auto: T('Raise automatically', 'Buat secara automatik', '自动生成', 'தானாக உருவாக்கு'), now: T('Raise invoice now', 'Buat invois sekarang', '现在开票', 'இப்போது இன்வாய்ஸ் உருவாக்கு'),
  pause: T('Pause', 'Jeda', '暂停', 'இடைநிறுத்து'), resume: T('Resume', 'Sambung', '继续', 'தொடர்'),
  made: T('Invoice {0} raised', 'Invois {0} dibuat', '已生成发票 {0}', 'இன்வாய்ஸ் {0} உருவாக்கப்பட்டது'),
}
interface Rec { id: string; title: string; customer: string; amount: string; every_months: number; next_on: string; auto: boolean; active: boolean }

export function Recurring() {
  useLang()
  const owner = getRole() === 'owner'
  const s = useFetch<Rec[]>(!MOCK && can('record_payments') ? '/recurring' : null)
  const c = useFetch<{ id: string; name: string }[]>(!MOCK && owner ? '/contacts?role=customer' : null)
  const toast = useToast()
  const a = useAction()
  if (!s.data) return null
  const edit = (id: string, body: object) => void a.run(async () => { await api('POST', `/recurring/${id}`, body); s.reload() })
  const add = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget, f = new FormData(form)
    void a.run(async () => { await api('POST', '/recurring', { party_id: f.get('party'), title: f.get('title'), amount: f.get('amount'), every_months: Number(f.get('months')), next_on: f.get('next') }); form.reset(); s.reload() })
  }
  return (
    <PageSetup title={t(R.h)} hint={t(R.hint)} icon="clock">
      <ul className="grid gap-2">{s.data.map(x => (
        <li key={x.id} className="flex flex-wrap items-center gap-2 text-sm">
          <span className="min-w-0 flex-1 basis-60"><b>{x.title}</b> · {x.customer} · {rm(x.amount)} · {x.every_months} × · {x.next_on}</span>
          {owner && <>
            <label className="flex items-center gap-1"><input type="checkbox" checked={x.auto} onChange={ev => edit(x.id, { auto: ev.target.checked })} />{t(R.auto)}</label>
            <button type="button" className="btn btn-sm" disabled={a.busy || !x.active} onClick={() => void a.run(async () => { const m = await api<{ invoice_no: string }>('POST', `/recurring/${x.id}/run`); toast(fill(R.made, m.invoice_no)); s.reload() })}>{t(R.now)}</button>
            <button type="button" className="btn btn-sm" onClick={() => edit(x.id, { active: !x.active })}>{t(x.active ? R.pause : R.resume)}</button>
          </>}
        </li>))}</ul>
      {owner && <form onSubmit={add} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">{t(R.customer)}<select name="party" className="input" required>{c.data?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label className="grid gap-1 text-sm">{t(R.title)}<input name="title" className="input" required maxLength={160} /></label>
        <label className="grid gap-1 text-sm">{t(R.amount)}<input name="amount" className="input" required inputMode="decimal" pattern="\d+(\.\d{1,2})?" /></label>
        <label className="grid gap-1 text-sm">{t(R.months)}<input name="months" className="input" type="number" min={1} max={12} defaultValue={1} required /></label>
        <label className="grid gap-1 text-sm">{t(R.next)}<input name="next" className="input" type="date" required /></label>
        <button className="btn" disabled={a.busy}>{t(R.add)}</button>
      </form>}
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </PageSetup>
  )
}

const B = {
  h: T('Match a bank statement', 'Padankan penyata bank', '核对银行流水', 'வங்கி அறிக்கையைப் பொருத்து'),
  hint: T('Upload a CSV from your bank. Check each match, then confirm it. Nothing is recorded before that.', 'Muat naik CSV daripada bank anda. Semak setiap padanan, kemudian sahkan. Tiada apa direkodkan sebelum itu.', '上传银行的 CSV。逐条核对后确认，确认前不会记账。', 'வங்கியின் CSV ஐப் பதிவேற்றவும். ஒவ்வொன்றையும் சரிபார்த்து உறுதிசெய்யவும். அதற்கு முன் எதுவும் பதிவாகாது.'),
  file: T('Statement (CSV, up to 1 MB)', 'Penyata (CSV, hingga 1 MB)', '流水文件（CSV，最大 1 MB）', 'அறிக்கை (CSV, 1 MB வரை)'),
  confirm: T('Record for {0}', 'Rekod untuk {0}', '记到 {0}', '{0} க்குப் பதிவு செய்'),
  done: T('Recorded', 'Direkodkan', '已记账', 'பதிவானது'), none: T('No matching order', 'Tiada pesanan sepadan', '没有匹配的订单', 'பொருந்தும் ஆர்டர் இல்லை'),
  maybe: T('A payment of this amount on this date was already entered by hand.', 'Bayaran jumlah dan tarikh ini sudah dimasukkan secara manual.', '同日同金额的付款已手工录入过。', 'இதே தேதி, தொகையில் கட்டணம் ஏற்கெனவே கைமுறையாக உள்ளிடப்பட்டது.'),
  empty: T('No money-in lines found.', 'Tiada baris wang masuk.', '没有收款记录。', 'வரவு வரிகள் இல்லை.'),
}
interface BankRow { key: string; date: string; amount: string; text: string; recorded: boolean; maybe_recorded: boolean; matches: { job_id: string; customer: string; ref: string; balance: string; purpose: string }[] }

export function BankMatch() {
  useLang()
  const a = useAction()
  const [rows, setRows] = useState<BankRow[]>()
  if (MOCK || getRole() !== 'owner') return null
  const upload = (file?: File) => { if (!file) return; const f = new FormData(); f.set('file', file); void a.run(async () => setRows(await api<BankRow[]>('POST', '/bank/preview', f))) }
  const record = (x: BankRow, m: BankRow['matches'][number]) => void a.run(async () => {
    await api('POST', `/jobs/${m.job_id}/payments`, { amount: x.amount, method: 'transfer', reference: x.text, paid_on: x.date, purpose: m.purpose, idempotency_key: x.key })
    setRows(r => r?.map(y => (y.key === x.key ? { ...y, recorded: true } : y)))
  })
  return (
    <PageSetup title={t(B.h)} hint={t(B.hint)} icon="upload">
      <label className="grid gap-1 text-sm">{t(B.file)}<input type="file" accept=".csv,text/csv" className="input" onChange={e => upload(e.target.files?.[0])} /></label>
      {rows && !rows.length && <p>{t(B.empty)}</p>}
      <ul className="grid gap-3">{rows?.map(x => (
        <li key={x.key} className="flex flex-wrap items-center gap-2 text-sm">
          <span className="min-w-0 flex-1 basis-60">{x.date} · <b>{rm(x.amount)}</b> · {x.text}{x.maybe_recorded && <span className="block text-warn">{t(B.maybe)}</span>}</span>
          {x.recorded ? <span className="badge">{t(B.done)}</span> : !x.matches.length ? <span className="text-muted">{t(B.none)}</span>
            : x.matches.map(m => <button key={m.job_id} type="button" className="btn btn-sm" disabled={a.busy} onClick={() => record(x, m)}>{fill(B.confirm, `${m.customer} (${m.ref}, ${rm(m.balance)})`)}</button>)}
        </li>))}</ul>
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </PageSetup>
  )
}

const C = {
  h: T('Cash flow forecast', 'Ramalan aliran tunai', '现金流预测', 'பணப்புழக்க முன்கணிப்பு'),
  hint: T('The next 8 weeks: what customers owe by due date and recurring invoices, less open supplier orders and your average running costs ({0} a week). An estimate, not a promise.', '8 minggu akan datang: hutang pelanggan ikut tarikh akhir dan invois berulang, tolak pesanan pembekal terbuka dan purata kos operasi ({0} seminggu). Anggaran sahaja.', '未来 8 周：按到期日的应收款和定期发票，减去未到货的供应商订单和平均经营开支（每周 {0}）。仅为估算。', 'அடுத்த 8 வாரங்கள்: நிலுவைகளும் தொடர் இன்வாய்ஸ்களும், சப்ளையர் ஆர்டர்களையும் சராசரி செலவையும் (வாரம் {0}) கழித்து. இது ஒரு மதிப்பீடு.'),
  week: T('Week from', 'Minggu dari', '周起始日', 'வாரம்'), in: T('In', 'Masuk', '收入', 'வரவு'), out: T('Out', 'Keluar', '支出', 'செலவு'), left: T('Cash left', 'Baki tunai', '现金结余', 'கையிருப்பு'),
  nocash: T('Enter your cash on hand on the Business report to see the balance.', 'Masukkan tunai di tangan pada Laporan perniagaan untuk melihat baki.', '在经营报告中填写现有现金，即可查看结余。', 'இருப்பைக் காண வணிக அறிக்கையில் கையிருப்புப் பணத்தை உள்ளிடவும்.'),
}
interface Flow { cash_on_hand: string | null; weekly_running_costs: string; weeks: { from: string; in: string; out: string; closing: string | null }[] }

export function CashFlow() {
  useLang()
  const s = useFetch<Flow>(MOCK ? null : '/cashflow')
  const d = s.data
  if (!d) return null
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(C.h)}>
      <h2 className="text-lg font-semibold">{t(C.h)}</h2><p className="text-muted text-sm">{fill(C.hint, rm(d.weekly_running_costs))}</p>
      {d.cash_on_hand === null && <p className="text-sm">{t(C.nocash)}</p>}
      <div className="overflow-x-auto"><table className="w-full text-sm tabular-nums">
        <thead><tr>{[C.week, C.in, C.out, C.left].map(h => <th key={h.en} className="text-left">{t(h)}</th>)}</tr></thead>
        <tbody>{d.weeks.map(w => <tr key={w.from}><td>{w.from}</td><td>{rm(w.in)}</td><td>{rm(w.out)}</td><td className={Number(w.closing) < 0 ? 'text-warn font-semibold' : ''}>{w.closing === null ? '-' : rm(w.closing)}</td></tr>)}</tbody>
      </table></div>
    </section>
  )
}

const P = {
  h: T('Job profit: quoted and actual', 'Untung kerja: sebut harga dan sebenar', '订单利润：报价与实际', 'வேலை லாபம்: மேற்கோள் மற்றும் உண்மை'),
  hint: T('Actual cost is the materials taken from stock at today\'s cost (or the supplier bills for that order), plus costs recorded against the order. A dash means not known.', 'Kos sebenar ialah bahan dari stok pada kos semasa (atau bil pembekal untuk pesanan itu), tambah kos yang direkod pada pesanan. Sengkang bermaksud tidak diketahui.', '实际成本 = 按当前成本计的领料（或该订单的供应商账单）+ 记到该订单的费用。短横线表示未知。', 'உண்மைச் செலவு: இருப்பிலிருந்து எடுத்த பொருள் (இன்றைய விலை; அல்லது அந்த ஆர்டருக்கான சப்ளையர் பில்கள்) + ஆர்டருக்குப் பதிந்த செலவு. கோடு என்றால் தெரியாது.'),
  order: T('Order', 'Pesanan', '订单', 'ஆர்டர்'), sales: T('Sales', 'Jualan', '销售额', 'விற்பனை'), qp: T('Quoted profit', 'Untung dijangka', '预计利润', 'எதிர்பார்த்த லாபம்'),
  ac: T('Actual cost', 'Kos sebenar', '实际成本', 'உண்மைச் செலவு'), ap: T('Actual profit', 'Untung sebenar', '实际利润', 'உண்மை லாபம்'),
  noMat: T('materials not recorded yet', 'bahan belum direkodkan', '尚未记录物料成本', 'பொருட்கள் இன்னும் பதிவு செய்யப்படவில்லை'),
  partial: T('some materials have no cost', 'sesetengah bahan tiada kos', '部分物料没有成本', 'சில பொருட்களுக்கு விலை இல்லை'),
}
interface Job { job_id: string; ref: string; customer: string; sales: string | null; quoted_profit: string | null; actual_cost: string | null; actual_profit: string | null; unpriced: number | null; materials_missing: boolean }
const maybe = (v: string | null) => (v === null ? '-' : rm(v))

export function Profitability() {
  useLang()
  const s = useFetch<Job[]>(MOCK ? null : '/profitability')
  if (!s.data?.length) return null
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(P.h)}>
      <h2 className="text-lg font-semibold">{t(P.h)}</h2><p className="text-muted text-sm">{t(P.hint)}</p>
      <div className="max-h-96 overflow-auto"><table className="w-full text-sm tabular-nums">
        <thead><tr>{[P.order, P.sales, P.qp, P.ac, P.ap].map(h => <th key={h.en} className="text-left">{t(h)}</th>)}</tr></thead>
        <tbody>{s.data.map(x => <tr key={x.job_id}>
          <td><a className="link" href={`#/deals/${x.job_id}`}>{x.ref}</a> {x.customer}</td><td>{maybe(x.sales)}</td><td>{maybe(x.quoted_profit)}</td>
          <td>{maybe(x.actual_cost)}{x.actual_cost !== null && x.materials_missing && <span className="block text-warn">{t(x.unpriced ? P.partial : P.noMat)}</span>}</td><td>{maybe(x.actual_profit)}</td>
        </tr>)}</tbody>
      </table></div>
    </section>
  )
}

const E = {
  h: T('Capture a receipt', 'Rakam resit', '拍收据记账', 'ரசீதைப் பதிவு செய்'),
  hint: T('Take a photo, check what was read, then save. Nothing is recorded before you save.', 'Ambil gambar, semak bacaan, kemudian simpan. Tiada apa direkodkan sebelum anda simpan.', '拍照后核对识别结果再保存，保存前不会记账。', 'படம் எடுத்து, சரிபார்த்து, சேமிக்கவும். சேமிக்கும் முன் எதுவும் பதிவாகாது.'),
  photo: T('Receipt photo', 'Gambar resit', '收据照片', 'ரசீது படம்'), date: T('Date', 'Tarikh', '日期', 'தேதி'), note: T('Note', 'Nota', '备注', 'குறிப்பு'),
  amt: T('Amount (RM)', 'Jumlah (RM)', '金额 (RM)', 'தொகை (RM)'), kind: T('Kind of cost', 'Jenis kos', '开支类别', 'செலவு வகை'), job: T('For order (optional)', 'Untuk pesanan (pilihan)', '所属订单（选填）', 'ஆர்டருக்கு (விருப்பம்)'),
  rent: T('Rent', 'Sewa', '租金', 'வாடகை'), wages: T('Wages', 'Gaji', '工资', 'சம்பளம்'), utilities: T('Utilities', 'Utiliti', '水电', 'பயன்பாடு'), transport: T('Transport', 'Pengangkutan', '运输', 'போக்குவரத்து'),
  marketing: T('Marketing', 'Pemasaran', '营销', 'சந்தைப்படுத்தல்'), tax: T('Tax', 'Cukai', '税款', 'வரி'), other: T('Other', 'Lain-lain', '其他', 'மற்றவை'),
}
const KINDS = ['rent', 'wages', 'utilities', 'transport', 'marketing', 'tax', 'other'] as const
interface Proposal { amount: string | null; spent_on: string | null; note: string | null; category: string }

export function ReceiptCapture() {
  useLang()
  const a = useAction()
  const toast = useToast()
  const [p, setP] = useState<Proposal>()
  const jobs = useFetch<{ id: string; label: string; customer: string | null }[]>(!MOCK && p ? '/jobs' : null)
  if (MOCK || !can('record_expenses')) return null
  const read = (file?: File) => { if (!file) return; const f = new FormData(); f.set('image', file); setP(undefined); void a.run(async () => setP(await api<Proposal>('POST', '/expenses/propose-from-receipt', f))) }
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    void a.run(async () => { await api('POST', '/expenses', { spent_on: f.get('date'), category: f.get('kind'), amount: f.get('amount'), note: f.get('note') || null, job_id: f.get('job') || null }); setP(undefined); toast(t(S.saved)) })
  }
  return (
    <PageSetup title={t(E.h)} hint={t(E.hint)} icon="camera">
      <label className="grid gap-1 text-sm">{t(E.photo)}<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" className="input" onChange={e => read(e.target.files?.[0])} /></label>
      {p && <form onSubmit={save} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">{t(E.date)}<input name="date" type="date" className="input" required defaultValue={p.spent_on ?? ''} /></label>
        <label className="grid gap-1 text-sm">{t(E.amt)}<input name="amount" className="input" required inputMode="decimal" pattern="\d+(\.\d{1,2})?" defaultValue={p.amount ?? ''} /></label>
        <label className="grid gap-1 text-sm">{t(E.kind)}<select name="kind" className="input" defaultValue={p.category}>{KINDS.map(k => <option key={k} value={k}>{t(E[k])}</option>)}</select></label>
        <label className="grid gap-1 text-sm">{t(E.note)}<input name="note" className="input" maxLength={200} defaultValue={p.note ?? ''} /></label>
        <label className="grid gap-1 text-sm">{t(E.job)}<select name="job" className="input"><option value="">-</option>{jobs.data?.map(j => <option key={j.id} value={j.id}>{j.label} {j.customer}</option>)}</select></label>
        <button className="btn" disabled={a.busy}>{t(S.save)}</button>
      </form>}
      <ActionError err={a.err} onRetry={() => undefined} label="" />
    </PageSetup>
  )
}
