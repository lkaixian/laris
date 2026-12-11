import type { FormEvent } from 'react'
import { MOCK, api, can, getRole } from './api'
import { ActionError, rm, useAction, useFetch } from './ui'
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
    <section className="card mt-4 grid gap-3" aria-label={t(R.h)}>
      <h2 className="text-lg font-semibold">{t(R.h)}</h2><p className="text-muted text-sm">{t(R.hint)}</p>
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
    </section>
  )
}
