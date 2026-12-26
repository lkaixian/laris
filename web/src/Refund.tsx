import { useId, useState } from 'react'
import { api } from './api'
import { ActionError, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Refunds of LARIS's own bills. The rules are on /terms#refunds and in src/api/billing.py; the server decides what can be paid back.
export interface RefundState { state: 'can' | 'asked' | 'paid'; sen: number; ends: string | null }
const rm = (sen: number) => `RM ${(sen / 100).toLocaleString('en-MY', { minimumFractionDigits: 2 })}`
const day = (s: string) => new Date(s).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' })
const S = {
  ask: { en: 'Get a refund', ms: 'Dapatkan bayaran balik', zh: '申请退款', ta: 'பணத்தைத் திரும்பப் பெறு' },
  back: { en: 'Go back', ms: 'Kembali', zh: '返回', ta: 'திரும்பு' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
  account: { en: 'Bank, account number and account name', ms: 'Bank, nombor akaun dan nama akaun', zh: '银行、账号和户名', ta: 'வங்கி, கணக்கு எண், கணக்குப் பெயர்' },
  hint: { en: 'An account in the name of the business or its owner. We delete it once the refund is paid.', ms: 'Akaun atas nama perniagaan atau pemiliknya. Kami memadamnya selepas bayaran balik dibuat.', zh: '须为企业或店主名下的账户。退款付出后，我们会删除这些信息。', ta: 'வணிகம் அல்லது அதன் உரிமையாளர் பெயரிலுள்ள கணக்கு. பணம் திரும்பச் செலுத்தப்பட்டதும் இதை நீக்குவோம்.' },
  rules: { en: 'Refund rules', ms: 'Peraturan bayaran balik', zh: '退款规则', ta: 'பணம் திரும்பப் பெறும் விதிகள்' },
  photos: { en: 'These photo reads are taken back at once.', ms: 'Bacaan foto ini diambil balik serta-merta.', zh: '这些照片识别次数会立即收回。', ta: 'இந்தப் படம் வாசிப்புகள் உடனே திரும்ப எடுக்கப்படும்.' },
  now: { en: 'Your plan ends at once. Your records stay.', ms: 'Pelan anda tamat serta-merta. Rekod anda kekal.', zh: '套餐会立即结束，您的记录会保留。', ta: 'உங்கள் திட்டம் உடனே முடியும். உங்கள் பதிவுகள் இருக்கும்.' },
} satisfies Record<string, Text>

export function RefundLine({ no, r, onDone }: { no: string; r: RefundState; onDone: () => void }) {
  useLang()
  const [open, setOpen] = useState(false)
  const [to, setTo] = useState('')
  const a = useAction(), toast = useToast(), id = useId()
  if (r.state !== 'can') return (
    <p className="w-full text-muted">{t(r.state === 'paid'
      ? { en: `${rm(r.sen)} was paid back.`, ms: `${rm(r.sen)} telah dibayar balik.`, zh: `已退款 ${rm(r.sen)}。`, ta: `${rm(r.sen)} திரும்பச் செலுத்தப்பட்டது.` }
      : { en: `Refund of ${rm(r.sen)} asked for. We pay it within 14 days.`, ms: `Bayaran balik ${rm(r.sen)} telah dimohon. Kami membayarnya dalam 14 hari.`, zh: `已申请退款 ${rm(r.sen)}，我们会在 14 天内付出。`, ta: `${rm(r.sen)} திரும்பக் கேட்கப்பட்டது. 14 நாட்களுக்குள் செலுத்துவோம்.` })}</p>
  )
  if (!open) return <p className="w-full"><button type="button" className="link min-h-11" onClick={() => setOpen(true)}>{t(S.ask)}<span className="sr-only"> {no}</span></button></p>
  const go = () => a.run(async () => {
    await api('POST', '/license/refund', { bill: no, sen: r.sen, pay_to: to.trim() })
    toast(t({ en: 'Refund asked for. We have emailed you.', ms: 'Bayaran balik telah dimohon. Kami telah menghantar e-mel kepada anda.', zh: '已申请退款，我们已发邮件给您。', ta: 'பணம் திரும்பக் கேட்கப்பட்டது. உங்களுக்கு மின்னஞ்சல் அனுப்பினோம்.' }))
    onDone()
  })
  const ends = r.ends && new Date(r.ends) > new Date() ? r.ends : null
  return (
    <form className="mt-2 w-full rounded border border-soft p-3" onSubmit={e => { e.preventDefault(); void go() }}>
      <p className="font-semibold">{t({ en: `You get ${rm(r.sen)} back.`, ms: `Anda mendapat balik ${rm(r.sen)}.`, zh: `您将收到退款 ${rm(r.sen)}。`, ta: `உங்களுக்கு ${rm(r.sen)} திரும்பக் கிடைக்கும்.` })}</p>
      <p className="mt-1">{t(!r.ends ? S.photos : ends ? { en: `Your plan ends on ${day(ends)}. Your records stay.`, ms: `Pelan anda tamat pada ${day(ends)}. Rekod anda kekal.`, zh: `套餐将于 ${day(ends)} 结束，您的记录会保留。`, ta: `உங்கள் திட்டம் ${day(ends)} அன்று முடியும். உங்கள் பதிவுகள் இருக்கும்.` } : S.now)}{' '}
        <a className="link" href={`/terms${locale().startsWith('ms') ? '?lang=ms' : ''}#refunds`} target="_blank" rel="noreferrer">{t(S.rules)}</a></p>
      <label className="mt-3 block font-semibold" htmlFor={id}>{t(S.account)}</label>
      <input id={id} className="input mt-1 w-full" value={to} onChange={e => setTo(e.target.value)} required minLength={8} maxLength={200} autoComplete="off" aria-describedby={`${id}-h`} />
      <p id={`${id}-h`} className="mt-1 text-xs text-muted">{t(S.hint)}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="submit" className="btn btn-danger" aria-disabled={a.busy || undefined}>{t(S.ask)}</button>
        <button type="button" className="btn" onClick={() => setOpen(false)}>{t(S.back)}</button>
      </div>
      <ActionError err={a.err} onRetry={onDone} label={t(S.again)} />
    </form>
  )
}

// Issue licences: refunds the LARIS team still has to pay by bank transfer. Nothing is shown when there are none.
interface Waiting { bill: string; org: string; email: string | null; kind: string; sen: number; pay_to: string; asked_at: string; pay_by: string }
export function RefundsToPay() {
  useLang()
  const s = useFetch<Waiting[]>('/license/admin/refunds')
  if (s.error) return <p role="alert" className="card mt-6 border-warn bg-warn-bg text-warn">{s.error}</p>
  if (!s.data?.length) return null
  return (
    <section aria-labelledby="iss-refunds" className="mt-6">
      <h2 id="iss-refunds" className="mb-1 text-lg font-semibold">{t({ en: 'Refunds to pay', ms: 'Bayaran balik untuk dibuat', zh: '待付退款' })} ({s.data.length})</h2>
      <p className="mb-3 text-sm text-muted">{t({ en: 'Pay by bank transfer, only to an account in the name of the business or its owner. If the name is another one, email the owner first.', ms: 'Bayar melalui pindahan bank, hanya ke akaun atas nama perniagaan atau pemiliknya. Jika namanya lain, e-mel pemilik dahulu.', zh: '通过银行转账付款，且只付给企业或店主名下的账户。如户名不符，请先发邮件给店主确认。' })}</p>
      <ul className="grid gap-3">{s.data.map(x => <Pay key={x.bill} x={x} onDone={s.reload} />)}</ul>
    </section>
  )
}
function Pay({ x, onDone }: { x: Waiting; onDone: () => void }) {
  const [ref, setRef] = useState('')
  const a = useAction(), id = useId()
  const late = new Date(x.pay_by) < new Date()
  const go = () => a.run(async () => { await api('POST', `/license/admin/refunds/${x.bill}/paid`, { reference: ref.trim() }); onDone() })
  return (
    <li className={`card ${late ? 'border-l-4 border-l-amber' : ''}`}>
      <p className="font-semibold">{x.org}: {rm(x.sen)}</p>
      <p className="text-sm text-muted">{x.bill}{x.email && ` · ${x.email}`} · {t({ en: `pay by ${day(x.pay_by)}`, ms: `bayar sebelum ${day(x.pay_by)}`, zh: `请于 ${day(x.pay_by)} 前付款` })}{late && ` · ${t({ en: 'late', ms: 'lewat', zh: '已逾期' })}`}</p>
      <p className="mt-2 break-words">{x.pay_to}</p>
      <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go() }}>
        <div className="min-w-0 flex-1"><label className="block text-sm font-semibold" htmlFor={id}>{t({ en: 'Bank reference', ms: 'Rujukan bank', zh: '银行参考号' })}</label>
          <input id={id} className="input w-full" value={ref} onChange={e => setRef(e.target.value)} required minLength={3} maxLength={100} autoComplete="off" /></div>
        <button type="submit" className="btn btn-primary" aria-disabled={a.busy || undefined}>{t({ en: 'I have paid it', ms: 'Saya sudah membayarnya', zh: '我已付款' })}</button>
      </form>
      <ActionError err={a.err} onRetry={() => void go()} label={t(S.again)} />
    </li>
  )
}
