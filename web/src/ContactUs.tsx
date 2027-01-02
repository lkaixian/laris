import { useEffect, useState } from 'react'
import { publicApi } from './api'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

export const SALES = 'larisniagaofficial@gmail.com'

// How to reach the LARIS team and how fast we answer. The server says it (src/worktime.py, SUPPORT_WHATSAPP, the LARIS bot), so it is written in one place.
export interface DeskInfo { here: boolean; url: string; email?: boolean; whatsapp?: string | null; telegram?: string | null; hours?: { open: string; close: string; days: number[] }; reply_days?: number; priority_hours?: number }
let desk: Promise<DeskInfo> | undefined
export function useDesk(): DeskInfo | undefined {
  const [d, setD] = useState<DeskInfo>()
  useEffect(() => {
    let on = true
    desk ??= publicApi<DeskInfo>('GET', '/ticket-desk').catch(() => { desk = undefined; return { here: true, url: '' } })  // no answer: show the form, sending says what is wrong
    void desk.then(x => { if (on) setD(x) })
    return () => { on = false }
  }, [])
  return d
}

export function Promised({ className = 'text-base' }: { className?: string }) {
  useLang()
  const d = useDesk()
  if (!d?.hours || !d.reply_days || !d.priority_hours) return null
  const day = (n: number) => new Date(Date.UTC(2024, 0, n)).toLocaleDateString(locale(), { weekday: 'long', timeZone: 'UTC' })  // 1 January 2024 was a Monday
  const v: Record<string, string | number> = { n: d.reply_days, p: d.priority_hours, a: day(d.hours.days[0]), b: day(d.hours.days[d.hours.days.length - 1]), o: d.hours.open, c: d.hours.close }
  return <p className={className}>{t({
    en: `Our support team answers within {n} working day${d.reply_days === 1 ? '' : 's'}, and within {p} working hours on Pro and Enterprise. We work {a} to {b}, {o} to {c}, Malaysia time.`,
    ms: 'Pasukan sokongan kami menjawab dalam {n} hari bekerja, dan dalam {p} jam bekerja untuk Pro dan Enterprise. Kami bekerja {a} hingga {b}, {o} hingga {c}, waktu Malaysia.',
    zh: '我们的支持团队会在 {n} 个工作日内答复；Pro 和 Enterprise 在 {p} 个工作小时内答复。工作时间：{a}至{b}，{o} 至 {c}（马来西亚时间）。',
    ta: 'எங்கள் உதவிக் குழு {n} வேலை நாளுக்குள் பதிலளிக்கும்; Pro, Enterprise க்கு {p} வேலை நேரத்திற்குள். வேலை நேரம்: {a} முதல் {b} வரை, {o} முதல் {c} வரை, மலேசிய நேரம்.',
  }).replace(/\{(\w)\}/g, (_, k: string) => String(v[k]))}</p>
}

// The LARIS bot on Telegram comes first: a person answers in that chat. With a `body` (the questions a form already has the answers to) email stays first,
// because Telegram cannot start a message with them. A mail link does nothing on a computer with no mail program, so Gmail in the browser and copying the
// address are offered next to it.
export function ContactUs({ subject = 'LARIS', body = '', label, className = 'btn btn-primary min-h-11', wrap = 'inline-grid justify-items-start gap-1' }: { subject?: string; body?: string; label?: Text; className?: string; wrap?: string }) {
  useLang()
  const toast = useToast(), d = useDesk(), wa = d?.whatsapp, bot = d?.telegram && `https://t.me/${d.telegram}?start=support`, first = bot && !body
  const copy = () => void navigator.clipboard?.writeText(SALES).then(() => toast(t({ en: 'Email address copied', ms: 'Alamat e-mel disalin', zh: '邮箱地址已复制', ta: 'மின்னஞ்சல் முகவரி நகலெடுக்கப்பட்டது' })))
  const mail = `mailto:${SALES}?subject=${encodeURIComponent(subject)}${body && `&body=${encodeURIComponent(body)}`}`, small = 'inline-flex min-h-11 items-center underline'
  return (
    <span className={wrap}>
      {first ? <a className={className} href={bot} target="_blank" rel="noreferrer">{t(label ?? { en: 'Ask us on Telegram', ms: 'Tanya kami di Telegram', zh: '在 Telegram 上联系我们', ta: 'Telegram இல் கேளுங்கள்' })}</a>
        : <a className={className} href={mail}>{t(label ?? { en: 'Contact Us', ms: 'Hubungi Kami', zh: '联系我们', ta: 'தொடர்பு கொள்ள' })}</a>}
      {first && <span className="text-sm">@{d.telegram}</span>}
      <span className="flex flex-wrap justify-center gap-x-5 text-sm">
        {bot && !first && <a className={small} target="_blank" rel="noreferrer" href={bot}>Telegram</a>}
        {wa && <a className={small} target="_blank" rel="noreferrer" href={`https://wa.me/${wa}?text=${encodeURIComponent(subject + ': ')}`}>WhatsApp</a>}
        {first && <a className={small} href={mail}>{t({ en: 'Email', ms: 'E-mel', zh: '邮件', ta: 'மின்னஞ்சல்' })}</a>}
        <a className={small} target="_blank" rel="noreferrer" href={`https://mail.google.com/mail/?view=cm&fs=1&to=${SALES}&su=${encodeURIComponent(subject)}${body && `&body=${encodeURIComponent(body)}`}`}>{t({ en: 'Open in Gmail', ms: 'Buka dalam Gmail', zh: '用 Gmail 打开', ta: 'Gmail இல் திற' })}</a>
        <button type="button" className="min-h-11 cursor-pointer underline" onClick={copy}>{t({ en: 'Copy email', ms: 'Salin e-mel', zh: '复制邮箱', ta: 'மின்னஞ்சலை நகலெடு' })}</button>
      </span>
    </span>
  )
}
