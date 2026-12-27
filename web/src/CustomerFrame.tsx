import { useState } from 'react'
import type { ReactNode } from 'react'
import { LANGS, locale, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { waNumber } from './shopLogic'
import { brandVars } from './skin'
import { money } from './ui'
import './customer.css'

// The sheet every customer page is printed on (quotation, order, delivery, account, booking): the shop's name, logo and colour on top, how to reach it below.
// Reading this as: a page opened on a phone from WhatsApp, in the shop's own look, dial ENERGY 1 / RHYTHM 2 / MOTION 1. The shop's colour is on the top line and the main button only.
export interface Shop { time_zone?: string; name: string; logo_url: string | null; color?: string | null; email?: string | null; phone?: string | null }
const S = {
  lang: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  ask: { en: 'Questions, or something to change?', ms: 'Ada soalan atau perubahan?', zh: '有疑问或需要修改？', ta: 'கேள்வி அல்லது மாற்றம் உள்ளதா?' },
  call: { en: 'Call', ms: 'Telefon', zh: '致电', ta: 'அழைக்க' }, mail: { en: 'Email', ms: 'E-mel', zh: '电子邮件', ta: 'மின்னஞ்சல்' },
} satisfies Record<string, Text>
const digits = (p: string) => p.replace(/\D/g, '')

export function CustomerFrame({ shop, about = '', children }: { shop?: Shop; about?: string; children: ReactNode }) {
  const [lang] = useLang(), [bad, setBad] = useState(false)
  const phone = shop?.phone?.trim(), email = shop?.email?.trim()
  return (
    <div className="cu" style={shop?.color && /^#[0-9a-f]{6}$/i.test(shop.color) ? brandVars(shop.color) : undefined}>
      <header className="cu-top"><div className="cu-in">
        {shop && (shop.logo_url && !bad ? <img src={shop.logo_url} alt="" onError={() => setBad(true)} /> : <span aria-hidden="true" className="cu-mark">{shop.name.trim().charAt(0).toUpperCase()}</span>)}
        <p className="cu-name">{shop?.name}</p>
        <select aria-label={t(S.lang)} value={lang} onChange={e => setLang(e.target.value as typeof lang)}>{LANGS.map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select>
      </div></header>
      <main data-plain className="cu-in cu-body">{children}</main>
      {(phone || email) && <footer className="cu-foot"><div className="cu-in">
        <p>{t(S.ask)}</p>
        <div>{phone && <a className="btn" href={`tel:${phone.replace(/[^\d+]/g, '')}`}>{t(S.call)} {phone}</a>}
          {phone && /^(60|0)1/.test(digits(phone)) && <a className="btn" target="_blank" rel="noreferrer" href={`https://wa.me/${waNumber(phone)}${about ? `?text=${encodeURIComponent(about)}` : ''}`}>WhatsApp</a>}
          {email && <a className="btn" href={`mailto:${email}${about ? `?subject=${encodeURIComponent(about)}` : ''}`}>{t(S.mail)}</a>}</div>
      </div></footer>}
    </div>
  )
}

export interface Item { description: string; qty: string; uom: string; unit_price?: string | null; line_total?: string | null }
/** The goods on a quotation, order or delivery: what, how many, and the price when it is shown. */
export const Items = ({ list, currency }: { list: Item[]; currency?: string }) => (
  <ul className="cu-items">{list.map((l, i) => (
    <li key={i}><span className="min-w-0"><b>{l.description}</b>
      <small>{Number(l.qty).toLocaleString(locale(), { maximumFractionDigits: 4 })} {l.uom}{l.unit_price != null && ` × ${money(l.unit_price, currency)}`}</small></span>
      {l.line_total != null && <span className="cu-num">{money(l.line_total, currency)}</span>}</li>))}</ul>
)
export const dayOf = (s: string) => new Date(s.length === 10 ? `${s}T00:00:00` : s).toLocaleDateString(locale(), { day: 'numeric', month: 'long', year: 'numeric' })
