import { useState } from 'react'
import { api } from './api'
import { ConfirmDialog, StatStrip, StatTile } from './kit'
import { Async, PageHeader, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { MethodPick, methodName } from './PayMethod'
import { dayThere } from './zone'
import type { Method } from './PayMethod'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Bills to pay (src/api/bills.py): what suppliers charged, when it is due, what was paid. Records only; LARIS moves no money.
const S = {
  h: { en: 'Bills to pay', ms: 'Bil perlu dibayar', zh: '应付账单', ta: 'செலுத்த வேண்டிய பில்கள்' },
  desc: { en: 'What you owe your suppliers, the earliest due first.', ms: 'Hutang anda kepada pembekal, yang paling awal perlu dibayar di atas.', zh: '您欠供应商的款项，最早到期的排在最前。', ta: 'சப்ளையர்களுக்கு நீங்கள் செலுத்த வேண்டியது; முதலில் கெடு வருவது மேலே.' },
  owed: { en: 'You owe', ms: 'Anda terhutang', zh: '您欠', ta: 'நீங்கள் செலுத்த வேண்டியது' }, late: { en: 'Past the due date', ms: 'Lewat tarikh bayaran', zh: '已逾期', ta: 'கெடு கடந்தது' }, soon: { en: 'Due in 7 days', ms: 'Perlu dibayar dalam 7 hari', zh: '7 天内到期', ta: '7 நாட்களில் கெடு' },
  add: { en: 'Add a bill', ms: 'Tambah bil', zh: '添加账单', ta: 'பில்லைச் சேர்' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' },
  sup: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' }, pick: { en: 'Choose a supplier', ms: 'Pilih pembekal', zh: '选择供应商', ta: 'சப்ளையரைத் தேர்ந்தெடு' }, no: { en: 'Number on their bill', ms: 'Nombor pada bil mereka', zh: '对方账单编号', ta: 'அவர்களின் பில் எண்' },
  amount: { en: 'Amount (RM)', ms: 'Jumlah (RM)', zh: '金额 (RM)', ta: 'தொகை (RM)' }, billed: { en: 'Date on the bill', ms: 'Tarikh pada bil', zh: '账单日期', ta: 'பில்லில் உள்ள தேதி' }, due: { en: 'Pay by', ms: 'Bayar sebelum', zh: '付款期限', ta: 'செலுத்த வேண்டிய தேதி' },
  dueHint: { en: 'Leave empty to use this supplier’s payment days.', ms: 'Biarkan kosong untuk guna tempoh bayaran pembekal ini.', zh: '留空则按该供应商的付款天数计算。', ta: 'இந்த சப்ளையரின் கட்டண நாட்களைப் பயன்படுத்த காலியாக விடவும்.' }, note: { en: 'Note (optional)', ms: 'Nota (pilihan)', zh: '备注（可选）', ta: 'குறிப்பு (விருப்பம்)' },
  save: { en: 'Save bill', ms: 'Simpan bil', zh: '保存账单', ta: 'பில்லைச் சேமி' }, saved: { en: 'Bill saved', ms: 'Bil disimpan', zh: '账单已保存', ta: 'பில் சேமிக்கப்பட்டது' }, more: { en: 'This bill is {0} more than you ordered. Check it before you pay.', ms: 'Bil ini {0} lebih daripada pesanan anda. Semak sebelum membayar.', zh: '这张账单比您的订单多 {0}，付款前请核对。', ta: 'இந்த பில் உங்கள் ஆர்டரை விட {0} அதிகம். செலுத்தும் முன் சரிபார்க்கவும்.' },
  none: { en: 'You owe your suppliers nothing.', ms: 'Anda tiada hutang dengan pembekal.', zh: '您目前不欠供应商任何款项。', ta: 'சப்ளையர்களுக்கு எதுவும் பாக்கியில்லை.' }, noneHint: { en: 'When a supplier’s bill arrives, add it here and it shows until you have paid it.', ms: 'Apabila bil pembekal tiba, tambahkannya di sini dan ia dipaparkan sehingga anda membayarnya.', zh: '收到供应商账单后在此添加，付清前会一直显示。', ta: 'சப்ளையரின் பில் வந்ததும் இங்கே சேர்க்கவும்; செலுத்தும் வரை இங்கே இருக்கும்.' },
  by: { en: 'Pay by {0}', ms: 'Bayar sebelum {0}', zh: '付款期限：{0}', ta: '{0} க்குள் செலுத்தவும்' }, days: { en: '{0} days late', ms: 'Lewat {0} hari', zh: '逾期 {0} 天', ta: '{0} நாட்கள் தாமதம்' }, of: { en: 'of {0}', ms: 'daripada {0}', zh: '共 {0}', ta: '{0} இல்' }, forPo: { en: 'for {0}', ms: 'untuk {0}', zh: '对应 {0}', ta: '{0} க்காக' },
  pay: { en: 'I have paid', ms: 'Saya sudah bayar', zh: '我已付款', ta: 'செலுத்திவிட்டேன்' }, how: { en: 'How did you pay?', ms: 'Bagaimana anda bayar?', zh: '如何付款？', ta: 'எப்படிச் செலுத்தினீர்கள்?' }, on: { en: 'Paid on', ms: 'Dibayar pada', zh: '付款日期', ta: 'செலுத்திய தேதி' }, ref: { en: 'Reference (optional)', ms: 'Rujukan (pilihan)', zh: '参考号（可选）', ta: 'குறிப்பு எண் (விருப்பம்)' },
  rec: { en: 'Record payment', ms: 'Rekod bayaran', zh: '记录付款', ta: 'கட்டணத்தைப் பதிவு செய்' }, recd: { en: 'Payment recorded', ms: 'Bayaran direkodkan', zh: '付款已记录', ta: 'கட்டணம் பதிவு செய்யப்பட்டது' }, moves: { en: 'LARIS only writes this down. Pay from your own bank.', ms: 'LARIS hanya merekodkannya. Bayar melalui bank anda sendiri.', zh: 'LARIS 只做记录，请通过您自己的银行付款。', ta: 'LARIS இதைப் பதிவு மட்டுமே செய்யும். உங்கள் வங்கியில் செலுத்தவும்.' },
  back: { en: 'Take back', ms: 'Tarik balik', zh: '撤回', ta: 'திரும்பப் பெறு' }, backBill: { en: 'Take back this bill?', ms: 'Tarik balik bil ini?', zh: '撤回这张账单？', ta: 'இந்த பில்லைத் திரும்பப் பெறவா?' }, backPay: { en: 'Take back this payment?', ms: 'Tarik balik bayaran ini?', zh: '撤回这笔付款？', ta: 'இந்தக் கட்டணத்தைத் திரும்பப் பெறவா?' }, why: { en: 'Why?', ms: 'Sebabnya?', zh: '原因', ta: 'ஏன்?' },
  backHint: { en: 'Use this for a mistake. The activity log keeps it.', ms: 'Guna ini untuk kesilapan. Log aktiviti menyimpannya.', zh: '仅用于更正错误，活动日志会保留记录。', ta: 'தவறுக்கு மட்டும் பயன்படுத்தவும். செயல்பாட்டுப் பதிவில் இருக்கும்.' },
  wait: { en: 'Orders without a bill yet', ms: 'Pesanan yang belum ada bil', zh: '尚无账单的订单', ta: 'இன்னும் பில் இல்லாத ஆர்டர்கள்' }, enter: { en: 'Enter the bill', ms: 'Masukkan bil', zh: '录入账单', ta: 'பில்லை உள்ளிடு' }, noBill: { en: 'No bill needed', ms: 'Tidak perlu bil', zh: '无需账单', ta: 'பில் தேவையில்லை' },
  open: { en: 'To pay', ms: 'Belum dibayar', zh: '待付', ta: 'செலுத்த வேண்டியவை' }, paid: { en: 'Paid bills', ms: 'Bil yang sudah dibayar', zh: '已付账单', ta: 'செலுத்திய பில்கள்' }, nonePaid: { en: 'No bill has been paid yet.', ms: 'Belum ada bil yang dibayar.', zh: '尚无已付账单。', ta: 'இன்னும் எந்த பில்லும் செலுத்தப்படவில்லை.' },
} satisfies Record<string, Text>

interface Paid { id: string; amount: string; method: string; reference: string | null; paid_on: string }
interface Bill { id: string; supplier: string; po_id: string | null; po_no: string | null; bill_no: string; due_on: string; amount: string; paid: string; balance: string; days_late: number; note: string | null; payments: Paid[] }
interface Order { po_id: string; po_no: string; party_id: string; supplier: string; total: string }
interface Data { owed: string; late: string; due_7_days: string; bills: Bill[]; unbilled: Order[]; can_record: boolean; can_void: boolean }
const day = (d: string) => new Date(d + 'T00:00:00').toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' })
const put = (x: Text, v: string) => t(x).replace('{0}', v)

function AddBill({ po, onDone }: { po?: Order; onDone: () => void }) {
  const toast = useToast()
  const people = useFetch<{ id: string; name: string }[]>('/contacts?role=supplier')
  const [busy, setBusy] = useState(false)
  const save = async (f: FormData) => {
    setBusy(true)
    const v = (k: string) => String(f.get(k) ?? '').trim() || null
    try {
      const r = await api<{ more_than_ordered: string | null }>('POST', '/bills', { ...(po ? { po_id: po.po_id } : { supplier_id: v('supplier') }), bill_no: v('no'), amount: v('amount'), billed_on: v('billed'), due_on: v('due'), note: v('note') })
      toast(t(S.saved)); if (Number(r.more_than_ordered) > 0) toast.warn(put(S.more, rm(r.more_than_ordered)))
      onDone()
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const box = (name: string, label: Text, extra: Record<string, unknown>) => <label className="grid min-w-0 gap-1 text-sm"><span>{t(label)}</span><input className="input w-full" name={name} {...extra} /></label>
  return (
    <form className="card mb-4 grid gap-3" aria-label={t(S.add)} onSubmit={e => { e.preventDefault(); void save(new FormData(e.currentTarget)) }}>
      {po ? <h2 className="text-lg font-semibold">{po.supplier} <span className="text-sm font-normal text-muted">{po.po_no}</span></h2>
        : <label className="grid gap-1 text-sm"><span>{t(S.sup)}</span><select className="input w-full" name="supplier" required defaultValue=""><option value="" disabled>{t(S.pick)}</option>{(people.data ?? []).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}
      <div className="grid gap-3 sm:grid-cols-2">
        {box('no', S.no, { required: true, maxLength: 60, autoFocus: true })}{box('amount', S.amount, { required: true, inputMode: 'decimal', pattern: '[0-9]+([.][0-9]{1,2})?', defaultValue: po?.total })}
        {box('billed', S.billed, { type: 'date', required: true, max: dayThere(), defaultValue: dayThere() })}
        <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.due)}</span><input className="input w-full" type="date" name="due" aria-describedby="bill-due" /><span id="bill-due" className="text-muted">{t(S.dueHint)}</span></label>
      </div>
      {box('note', S.note, { maxLength: 300 })}
      <div><button className="btn btn-primary" disabled={busy}>{t(S.save)}</button></div>
    </form>
  )
}

function PayBill({ b, onDone }: { b: Bill; onDone: () => void }) {
  const toast = useToast()
  const [method, setMethod] = useState<Method>('transfer')
  const [key] = useState(() => crypto.randomUUID())
  const [busy, setBusy] = useState(false)
  const save = async (f: FormData) => {
    setBusy(true)
    try { await api('POST', `/bills/${b.id}/payments`, { amount: f.get('amount'), method, paid_on: f.get('on'), reference: f.get('ref') || null, idempotency_key: key }); toast(t(S.recd)); onDone() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  return (
    <form className="grid gap-3 border-t border-hairline pt-3" onSubmit={e => { e.preventDefault(); void save(new FormData(e.currentTarget)) }}>
      <MethodPick label={t(S.how)} name={`pay-${b.id}`} value={method} set={setMethod} only={['transfer', 'duitnow', 'cash', 'cheque', 'card', 'other']} />
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.amount)}</span><input className="input w-full" name="amount" required inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" defaultValue={Number(b.balance).toFixed(2)} /></label>
        <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.on)}</span><input className="input w-full" type="date" name="on" required max={dayThere()} defaultValue={dayThere()} /></label>
        <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.ref)}</span><input className="input w-full" name="ref" maxLength={100} /></label></div>
      <div className="flex flex-wrap items-center gap-3"><button className="btn btn-primary" disabled={busy}>{t(S.rec)}</button><span className="text-sm text-muted">{t(S.moves)}</span></div>
    </form>
  )
}

export function BillsView({ arg }: { arg?: string }) {
  useLang()
  const toast = useToast()
  const [settled, setSettled] = useState(false)
  const s = useFetch<Data>(settled ? '/bills?paid=true' : '/bills')
  const [adding, setAdding] = useState(false)
  const [po, setPo] = useState(arg)  // #/bills/<order id> opens the form for that order
  const [paying, setPaying] = useState('')
  const [back, setBack] = useState<{ title: Text; path: string }>()
  const [why, setWhy] = useState('')
  const d = s.data
  const order = d?.unbilled.find(x => x.po_id === po)
  const done = () => { setAdding(false); setPo(undefined); setPaying(''); s.reload() }
  const run = async (f: () => Promise<unknown>) => { try { await f(); s.reload() } catch (e) { toast.error(msg(e)) } }
  return (
    <>
      <PageHeader title={t(S.h)} description={t(S.desc)} actions={d?.can_record && <button className="btn btn-primary" onClick={() => { setPo(undefined); setAdding(a => !a) }}>{adding ? t(S.close) : t(S.add)}</button>} />
      {(adding || order) && <AddBill key={order?.po_id ?? 'new'} po={adding ? undefined : order} onDone={done} />}
      <Async s={s}>{d && <>
        <div className="mb-4"><StatStrip label={t(S.h)}><StatTile title={t(S.owed)} value={rm(d.owed)} /><StatTile title={t(S.late)} value={rm(d.late)} warn={Number(d.late) > 0} /><StatTile title={t(S.soon)} value={rm(d.due_7_days)} /></StatStrip></div>
        <div className="mb-3 flex flex-wrap gap-2">{[false, true].map(v => <button key={String(v)} type="button" className={`btn ${settled === v ? 'btn-primary' : ''}`} aria-pressed={settled === v} onClick={() => setSettled(v)}>{t(v ? S.paid : S.open)}</button>)}</div>
        {d.bills.length === 0 ? <div className="card"><p className="font-semibold">{t(settled ? S.nonePaid : S.none)}</p>{!settled && <p className="text-sm text-muted">{t(S.noneHint)}</p>}</div>
          : <ul className="grid gap-3">{d.bills.map(b => <li key={b.id} className="card grid gap-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0"><h2 className="font-semibold">{b.supplier}</h2>
                <p className="text-sm text-muted">{b.bill_no}{b.po_id && <> {t(S.forPo).split('{0}')[0]}<a className="link" href={`#/buying/${b.po_id}`}>{b.po_no}</a>{t(S.forPo).split('{0}')[1]}</>}</p>
                {!settled && <p className="mt-1 text-sm">{put(S.by, day(b.due_on))} {b.days_late > 0 && <span className="badge badge-warn">{put(S.days, String(b.days_late))}</span>}</p>}
                {b.note && <p className="text-sm">{b.note}</p>}</div>
              <p className="text-right tabular-nums"><span className="block text-lg font-semibold">{rm(settled ? b.amount : b.balance)}</span>{!settled && Number(b.paid) > 0 && <span className="text-sm text-muted">{put(S.of, rm(b.amount))}</span>}</p>
            </div>
            {b.payments.length > 0 && <ul className="grid gap-1 text-sm">{b.payments.map(p => <li key={p.id} className="flex flex-wrap items-center gap-2"><span className="tabular-nums">{rm(p.amount)}</span><span>{methodName(p.method)}, {day(p.paid_on)}{p.reference && `, ${p.reference}`}</span>
              {d.can_void && <button type="button" className="btn btn-sm" onClick={() => { setWhy(''); setBack({ title: S.backPay, path: `/bills/${b.id}/payments/${p.id}/void` }) }}>{t(S.back)}</button>}</li>)}</ul>}
            {!settled && <div className="flex flex-wrap gap-2">{d.can_record && <button type="button" className={`btn ${paying === b.id ? '' : 'btn-primary'}`} aria-expanded={paying === b.id} onClick={() => setPaying(p => p === b.id ? '' : b.id)}>{t(paying === b.id ? S.close : S.pay)}</button>}
              {d.can_void && !Number(b.paid) && <button type="button" className="btn" onClick={() => { setWhy(''); setBack({ title: S.backBill, path: `/bills/${b.id}/void` }) }}>{t(S.back)}</button>}</div>}
            {paying === b.id && <PayBill b={b} onDone={done} />}
          </li>)}</ul>}
        {!settled && d.unbilled.length > 0 && <section className="mt-6"><h2 className="mb-2 text-lg font-semibold">{t(S.wait)}</h2>
          <ul className="card grid gap-3">{d.unbilled.map(x => <li key={x.po_id} className="flex flex-wrap items-center justify-between gap-3"><span><span className="font-semibold">{x.supplier}</span> <a className="link" href={`#/buying/${x.po_id}`}>{x.po_no}</a> <span className="tabular-nums">{rm(x.total)}</span></span>
            {d.can_record && <span className="flex flex-wrap gap-2"><button type="button" className="btn" onClick={() => { setAdding(false); setPo(x.po_id); scrollTo({ top: 0 }) }}>{t(S.enter)}</button><button type="button" className="btn" onClick={() => void run(() => api('PUT', `/bills/orders/${x.po_id}`, { needed: false }))}>{t(S.noBill)}</button></span>}</li>)}</ul></section>}
      </>}</Async>
      <ConfirmDialog open={!!back} title={back ? t(back.title) : ''} confirmLabel={t(S.back)} danger onCancel={() => setBack(undefined)}
        body={<div className="grid gap-3"><p>{t(S.backHint)}</p><label className="grid gap-1 text-sm"><span>{t(S.why)}</span><input className="input" value={why} maxLength={300} onChange={e => setWhy(e.target.value)} /></label></div>}
        onConfirm={() => { const p = back?.path; setBack(undefined); if (p) void run(() => api('POST', p, { reason: why.trim() })) }} />
    </>
  )
}
