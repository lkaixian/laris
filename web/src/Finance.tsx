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
