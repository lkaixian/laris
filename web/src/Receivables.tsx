import { useState } from 'react'
import { api, download } from './api'
import { AccountingCard } from './AccountingCard'
import { BukkuCard } from './BukkuCard'
import { ActionError, Async, PageHeader, msg, rm, useAction, useFetch, PageSetup } from './ui'
import { MOCK } from './api'
import { methodName } from './PayMethod'
import { DataTable, StatStrip, StatTile } from './kit'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Money owed (src/api/receivables.py): the 30/60/90 aging of unpaid invoices, its CSV, and the overdue reminders (owner). The wording and amounts are the server's.
const BUCKETS = ['current', '1-30', '31-60', '61-90', '90+'] as const
type Buckets = Record<(typeof BUCKETS)[number], string>
interface Inv { job_id: string; invoice_no: string; customer: string | null; due_on: string | null; days_overdue: number | null; bucket: string; balance: string }
interface Aging { as_of: string; totals: Buckets; outstanding: string; overdue: string; customers: { customer: string; total: string; buckets: Buckets }[]; invoices: Inv[] }
interface Reminder { invoice_no: string; customer: string | null; level: number; days_overdue: number; balance: string; status: 'sent' | 'failed' | 'skipped' | 'would_send'; detail: string | null }

const S = {
  check: { en: 'Customers who say they paid', ms: 'Pelanggan yang berkata sudah bayar', zh: '表示已付款的客户', ta: 'செலுத்தியதாகக் கூறும் வாடிக்கையாளர்கள்' },
  checkHint: { en: 'Look in your account, then open the order to record it or say it did not arrive.', ms: 'Semak akaun anda, kemudian buka pesanan untuk merekodkannya atau nyatakan ia belum diterima.', zh: '请核对账户，然后打开订单登记，或说明未收到。', ta: 'உங்கள் கணக்கைப் பார்த்து, ஆர்டரைத் திறந்து பதிவு செய்யுங்கள் அல்லது வரவில்லை எனக் கூறுங்கள்.' },
  title: { en: 'Money owed', ms: 'Wang tertunggak', zh: '应收账款', ta: 'வரவேண்டிய பணம்' },
  desc: { en: 'Unpaid invoices by how long they are past the due date.', ms: 'Invois belum dibayar mengikut tempoh lewat daripada tarikh akhir.', zh: '按逾期时间列出未付发票。', ta: 'கடைசி தேதி கடந்த காலத்தின்படி செலுத்தப்படாத இன்வாய்ஸ்கள்.' },
  csv: { en: 'Download CSV', ms: 'Muat turun CSV', zh: '下载 CSV', ta: 'CSV பதிவிறக்கு' },
  current: { en: 'Not yet due', ms: 'Belum tiba tarikh', zh: '未到期', ta: 'இன்னும் தேதி வரவில்லை' },
  days: { en: '{0} days late', ms: 'Lewat {0} hari', zh: '逾期 {0} 天', ta: '{0} நாள் தாமதம்' },
  owed: { en: 'Total owed', ms: 'Jumlah tertunggak', zh: '欠款总额', ta: 'மொத்த நிலுவை' },
  none: { en: 'No unpaid invoices', ms: 'Tiada invois belum dibayar', zh: '没有未付发票', ta: 'செலுத்தப்படாத இன்வாய்ஸ் இல்லை' },
  byCust: { en: 'By customer', ms: 'Mengikut pelanggan', zh: '按客户', ta: 'வாடிக்கையாளர் வாரியாக' },
  invoices: { en: 'Invoices', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்கள்' },
  inv: { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்' }, who: { en: 'Customer', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்' },
  due: { en: 'Due date', ms: 'Tarikh akhir', zh: '到期日', ta: 'கடைசி தேதி' }, late: { en: 'Days late', ms: 'Hari lewat', zh: '逾期天数', ta: 'தாமத நாள்' },
  bal: { en: 'Balance', ms: 'Baki', zh: '余额', ta: 'மீதி' }, total: { en: 'Total', ms: 'Jumlah', zh: '总计', ta: 'மொத்தம்' },
  rem: { en: 'Payment reminders', ms: 'Peringatan bayaran', zh: '付款提醒', ta: 'கட்டண நினைவூட்டல்கள்' },
  remHint: { en: 'A fixed message on Telegram or WhatsApp, 3 days before the due date and 7, 14 and 30 days after. Each is sent once per invoice.', ms: 'Mesej tetap melalui Telegram atau WhatsApp, 3 hari sebelum tarikh akhir serta 7, 14 dan 30 hari selepasnya. Setiap satu dihantar sekali bagi setiap invois.', zh: '通过 Telegram 或 WhatsApp 发送固定内容的消息：到期前 3 天，以及到期后 7、14、30 天。每张发票每一档只发一次。', ta: 'Telegram அல்லது WhatsApp வழியாக நிலையான செய்தி: கடைசி தேதிக்கு 3 நாள் முன், 7, 14, 30 நாள் பின். ஒவ்வொரு இன்வாய்ஸுக்கும் ஒருமுறை.' },
  auto: { en: 'Send these automatically', ms: 'Hantar secara automatik', zh: '自动发送', ta: 'தானாக அனுப்பு' },
  preview: { en: 'Show what is due now', ms: 'Tunjuk yang perlu dihantar', zh: '查看现在该发哪些', ta: 'இப்போது அனுப்ப வேண்டியவற்றைக் காட்டு' },
  sendNow: { en: 'Send these now', ms: 'Hantar sekarang', zh: '立即发送', ta: 'இப்போது அனுப்பு' },
  nothingDue: { en: 'No reminder is due now.', ms: 'Tiada peringatan perlu dihantar sekarang.', zh: '现在没有需要发送的提醒。', ta: 'இப்போது அனுப்ப நினைவூட்டல் இல்லை.' },
  would_send: { en: 'Will be sent', ms: 'Akan dihantar', zh: '将发送', ta: 'அனுப்பப்படும்' }, sent: { en: 'Sent', ms: 'Dihantar', zh: '已发送', ta: 'அனுப்பப்பட்டது' },
  failed: { en: 'Not sent', ms: 'Tidak dihantar', zh: '发送失败', ta: 'அனுப்பப்படவில்லை' }, skipped: { en: 'Skipped', ms: 'Dilangkau', zh: '已跳过', ta: 'தவிர்க்கப்பட்டது' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
} satisfies Record<string, Text>
const bucketName = (b: string) => b === 'current' ? t(S.current) : t(S.days).replace('{0}', b)

function Reminders() {
  const auto = useFetch<{ enabled: boolean }>('/settings/payment-reminders')
  const toast = useToast()
  const a = useAction()
  const [run, setRun] = useState<{ dry_run: boolean; reminders: Reminder[] }>()
  const send = (dry_run: boolean) => a.run(async () => setRun(await api('POST', '/receivables/reminders/run', { dry_run })))
  const toggle = (enabled: boolean) => a.run(async () => { await api('PUT', '/settings/payment-reminders', { enabled }); auto.reload() })
  return (
    <PageSetup title={t(S.rem)} hint={t(S.remHint)} icon="bell">
      {auto.error ? <p role="alert" className="text-sm text-warn">{auto.error}</p> : <label className="flex min-h-11 items-center gap-2 text-sm font-semibold">
        <input type="checkbox" className="size-5 accent-(--accent)" checked={!!auto.data?.enabled} disabled={!auto.data || a.busy} onChange={e => { void toggle(e.target.checked).catch(x => toast.error(msg(x))) }} />{t(S.auto)}</label>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" disabled={a.busy} onClick={() => void send(true)}>{t(S.preview)}</button>
        {run?.dry_run && run.reminders.length > 0 && <button type="button" className="btn btn-primary" disabled={a.busy} onClick={() => void send(false)}>{t(S.sendNow)}</button>}
      </div>
      {run && (run.reminders.length === 0 ? <p role="status" className="text-sm">{t(S.nothingDue)}</p> : <ul role="status" className="grid gap-1 text-sm">{run.reminders.map(r => (
        <li key={r.invoice_no + r.level} className="tabular-nums">{r.invoice_no} · {r.customer} · {rm(r.balance)} · <span className={r.status === 'failed' || r.status === 'skipped' ? 'text-warn' : ''}>{t(S[r.status])}{r.detail ? `: ${r.detail}` : ''}</span></li>))}</ul>)}
      <ActionError err={a.err} onRetry={() => void send(true)} label={t(S.again)} />
    </PageSetup>
  )
}

interface ClaimRow { id: string; job_id: string; label: string; customer: string | null; amount: string; method: string; paid_on: string; has_slip: boolean }
// Customers who pressed "I have paid" on their order page. Each opens its order, where the shop records the money or says it did not arrive.
function ToCheck() {
  const s = useFetch<ClaimRow[]>(MOCK ? null : '/payment-claims')
  if (!s.data?.length) return null
  return (
    <section className="card mb-4" aria-label={t(S.check)}><h2 className="text-lg font-semibold">{t(S.check)}</h2><p className="mb-2 text-sm text-muted">{t(S.checkHint)}</p>
      <ul className="divide-y divide-hairline">{s.data.map(k => <li key={k.id}><a className="doc-row group" href={`#/deals/${k.job_id}`}>
        <span className="min-w-0"><span className="block">{k.customer ?? k.label}</span><span className="block text-sm text-muted">{k.label} · {methodName(k.method)}</span></span>
        <b className="tabular-nums">{rm(k.amount)}</b></a></li>)}</ul>
    </section>
  )
}

export function ReceivablesView({ owner }: { owner: boolean }) {
  useLang()
  const toast = useToast()
  const s = useFetch<Aging>('/receivables/aging')
  const d = s.data
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)}
        actions={<button type="button" className="btn" onClick={() => void download('/receivables/aging.csv', 'aging-report.csv').catch(e => toast.error(msg(e)))}>{t(S.csv)}</button>} />
      <ToCheck />
      <Async s={s} shape="table">
        {d && <>
          <div className="mb-4"><StatStrip label={t(S.owed)}>
            <StatTile title={t(S.owed)} value={rm(d.outstanding)} />
            {BUCKETS.map(b => <StatTile key={b} title={bucketName(b)} value={rm(d.totals[b])} warn={b !== 'current' && Number(d.totals[b]) > 0} />)}
          </StatStrip></div>
          {d.invoices.length === 0 ? <p className="card text-muted">{t(S.none)}</p> : <>
            <section aria-label={t(S.invoices)} className="mb-4"><h2 className="mb-2 text-lg font-semibold">{t(S.invoices)}</h2>
              <DataTable label={t(S.invoices)} caption={t(S.invoices)} rows={d.invoices} rowKey={i => i.invoice_no} cols={[
                { key: 'no', head: t(S.inv), mobile: 'title', cell: i => <a className="link" href={`#/deals/${i.job_id}`}>{i.invoice_no}</a> },
                { key: 'who', head: t(S.who), mobile: 'sub', cell: i => i.customer ?? '' },
                { key: 'due', head: t(S.due), mobile: 'meta', cell: i => i.due_on ?? '-' },
                { key: 'late', head: t(S.late), num: true, mobile: 'meta', cell: i => i.days_overdue ?? '-' },
                { key: 'bal', head: t(S.bal), num: true, mobile: 'badge', cell: i => rm(i.balance) }]} />
            </section>
            <section aria-label={t(S.byCust)} className="mb-4"><h2 className="mb-2 text-lg font-semibold">{t(S.byCust)}</h2>
              <DataTable label={t(S.byCust)} caption={t(S.byCust)} rows={d.customers} rowKey={c => c.customer} cols={[
                { key: 'who', head: t(S.who), mobile: 'title', cell: c => c.customer },
                ...BUCKETS.map(b => ({ key: b, head: bucketName(b), num: true, cell: (c: Aging['customers'][number]) => rm(c.buckets[b]) })),
                { key: 'tot', head: t(S.total), num: true, mobile: 'badge' as const, cell: c => rm(c.total) }]} />
            </section>
          </>}
        </>}
      </Async>
      {owner && <Reminders />}
      <BukkuCard owner={owner} />
      <AccountingCard />
    </>
  )
}
