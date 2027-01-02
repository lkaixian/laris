import { useEffect, useState } from 'react'
import { api, ApiError } from './api'
import { EXTRA, S as B, day, name, pay, payText, per as perText, rm } from './Billing'
import type { BillingData, Choice, PlanKey, Quote } from './Billing'
import { PRICE, Places, S as P, planPts } from './Pricing'
import type { Slots } from './Pricing'
import type { Per, Region } from './planMove'
import { ActionError, msg, useAction } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

/*
  One plan, just before paying (#/purchase?plan=pro&per=year). With online payment open (`d`), the server works out the amount and the button goes to Billplz.
  Without it, or for a plan that is arranged with us, the same page sends a request. It never asks for card or bank details: those are typed at the bank.
*/
const S = {
  method: { en: 'Payment method', ms: 'Cara bayaran', zh: '付款方式', ta: 'செலுத்தும் முறை' },
  fpx: { en: 'Online banking (FPX)', ms: 'Perbankan dalam talian (FPX)', zh: '网上银行（FPX）', ta: 'இணைய வங்கி (FPX)' },
  soon: { en: 'Online payment is not open yet', ms: 'Bayaran dalam talian belum dibuka', zh: '在线付款尚未开放', ta: 'இணையக் கட்டணம் இன்னும் திறக்கப்படவில்லை' },
  soonP: { en: 'Send your order now. We email you how to pay and open the plan after that. You pay nothing on this page.', ms: 'Hantar pesanan anda sekarang. Kami akan e-mel cara membayar dan membuka pelan selepas itu. Anda tidak membayar apa-apa di halaman ini.', zh: '现在提交订单，我们会通过邮件告诉您付款方式，之后开通套餐。您在此页面无需付款。', ta: 'உங்கள் ஆர்டரை இப்போது அனுப்புங்கள். எப்படிச் செலுத்துவது என்று மின்னஞ்சல் அனுப்பி, பிறகு திட்டத்தைத் திறப்போம். இந்தப் பக்கத்தில் எதுவும் செலுத்த வேண்டாம்.' },
  talk: { en: 'Tell us what you need', ms: 'Beritahu kami keperluan anda', zh: '告诉我们您的需求', ta: 'உங்கள் தேவையைச் சொல்லுங்கள்' },
  talkP: { en: 'We answer by email. You pay nothing now.', ms: 'Kami membalas melalui e-mel. Tiada bayaran sekarang.', zh: '我们会通过邮件答复。现在无需付款。', ta: 'மின்னஞ்சலில் பதிலளிப்போம். இப்போது எதுவும் செலுத்த வேண்டாம்.' },
  seats: { en: 'How many people will use LARIS', ms: 'Berapa orang akan guna LARIS', zh: '多少人使用 LARIS', ta: 'எத்தனை பேர் LARIS பயன்படுத்துவார்கள்' },
  note: { en: 'Note (optional)', ms: 'Nota (pilihan)', zh: '备注（可选）', ta: 'குறிப்பு (விருப்பம்)' },
  sum: { en: 'Summary', ms: 'Ringkasan', zh: '摘要', ta: 'சுருக்கம்' },
  due: { en: 'Total due today', ms: 'Jumlah perlu dibayar hari ini', zh: '今日应付总额', ta: 'இன்று செலுத்த வேண்டிய மொத்தம்' },
  price: { en: 'Price', ms: 'Harga', zh: '价格', ta: 'விலை' },
  send: { en: 'Send order', ms: 'Hantar pesanan', zh: '提交订单', ta: 'ஆர்டரை அனுப்பு' },
  ask: { en: 'Send request', ms: 'Hantar permohonan', zh: '发送申请', ta: 'கோரிக்கையை அனுப்பு' },
  busy: { en: 'Sending...', ms: 'Menghantar...', zh: '正在发送...', ta: 'அனுப்புகிறது...' },
  later: { en: 'Change at the next bill', ms: 'Tukar pada bil seterusnya', zh: '下一张账单起更改', ta: 'அடுத்த பில்லில் மாற்று' },
  seatsBad: { en: 'Seats must be a whole number from 1 to 1000.', ms: 'Bilangan tempat mesti nombor bulat dari 1 hingga 1000.', zh: '席位数必须是 1 到 1000 之间的整数。', ta: 'இடங்கள் 1 முதல் 1000 வரையிலான முழு எண்ணாக இருக்க வேண்டும்.' },
  noMail: { en: 'Your account needs a verified email before we can send a licence. Add a verified email to the owner account, then try again.', ms: 'Akaun anda memerlukan e-mel yang disahkan sebelum kami boleh menghantar lesen. Tambah e-mel yang disahkan pada akaun pemilik, kemudian cuba lagi.', zh: '您的账户需要已验证的邮箱，我们才能发送许可证。请为所有者账户添加已验证的邮箱，然后重试。', ta: 'நாங்கள் உரிமத்தை அனுப்பும் முன் உங்கள் கணக்கிற்கு சரிபார்க்கப்பட்ட மின்னஞ்சல் தேவை. உரிமையாளர் கணக்கில் சரிபார்க்கப்பட்ட மின்னஞ்சலைச் சேர்த்து, மீண்டும் முயற்சிக்கவும்.' },
  useFree: { en: 'Use the Free plan', ms: 'Guna pelan Percuma', zh: '使用免费套餐', ta: 'இலவசத் திட்டத்தைப் பயன்படுத்து' },
} satisfies Record<string, Text>

const why = (q: Quote) => q.kind === 'same' ? t(B.same)
  : q.kind === 'later' ? t({ en: `Nothing to pay now. Your current plan stays until ${day(q.covers_from)}, then this one starts.`, ms: `Tiada bayaran sekarang. Pelan semasa anda kekal hingga ${day(q.covers_from)}, kemudian pelan ini bermula.`, zh: `现在无需付款。当前套餐保留至 ${day(q.covers_from)}，之后开始使用此套餐。`, ta: `இப்போது எதுவும் செலுத்த வேண்டாம். தற்போதைய திட்டம் ${day(q.covers_from)} வரை இருக்கும், பிறகு இது தொடங்கும்.` })
  : q.kind === 'change' && q.credit_sen > 0 ? t({ en: `Covers ${day(q.covers_from)} to ${day(q.covers_to)}. ${rm(q.credit_sen)} is taken off for the days you already paid for.`, ms: `Meliputi ${day(q.covers_from)} hingga ${day(q.covers_to)}. ${rm(q.credit_sen)} ditolak untuk hari yang telah anda bayar.`, zh: `涵盖 ${day(q.covers_from)} 至 ${day(q.covers_to)}。已扣除您已付天数的 ${rm(q.credit_sen)}。`, ta: `${day(q.covers_from)} முதல் ${day(q.covers_to)} வரை. நீங்கள் ஏற்கனவே செலுத்திய நாட்களுக்கு ${rm(q.credit_sen)} கழிக்கப்பட்டது.` })
  : q.kind === 'change' ? t({ en: `The difference for the days left. Your plan still ends on ${day(q.covers_to)}.`, ms: `Beza harga untuk hari yang tinggal. Pelan anda masih tamat pada ${day(q.covers_to)}.`, zh: `只付剩余天数的差价。套餐仍于 ${day(q.covers_to)} 到期。`, ta: `மீதமுள்ள நாட்களுக்கான வித்தியாசம். உங்கள் திட்டம் ${day(q.covers_to)} அன்றே முடியும்.` })
  : t({ en: `Covers ${day(q.covers_from)} to ${day(q.covers_to)}.`, ms: `Meliputi ${day(q.covers_from)} hingga ${day(q.covers_to)}.`, zh: `涵盖 ${day(q.covers_from)} 至 ${day(q.covers_to)}。`, ta: `${day(q.covers_from)} முதல் ${day(q.covers_to)} வரை.` })

/** `d`: only when this business can pay online here. `onFree`: only when a place on Free can be taken at once. */
export const noLimit = (plan: string) => plan === 'pro' || plan === 'enterprise'  // on people: seats None in src/license.py
export function Checkout({ plan, per: first, region, d, seats: n0, slots, onSent, onFree }: { plan: string; per: Per; region: Region; d?: BillingData; seats: number; slots?: Slots; onSent: () => void; onFree?: () => Promise<void> }) {
  useLang()
  const priced = plan in PRICE.month && region === 'my', online = priced ? d : undefined, start = online?.subscription?.next ?? online?.subscription
  const [c, setC] = useState<Choice>({ plan: plan as PlanKey, period: start?.plan === plan && first === 'month' ? start.period : first, addons: start?.addons ?? {} })
  const extras = Object.entries(online?.addons ?? {}).filter(([k]) => k !== 'seats' || !noLimit(plan))
  const [q, setQ] = useState<Quote>()
  const [bad, setBad] = useState('')
  const [later, setLater] = useState('')
  const [seats, setSeats] = useState(String(n0))
  const [note, setNote] = useState('')
  const a = useAction()
  const pays = !!online
  useEffect(() => {
    if (!pays) return
    let live = true
    setQ(undefined); setBad('')
    const h = setTimeout(() => api<Quote>('POST', '/license/quote', c).then(r => { if (live) setQ(r) }, e => { if (live) setBad(msg(e)) }), 250)
    return () => { live = false; clearTimeout(h) }
  }, [c, pays])
  const go = () => a.run(async () => {
    if (onFree) return onFree()
    if (pays) {
      if (!q || q.kind === 'same') return
      const r = await api<{ url?: string; later?: string }>('POST', '/license/checkout', c)
      return r.url ? pay(r.url) : setLater(r.later ?? '')
    }
    const n = Number(seats)
    if (!Number.isInteger(n) || n < 1 || n > 1000) throw new Error(t(S.seatsBad))
    try { await api('POST', '/license/request', { plan, seats: n, note: [region === 'sg' ? 'Singapore.' : region === 'global' ? 'Outside Malaysia.' : '', priced && c.period === 'year' ? 'Pays yearly.' : '', note.trim()].filter(Boolean).join(' ') || undefined }) }  // the note is read by the LARIS team
    catch (e) { throw e instanceof ApiError && e.code === 'email_needed' ? new Error(t(S.noMail)) : e }
    onSent()
  })
  if (later) return <div role="status" className="card max-w-xl border-l-4 border-l-accent"><p>{t({ en: `Done. ${name(plan)} starts on ${day(later)}. Until then nothing changes.`, ms: `Siap. ${name(plan)} bermula pada ${day(later)}. Sehingga itu tiada apa berubah.`, zh: `完成。${name(plan)} 将于 ${day(later)} 开始，在此之前一切不变。`, ta: `முடிந்தது. ${name(plan)} ${day(later)} அன்று தொடங்கும். அதுவரை எதுவும் மாறாது.` })}</p><p className="mt-3"><a className="link" href="#/licence">{t(B.back)}</a></p></div>
  const sen = (p: Per) => PRICE[p][plan as PlanKey] * 100
  const row = (label: string, value: string, strong = false) => <div className={`flex flex-wrap items-baseline justify-between gap-x-3 ${strong ? 'text-lg font-semibold' : 'text-sm'}`}><dt>{label}</dt><dd className="tabular-nums">{value}</dd></div>
  return (
    <form className="grid items-start gap-5 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]" onSubmit={e => { e.preventDefault(); void go() }}>
      <div className="grid gap-5">
        {online?.sandbox && <p className="text-sm text-warn">{t(B.sandbox)}</p>}
        {priced && <fieldset className="card"><legend className="sr-only">{t(P.billing)}</legend>
          <div className="grid gap-2.5">{(['month', 'year'] as const).map(p => (
            <label key={p} className="pick pick-plan"><input type="radio" name="per" className="size-5 shrink-0" checked={c.period === p} onChange={() => setC({ ...c, period: p })} />
              <span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-2"><b>{t(P[p === 'month' ? 'monthly' : 'yearly'])}</b>{p === 'year' && <span className="badge">{t(P.free2)}</span>}</span>
                {p === 'year' && <span className="block text-sm font-normal text-muted tabular-nums">{rm(Math.round(sen('year') / 12))} {perText('month')}</span>}</span>
              <span className="shrink-0 text-right font-semibold tabular-nums">{rm(sen(p))}</span></label>))}</div>
        </fieldset>}
        {extras.length > 0 && <fieldset className="card"><legend className="sr-only">{t(B.extras)}</legend>
          <h2 className="font-semibold" aria-hidden>{t(B.extras)}</h2>
          <div className="grid gap-2">{extras.map(([k, x]) => (
            <label key={k} className="flex flex-wrap items-center justify-between gap-2 border-b border-soft py-2">
              <span>{t(EXTRA[k]?.(x.unit) ?? { en: k, ms: k })} <span className="text-sm text-muted tabular-nums">{rm(x[c.period])} {perText(c.period)}</span></span>
              <input className="input w-24" type="number" min={0} max={100} inputMode="numeric" value={c.addons[k] || ''} placeholder="0"
                onChange={e => { const n = Math.min(100, Math.max(0, Math.trunc(Number(e.target.value)) || 0)), rest = { ...c.addons }; delete rest[k]; setC({ ...c, addons: n ? { ...rest, [k]: n } : rest }) }} />
            </label>))}</div>
        </fieldset>}
        {!onFree && <section aria-labelledby="co-pay" className="card grid gap-3">
          <h2 id="co-pay" className="font-semibold">{t(priced ? S.method : S.talk)}</h2>
          <div><p className="font-semibold">{priced ? t(pays ? S.fpx : S.soon) : ''}</p><p className="text-sm text-muted">{t(pays ? B.how : priced ? S.soonP : S.talkP)}</p></div>
          {!pays && <>
            {!noLimit(plan) && <label className="grid gap-1 text-sm font-semibold">{t(S.seats)}<input className="input w-32 font-normal" type="number" min={1} max={1000} inputMode="numeric" value={seats} onChange={e => setSeats(e.target.value)} /></label>}
            <label className="grid gap-1 text-sm font-semibold">{t(S.note)}<textarea className="input min-h-20 py-2 font-normal" maxLength={500} value={note} onChange={e => setNote(e.target.value)} /></label></>}
        </section>}
      </div>
      <section aria-labelledby="co-sum" className="card grid gap-4 lg:sticky lg:top-6">
        <h2 id="co-sum" className="font-semibold">{t(S.sum)}</h2>
        <div><p className="text-lg font-semibold">{plan === 'enterprise' ? 'LARIS Enterprise' : plan === 'free' ? 'LARIS Free' : name(plan)}</p><Places s={slots} />
          <ul className="mt-2 grid gap-1 text-sm text-muted">{planPts(plan).map(x => <li key={x.en}>{t(x)}</li>)}</ul></div>
        <div aria-live="polite" className="grid gap-3 border-t border-soft pt-4">
          {bad ? <p role="alert" className="text-warn">{bad}</p> : pays && !q ? <p className="text-muted">{t({ en: 'Working out the price...', ms: 'Mengira harga...', zh: '正在计算价格...', ta: 'விலையைக் கணக்கிடுகிறது...' })}</p> : <>
            <dl className="grid gap-1">{priced ? row(t(S.price), `${rm(sen(c.period))} ${perText(c.period)}`, !pays) : plan === 'free' && row(t(S.price), 'RM 0', true)}
              {online && Object.entries(c.addons).map(([k, n]) => extras.some(([x]) => x === k) && <div key={k}>{row(`${t(EXTRA[k]?.(online.addons[k].unit) ?? { en: k, ms: k })} × ${n}`, rm(online.addons[k][c.period] * n))}</div>)}
              {q && row(t(S.due), rm(q.amount_sen), true)}</dl>
            {q && <p className="text-sm">{why(q)}</p>}
            {priced && !pays && <p className="text-sm text-muted">{t(P.indicative)}</p>}
            {q?.kind !== 'same' && <button type="submit" className="btn btn-primary min-h-11 w-full" aria-disabled={a.busy || undefined}>
              {a.busy ? t(S.busy) : onFree ? t(S.useFree) : q ? q.kind === 'later' ? t(S.later) : payText(q.amount_sen) : t(priced ? S.send : S.ask)}</button>}
          </>}
          <ActionError err={a.err} onRetry={() => void go()} label={t(B.again)} />
        </div>
      </section>
    </form>
  )
}
