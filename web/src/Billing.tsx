import { useEffect, useState } from 'react'
import { api } from './api'
import { ActionError, msg, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { PLANS } from './Pricing'
import { RefundLine } from './Refund'
import type { RefundState } from './Refund'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// LARIS's own plan bills (src/api/billing.py). The server works out every amount; this page only shows it.
type Period = 'month' | 'year'
type PlanKey = 'starter' | 'standard' | 'pro'
interface Choice { plan: PlanKey; period: Period; addons: Record<string, number> }
interface Bill extends Choice { no: string; status: 'open' | 'paid'; kind: string; amount_sen: number; url: string; due_at: string; covers_from: string; covers_to: string; paid_at: string | null; refund?: RefundState | null }
export interface Slots { left: number; of: number }  // places on a plan (src/slots.py)
export interface BillingData {
  slots?: Record<string, Slots>
  available: boolean; sandbox: boolean; grace_days: number; prices: Record<Period, Record<PlanKey, number>>
  addons: Record<string, { unit: number; month: number; year: number }>
  subscription: (Choice & { renew: boolean; next: Choice | null; paid_until: string; bills_from: string; next_sen: number }) | null
  photos: { unit: number; max: number; sen: number; bought: number } | null
  bills: Bill[]
}
interface Quote { kind: 'start' | 'renew' | 'change' | 'later' | 'same'; amount_sen: number; credit_sen: number; covers_from: string; covers_to: string }

const S = {
  h: { en: 'Plan and bills', ms: 'Pelan dan bil', zh: '套餐与账单', ta: 'திட்டமும் பில்களும்' },
  month: { en: 'Monthly', ms: 'Bulanan', zh: '按月', ta: 'மாதந்தோறும்' }, year: { en: 'Yearly', ms: 'Tahunan', zh: '按年', ta: 'ஆண்டுதோறும்' },
  period: { en: 'Pay every', ms: 'Bayar setiap', zh: '付款周期', ta: 'செலுத்தும் காலம்' },
  yearNote: { en: 'A year costs ten months.', ms: 'Setahun berharga sepuluh bulan.', zh: '按年只付 10 个月的钱。', ta: 'ஓராண்டுக்குப் பத்து மாத விலை.' },
  plan: { en: 'Plan', ms: 'Pelan', zh: '套餐', ta: 'திட்டம்' },
  extras: { en: 'Add-ons', ms: 'Tambahan', zh: '附加项', ta: 'கூடுதல்கள்' },
  change: { en: 'Change plan', ms: 'Tukar pelan', zh: '更改套餐', ta: 'திட்டத்தை மாற்று' },
  cancel: { en: 'Cancel plan', ms: 'Batalkan pelan', zh: '取消套餐', ta: 'திட்டத்தை ரத்து செய்' },
  keep: { en: 'Keep my plan', ms: 'Kekalkan pelan saya', zh: '保留我的套餐', ta: 'என் திட்டத்தை வைத்திரு' },
  undo: { en: 'Keep the current plan', ms: 'Kekalkan pelan semasa', zh: '保留当前套餐', ta: 'தற்போதைய திட்டத்தை வைத்திரு' },
  back: { en: 'Go back', ms: 'Kembali', zh: '返回', ta: 'திரும்பு' },
  how: { en: 'Pay with online banking (FPX) on Billplz. You approve each payment yourself; nothing is taken automatically.', ms: 'Bayar melalui perbankan dalam talian (FPX) di Billplz. Anda meluluskan setiap bayaran sendiri; tiada apa ditolak secara automatik.', zh: '通过 Billplz 用网上银行（FPX）付款。每笔付款都由您亲自确认，不会自动扣款。', ta: 'Billplz இல் இணைய வங்கி (FPX) மூலம் செலுத்துங்கள். ஒவ்வொரு கட்டணத்தையும் நீங்களே ஒப்புதல் அளிப்பீர்கள்; எதுவும் தானாகக் கழிக்கப்படாது.' },
  sandbox: { en: 'Test mode: no real money moves. Only the LARIS team sees this.', ms: 'Mod ujian: tiada wang sebenar bergerak. Hanya pasukan LARIS melihat ini.', zh: '测试模式：不会有真实资金流动。只有 LARIS 团队能看到。', ta: 'சோதனை முறை: உண்மைப் பணம் நகராது. LARIS குழு மட்டுமே இதைப் பார்க்கும்.' },
  bills: { en: 'Bills', ms: 'Bil', zh: '账单', ta: 'பில்கள்' },
  receipt: { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
  checkNow: { en: 'I have paid, check now', ms: 'Saya sudah bayar, semak sekarang', zh: '我已付款，立即检查', ta: 'நான் செலுத்திவிட்டேன், இப்போது சரிபார்' },
  asking: { en: 'Asking Billplz about your payment...', ms: 'Bertanya kepada Billplz tentang bayaran anda...', zh: '正在向 Billplz 查询您的付款...', ta: 'உங்கள் கட்டணம் குறித்து Billplz இடம் கேட்கிறது...' },
  got: { en: 'Payment received. Your plan is active.', ms: 'Bayaran diterima. Pelan anda aktif.', zh: '已收到付款，套餐已生效。', ta: 'கட்டணம் பெறப்பட்டது. உங்கள் திட்டம் செயலில் உள்ளது.' },
  notYet: { en: 'Billplz has not confirmed a payment yet. If your bank took the money, check again in a few minutes; do not pay twice.', ms: 'Billplz belum mengesahkan bayaran. Jika bank anda telah menolak wang, semak semula dalam beberapa minit; jangan bayar dua kali.', zh: 'Billplz 尚未确认付款。如果银行已扣款，请几分钟后再检查，不要重复付款。', ta: 'Billplz இன்னும் கட்டணத்தை உறுதிப்படுத்தவில்லை. வங்கி பணம் கழித்திருந்தால் சில நிமிடங்களில் மீண்டும் சரிபாருங்கள்; இருமுறை செலுத்த வேண்டாம்.' },
  noPay: { en: 'You were not charged. You can pay when you are ready.', ms: 'Anda tidak dicaj. Anda boleh bayar apabila bersedia.', zh: '您未被扣款，准备好后可再付款。', ta: 'உங்களிடம் கட்டணம் வசூலிக்கப்படவில்லை. தயாரானதும் செலுத்தலாம்.' },
  same: { en: 'This is what you have now.', ms: 'Ini pelan anda sekarang.', zh: '这是您当前的套餐。', ta: 'இதுவே உங்கள் தற்போதைய திட்டம்.' },
} satisfies Record<string, Text>
const EXTRA: Record<string, (n: number) => Text> = {
  seats: () => ({ en: 'Extra user', ms: 'Pengguna tambahan', zh: '额外用户', ta: 'கூடுதல் பயனர்' }),
  storage: n => ({ en: `Extra storage, ${n} GB each`, ms: `Storan tambahan, ${n} GB setiap satu`, zh: `额外存储，每份 ${n} GB`, ta: `கூடுதல் சேமிப்பகம், ஒவ்வொன்றும் ${n} GB` }),
  ai: n => ({ en: `Extra AI messages, ${n.toLocaleString()} a month each`, ms: `Mesej AI tambahan, ${n.toLocaleString()} sebulan setiap satu`, zh: `额外 AI 消息，每份每月 ${n.toLocaleString()} 次`, ta: `கூடுதல் AI செய்திகள், ஒவ்வொன்றும் மாதம் ${n.toLocaleString()}` }),
}
const rm = (sen: number) => `RM ${(sen / 100).toLocaleString('en-MY', { minimumFractionDigits: 2 })}`
const day = (s: string) => new Date(s).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' })
const name = (k: string) => PLANS.find(p => p.key === k)?.name ?? k
const per = (p: Period) => t(p === 'month' ? { en: 'a month', ms: 'sebulan', zh: '每月', ta: 'மாதத்திற்கு' } : { en: 'a year', ms: 'setahun', zh: '每年', ta: 'ஆண்டுக்கு' })
const payText = (sen: number) => t({ en: `Pay ${rm(sen)}`, ms: `Bayar ${rm(sen)}`, zh: `支付 ${rm(sen)}`, ta: `${rm(sen)} செலுத்து` })
const pay = (url: string) => window.location.assign(url)

// The Licence page and the halted screen: what is paid, what is due, and the one button that matters.
export const useBilling = (owner: boolean) => useFetch<BillingData>(owner ? '/license/billing' : null)
export function BillingCard({ s, onPaid, halted, due }: { s: ReturnType<typeof useBilling>; onPaid: () => void; halted?: boolean; due?: boolean }) {
  useLang()
  const a = useAction()
  const toast = useToast()
  const came = /paid=([01])/.exec(location.hash)?.[1]
  const [note, setNote] = useState<Text | null>(came === '1' ? S.asking : came === '0' ? S.noPay : null)
  const [sure, setSure] = useState(false)
  const check = () => a.run(async () => {
    const r = await api<{ result: string }>('POST', '/license/billing/check')
    // 'none': the notice reached us before the browser came back, so there is no open bill any more
    const ok = r.result === 'paid' || r.result === 'already' || (r.result === 'none' && came === '1')
    setNote(ok ? S.got : S.notYet)
    if (ok) { s.reload(); onPaid() }
  })
  useEffect(() => { if (came === '1') void check() }, [])  // once, when the bank sends the owner back
  const d = s.data
  if (!d || (!d.available && !d.subscription)) return null
  const past = due || halted  // the server's clock decides, not this browser's
  const sub = d.subscription, open = d.bills.find(b => b.status === 'open' && b.kind !== 'photos'), old = d.bills.filter(b => b.status === 'paid')
  const payNow = !open && past && sub ? sub.next ?? sub : null  // due, but its bill is not made yet or was closed
  const makeBill = () => a.run(async () => { const r = await api<{ url?: string }>('POST', '/license/checkout', { plan: payNow!.plan, period: payNow!.period, addons: payNow!.addons }); if (r.url) pay(r.url) })
  const set = (on: boolean) => a.run(async () => { await api('POST', '/license/renewal', { on }); setSure(false); s.reload(); onPaid(); toast(t(on ? { en: 'Your plan will renew.', ms: 'Pelan anda akan diperbaharui.', zh: '套餐将续期。', ta: 'உங்கள் திட்டம் புதுப்பிக்கப்படும்.' } : { en: 'Plan cancelled. No more bills.', ms: 'Pelan dibatalkan. Tiada lagi bil.', zh: '套餐已取消，不再出账单。', ta: 'திட்டம் ரத்து. இனி பில்கள் இல்லை.' })) })
  return (
    <section aria-labelledby="bill-h" className="card mt-4 max-w-xl" data-guide="lic-billing">
      <h2 id="bill-h" className="font-semibold">{t(S.h)}</h2>
      {d.sandbox && <p className="mt-1 text-sm text-warn">{t(S.sandbox)}</p>}
      {note && <p role="status" className="mt-2 rounded border border-soft p-3 text-sm">{t(note)}</p>}
      {sub && <p className="mt-2">{!sub.renew
        ? t({ en: `${name(sub.plan)} is cancelled. It works until ${day(sub.paid_until)}, then changes pause.`, ms: `${name(sub.plan)} telah dibatalkan. Ia berfungsi hingga ${day(sub.paid_until)}, kemudian perubahan dijeda.`, zh: `${name(sub.plan)} 已取消，可使用至 ${day(sub.paid_until)}，之后将暂停修改。`, ta: `${name(sub.plan)} ரத்து செய்யப்பட்டது. ${day(sub.paid_until)} வரை இயங்கும், பிறகு மாற்றங்கள் இடைநிறுத்தப்படும்.` })
        : past ? t({ en: `${name(sub.plan)} was paid until ${day(sub.paid_until)}.`, ms: `${name(sub.plan)} dibayar hingga ${day(sub.paid_until)}.`, zh: `${name(sub.plan)} 的付款截至 ${day(sub.paid_until)}。`, ta: `${name(sub.plan)} ${day(sub.paid_until)} வரை செலுத்தப்பட்டிருந்தது.` })
        : open ? t({ en: `${name(sub.plan)} is paid until ${day(sub.paid_until)}.`, ms: `${name(sub.plan)} telah dibayar hingga ${day(sub.paid_until)}.`, zh: `${name(sub.plan)} 已付款至 ${day(sub.paid_until)}。`, ta: `${name(sub.plan)} ${day(sub.paid_until)} வரை செலுத்தப்பட்டுள்ளது.` })
        : t({ en: `${name(sub.plan)} is paid until ${day(sub.paid_until)}. The next bill, ${rm(sub.next_sen)}, comes by email from ${day(sub.bills_from)}.`, ms: `${name(sub.plan)} telah dibayar hingga ${day(sub.paid_until)}. Bil seterusnya, ${rm(sub.next_sen)}, dihantar melalui e-mel mulai ${day(sub.bills_from)}.`, zh: `${name(sub.plan)} 已付款至 ${day(sub.paid_until)}。下一张账单 ${rm(sub.next_sen)} 将从 ${day(sub.bills_from)} 起通过电邮发送。`, ta: `${name(sub.plan)} ${day(sub.paid_until)} வரை செலுத்தப்பட்டுள்ளது. அடுத்த பில் ${rm(sub.next_sen)}, ${day(sub.bills_from)} முதல் மின்னஞ்சலில் வரும்.` })}</p>}
      {sub?.next && <p className="mt-1 text-sm text-muted">{t({ en: `Changes to ${name(sub.next.plan)} at the next bill.`, ms: `Bertukar ke ${name(sub.next.plan)} pada bil seterusnya.`, zh: `下一张账单起改为 ${name(sub.next.plan)}。`, ta: `அடுத்த பில்லில் ${name(sub.next.plan)} ஆக மாறும்.` })} <button type="button" className="link" onClick={() => set(true)}>{t(S.undo)}</button></p>}
      {d.available && open && (
        <div className="mt-3 rounded border border-soft p-3">
          <p className="font-semibold">{t({ en: `Bill ${open.no}: ${rm(open.amount_sen)}`, ms: `Bil ${open.no}: ${rm(open.amount_sen)}`, zh: `账单 ${open.no}：${rm(open.amount_sen)}`, ta: `பில் ${open.no}: ${rm(open.amount_sen)}` })}</p>
          <p className="text-sm text-muted">{name(open.plan)}{open.kind === 'renew' && ` · ${t({ en: `pay by ${day(open.due_at)}`, ms: `bayar sebelum ${day(open.due_at)}`, zh: `请于 ${day(open.due_at)} 前付款`, ta: `${day(open.due_at)} க்குள் செலுத்துங்கள்` })}`}</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button type="button" className="btn btn-primary" onClick={() => pay(open.url)}>{payText(open.amount_sen)}</button>
            <button type="button" className="btn" aria-disabled={a.busy || undefined} onClick={() => void check()}>{t(S.checkNow)}</button>
          </div>
          <p className="mt-2 text-xs text-muted">{t(S.how)}</p>
        </div>)}
      {d.available && payNow && <div className="mt-3"><button type="button" className="btn btn-primary" aria-disabled={a.busy || undefined} onClick={() => makeBill()}>{payText(sub!.next_sen)}</button><p className="mt-2 text-xs text-muted">{t(S.how)}</p></div>}
      <ActionError err={a.err} onRetry={() => void (payNow ? makeBill() : check())} label={t(S.again)} />
      {d.available && <div className="mt-3 flex flex-wrap items-center gap-2">
        <a className={`btn ${open || sub ? '' : 'btn-primary'}`} href="#/purchase">{t(sub ? S.change : { en: 'Choose a plan', ms: 'Pilih pelan', zh: '选择套餐', ta: 'திட்டத்தைத் தேர்ந்தெடு' })}</a>
        {sub && !halted && (!sub.renew ? <button type="button" className="btn btn-primary" onClick={() => set(true)}>{t(S.keep)}</button>
          : sure ? <><span className="text-sm">{t({ en: `No more bills. Everything works until ${day(sub.paid_until)}, then your records stay open to read.`, ms: `Tiada lagi bil. Semuanya berfungsi hingga ${day(sub.paid_until)}, kemudian rekod anda kekal boleh dibaca.`, zh: `不再出账单。${day(sub.paid_until)} 前一切照常，之后记录仍可查看。`, ta: `இனி பில்கள் இல்லை. ${day(sub.paid_until)} வரை அனைத்தும் இயங்கும், பிறகு உங்கள் பதிவுகளைப் படிக்கலாம்.` })}</span>
              <button type="button" className="btn btn-danger" onClick={() => set(false)}>{t(S.cancel)}</button><button type="button" className="btn" onClick={() => setSure(false)}>{t(S.back)}</button></>
          : <button type="button" className="btn" onClick={() => setSure(true)}>{t(S.cancel)}</button>)}
      </div>}
      {d.photos && !halted && <PhotoPacks x={d.photos} />}
      {old.length > 0 && <details className="mt-4"><summary className="cursor-pointer text-sm font-semibold">{t(S.bills)} ({old.length})</summary>
        <ul className="mt-2 divide-y divide-soft text-sm">{old.map(b => (
          <li key={b.no} className="flex flex-wrap items-baseline justify-between gap-x-3 py-2">
            <span><span className="font-semibold">{b.no}</span> <span className="text-muted">{b.kind === 'photos' ? `${t(reads(b.addons.photos))}, ${day(b.covers_from)}` : `${name(b.plan)}, ${day(b.covers_from)} – ${day(b.covers_to)}`}</span></span>
            <span className="flex gap-3"><span className="tabular-nums">{rm(b.amount_sen)}</span><a className="link" href={b.url} target="_blank" rel="noreferrer">{t(S.receipt)}<span className="sr-only"> {b.no}</span></a></span>
            {b.refund && <RefundLine no={b.no} r={b.refund} onDone={() => { s.reload(); onPaid() }} />}
          </li>))}</ul></details>}
    </section>
  )
}

const reads = (n: number): Text => { const x = n.toLocaleString(); return { en: `${x} photo reads`, ms: `${x} bacaan foto`, zh: `${x} 次照片识别`, ta: `${x} படம் வாசிப்புகள்` } }

// Photo reads bought once (POST /api/license/photos). Used after the plan's number and the saved ones.
function PhotoPacks({ x }: { x: NonNullable<BillingData['photos']> }) {
  const [n, setN] = useState(1)
  const a = useAction()
  const go = () => a.run(async () => { pay((await api<{ url: string }>('POST', '/license/photos', { packs: n })).url) })
  return (
    <form className="mt-4 border-t border-soft pt-4" onSubmit={e => { e.preventDefault(); void go() }}>
      <h3 className="font-semibold">{t({ en: 'Extra photo reads', ms: 'Bacaan foto tambahan', zh: '额外照片识别次数', ta: 'கூடுதல் படம் வாசிப்புகள்' })}</h3>
      <p className="mt-1 text-sm text-muted">{t({ en: 'Used last, after your monthly number and the reads you saved. They stay until you use them.', ms: 'Digunakan paling akhir, selepas had bulanan dan bacaan yang disimpan. Ia kekal sehingga anda menggunakannya.', zh: '最后才使用，排在每月额度和已保留次数之后。用完前一直有效。', ta: 'மாத எண்ணிக்கையும் சேமித்தவையும் முடிந்த பிறகே பயன்படும். நீங்கள் பயன்படுத்தும் வரை இருக்கும்.' })}{x.bought > 0 && ` ${t({ en: `You have ${x.bought.toLocaleString()} left.`, ms: `Baki anda ${x.bought.toLocaleString()}.`, zh: `您还剩 ${x.bought.toLocaleString()} 次。`, ta: `உங்களிடம் ${x.bought.toLocaleString()} மீதம் உள்ளன.` })}`}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <select className="input w-auto" value={n} onChange={e => setN(Number(e.target.value))} aria-label={t({ en: 'How many photo reads', ms: 'Berapa bacaan foto', zh: '购买次数', ta: 'எத்தனை படம் வாசிப்புகள்' })}>
          {[1, 2, 4, 10, 20].filter(k => k <= x.max).map(k => <option key={k} value={k}>{t(reads(k * x.unit))}</option>)}</select>
        <button type="submit" className="btn" aria-disabled={a.busy || undefined}>{payText(n * x.sen)}</button>
      </div>
      <ActionError err={a.err} onRetry={() => void go()} label={t(S.again)} />
    </form>
  )
}

/** "3 of 16 places left", or that the plan is full. Nothing when the plan has no limit set. */
export function Places({ s }: { s?: Slots }) {
  useLang()
  if (!s) return null
  return <span className={`block text-sm font-semibold ${s.left ? 'text-accent' : 'text-warn'}`}>{s.left
    ? t({ en: `${s.left} of ${s.of} places left`, ms: `${s.left} daripada ${s.of} tempat masih ada`, zh: `剩余 ${s.left} / ${s.of} 个名额`, ta: `${s.of} இடங்களில் ${s.left} மீதம்` })
    : t({ en: `Full: all ${s.of} places are taken`, ms: `Penuh: semua ${s.of} tempat telah diambil`, zh: `已满：${s.of} 个名额均已用完`, ta: `நிரம்பியது: ${s.of} இடங்களும் எடுக்கப்பட்டன` })}</span>
}

// The plan you are on (green) and the one you are choosing (blue), in colour and in words. ocean.css .plan-now, .plan-pick
export const planLook = (now: boolean, pick: boolean) => `${now ? 'plan-now' : ''} ${pick ? 'plan-pick' : ''}`
export function PlanTags({ now, pick }: { now: boolean; pick: boolean }) {
  return now || pick ? <span className="mb-2 flex flex-wrap gap-1.5">
    {now && <span className="plan-tag plan-tag-now">{t({ en: 'Your plan now', ms: 'Pelan anda sekarang', zh: '您当前的套餐', ta: 'உங்கள் தற்போதைய திட்டம்' })}</span>}
    {pick && <span className="plan-tag plan-tag-pick">{t({ en: 'Selected', ms: 'Dipilih', zh: '已选', ta: 'தேர்ந்தெடுக்கப்பட்டது' })}</span>}
  </span> : null
}

// Get a licence > choose and pay. Shown instead of the request form when this server can take payments.
export function PlanPicker({ d, first, now }: { d: BillingData; first?: string; now?: string | null }) {
  useLang()
  const sub = d.subscription
  const start = sub?.next ?? sub
  const open = (k: string) => d.slots?.[k]?.left !== 0 || k === (sub?.plan ?? now)  // one's own plan stays open to it
  const [c, setC] = useState<Choice>({ plan: start?.plan ?? (first && first in d.prices.month && open(first) ? first as PlanKey : PLANS.find(p => open(p.key))?.key ?? 'starter'), period: start?.period ?? 'month', addons: start?.addons ?? {} })
  const [q, setQ] = useState<Quote>()
  const [later, setLater] = useState('')
  const [bad, setBad] = useState('')
  const a = useAction()
  useEffect(() => {
    let live = true
    setQ(undefined); setBad('')
    const h = setTimeout(() => api<Quote>('POST', '/license/quote', c).then(r => { if (live) setQ(r) }, e => { if (live) setBad(msg(e)) }), 250)
    return () => { live = false; clearTimeout(h) }
  }, [c])
  const go = () => a.run(async () => {
    const r = await api<{ url?: string; later?: string }>('POST', '/license/checkout', c)
    if (r.url) pay(r.url); else setLater(r.later ?? '')
  })
  if (later) return <div role="status" className="card max-w-xl border-l-4 border-l-accent"><p>{t({ en: `Done. ${name(c.plan)} starts on ${day(later)}. Until then nothing changes.`, ms: `Siap. ${name(c.plan)} bermula pada ${day(later)}. Sehingga itu tiada apa berubah.`, zh: `完成。${name(c.plan)} 将于 ${day(later)} 开始，在此之前一切不变。`, ta: `முடிந்தது. ${name(c.plan)} ${day(later)} அன்று தொடங்கும். அதுவரை எதுவும் மாறாது.` })}</p><p className="mt-3"><a className="link" href="#/licence">{t(S.back)}</a></p></div>
  const why = q && (q.kind === 'same' ? t(S.same)
    : q.kind === 'later' ? t({ en: `Nothing to pay now. Your current plan stays until ${day(q.covers_from)}, then this one starts.`, ms: `Tiada bayaran sekarang. Pelan semasa anda kekal hingga ${day(q.covers_from)}, kemudian pelan ini bermula.`, zh: `现在无需付款。当前套餐保留至 ${day(q.covers_from)}，之后开始使用此套餐。`, ta: `இப்போது எதுவும் செலுத்த வேண்டாம். தற்போதைய திட்டம் ${day(q.covers_from)} வரை இருக்கும், பிறகு இது தொடங்கும்.` })
    : q.kind === 'change' && q.credit_sen > 0 ? t({ en: `Covers ${day(q.covers_from)} to ${day(q.covers_to)}. ${rm(q.credit_sen)} is taken off for the days you already paid for.`, ms: `Meliputi ${day(q.covers_from)} hingga ${day(q.covers_to)}. ${rm(q.credit_sen)} ditolak untuk hari yang telah anda bayar.`, zh: `涵盖 ${day(q.covers_from)} 至 ${day(q.covers_to)}。已扣除您已付天数的 ${rm(q.credit_sen)}。`, ta: `${day(q.covers_from)} முதல் ${day(q.covers_to)} வரை. நீங்கள் ஏற்கனவே செலுத்திய நாட்களுக்கு ${rm(q.credit_sen)} கழிக்கப்பட்டது.` })
    : q.kind === 'change' ? t({ en: `The difference for the days left. Your plan still ends on ${day(q.covers_to)}.`, ms: `Beza harga untuk hari yang tinggal. Pelan anda masih tamat pada ${day(q.covers_to)}.`, zh: `只付剩余天数的差价。套餐仍于 ${day(q.covers_to)} 到期。`, ta: `மீதமுள்ள நாட்களுக்கான வித்தியாசம். உங்கள் திட்டம் ${day(q.covers_to)} அன்றே முடியும்.` })
    : t({ en: `Covers ${day(q.covers_from)} to ${day(q.covers_to)}.`, ms: `Meliputi ${day(q.covers_from)} hingga ${day(q.covers_to)}.`, zh: `涵盖 ${day(q.covers_from)} 至 ${day(q.covers_to)}。`, ta: `${day(q.covers_from)} முதல் ${day(q.covers_to)} வரை.` }))
  return (
    <form className="grid max-w-3xl gap-6" onSubmit={e => { e.preventDefault(); if (q && q.kind !== 'same') go() }}>
      {d.sandbox && <p className="text-sm text-warn">{t(S.sandbox)}</p>}
      <fieldset><legend className="mb-2 font-semibold">{t(S.period)}</legend>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-1">{(['month', 'year'] as const).map(p => (
          <label key={p} className="flex min-h-11 items-center gap-2"><input type="radio" name="per" className="size-5 shrink-0" checked={c.period === p} onChange={() => setC({ ...c, period: p })} />{t(S[p])}</label>))}
          <span className="text-sm text-muted">{t(S.yearNote)}</span></div>
      </fieldset>
      <fieldset><legend className="mb-2 font-semibold">{t(S.plan)}</legend>
        <div className="grid gap-3 md:grid-cols-3">{PLANS.map(p => (
          <label key={p.key} className={`card flex items-start gap-3 ${open(p.key) ? 'cursor-pointer' : 'cursor-not-allowed'} ${planLook((sub?.plan ?? now) === p.key, c.plan === p.key)}`}>
            <input type="radio" name="plan" className="mt-1 size-5 shrink-0" disabled={!open(p.key)} checked={c.plan === p.key} onChange={() => setC({ ...c, plan: p.key })} />
            <span className="min-w-0"><PlanTags now={(sub?.plan ?? now) === p.key} pick={c.plan === p.key} /><span className="block font-semibold">{p.name}</span>
              <span className="block tabular-nums">{rm(d.prices[c.period][p.key] * 100)} <span className="text-sm text-muted">{per(c.period)}</span></span>
              <span className="block text-sm text-muted">{t({ en: `${p.seats} users`, ms: `${p.seats} pengguna`, zh: `${p.seats} 位用户`, ta: `${p.seats} பயனர்கள்` })}</span>
              <Places s={d.slots?.[p.key]} />
              {p.pts.map(x => <span key={x.en} className="block text-sm text-muted">{t(x)}</span>)}</span>
          </label>))}</div>
      </fieldset>
      {Object.keys(d.addons).length > 0 && <fieldset><legend className="mb-2 font-semibold">{t(S.extras)}</legend>
        <div className="grid gap-2">{Object.entries(d.addons).map(([k, x]) => (
          <label key={k} className="flex flex-wrap items-center justify-between gap-2 border-b border-soft py-2">
            <span>{t(EXTRA[k]?.(x.unit) ?? { en: k, ms: k })} <span className="text-sm text-muted tabular-nums">{rm(x[c.period])} {per(c.period)}</span></span>
            <input className="input w-24" type="number" min={0} max={100} inputMode="numeric" value={c.addons[k] || ''} placeholder="0"
              onChange={e => { const n = Math.min(100, Math.max(0, Math.trunc(Number(e.target.value)) || 0)), rest = { ...c.addons }; delete rest[k]; setC({ ...c, addons: n ? { ...rest, [k]: n } : rest }) }} />
          </label>))}</div>
      </fieldset>}
      <div className="card" aria-live="polite">
        {bad ? <p role="alert" className="text-warn">{bad}</p> : !q ? <p className="text-muted">{t({ en: 'Working out the price...', ms: 'Mengira harga...', zh: '正在计算价格...', ta: 'விலையைக் கணக்கிடுகிறது...' })}</p> : <>
          {q.amount_sen > 0 && <p className="text-2xl font-semibold tabular-nums">{rm(q.amount_sen)}</p>}
          <p className="mt-1 text-sm">{why}</p>
          {q.kind !== 'same' && <button type="submit" className="btn btn-primary mt-3" aria-disabled={a.busy || undefined}>{q.kind === 'later' ? t({ en: 'Change at the next bill', ms: 'Tukar pada bil seterusnya', zh: '下一张账单起更改', ta: 'அடுத்த பில்லில் மாற்று' }) : payText(q.amount_sen)}</button>}
          {q.amount_sen > 0 && <p className="mt-2 text-xs text-muted">{t(S.how)}</p>}
        </>}
        <ActionError err={a.err} onRetry={go} label={t(S.again)} />
      </div>
    </form>
  )
}
