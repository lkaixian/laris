import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

export const SALES = 'larismalaysiaofficial@gmail.com'

// A mail link does nothing on a computer with no mail program, so Gmail in the browser and copying the address are offered next to it.
// `body` starts the email with the questions we would ask back.
export function ContactUs({ subject = 'LARIS', body = '', label, className = 'btn btn-primary min-h-11', wrap = 'inline-grid justify-items-start gap-1' }: { subject?: string; body?: string; label?: Text; className?: string; wrap?: string }) {
  useLang()
  const toast = useToast()
  const copy = () => void navigator.clipboard?.writeText(SALES).then(() => toast(t({ en: 'Email address copied', ms: 'Alamat e-mel disalin', zh: '邮箱地址已复制' })))
  return (
    <span className={wrap}>
      <a className={className} href={`mailto:${SALES}?subject=${encodeURIComponent(subject)}${body && `&body=${encodeURIComponent(body)}`}`}>{t(label ?? { en: 'Contact Us', ms: 'Hubungi Kami', zh: '联系我们', ta: 'தொடர்பு கொள்ள' })}</a>
      <span className="flex flex-wrap justify-center gap-x-5 text-sm">
        <a className="inline-flex min-h-11 items-center underline" target="_blank" rel="noreferrer" href={`https://mail.google.com/mail/?view=cm&fs=1&to=${SALES}&su=${encodeURIComponent(subject)}${body && `&body=${encodeURIComponent(body)}`}`}>{t({ en: 'Open in Gmail', ms: 'Buka dalam Gmail', zh: '用 Gmail 打开', ta: 'Gmail இல் திற' })}</a>
        <button type="button" className="min-h-11 cursor-pointer underline" onClick={copy}>{t({ en: 'Copy email', ms: 'Salin e-mel', zh: '复制邮箱', ta: 'மின்னஞ்சலை நகலெடு' })}</button>
      </span>
    </span>
  )
}
