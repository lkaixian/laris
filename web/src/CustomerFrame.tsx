import { useEffect, useState } from 'react'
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
          {phone && /^601/.test(waNumber(phone)) && <a className="btn" target="_blank" rel="noreferrer" href={`https://wa.me/${waNumber(phone)}${about ? `?text=${encodeURIComponent(about)}` : ''}`}>WhatsApp</a>}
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

const MISS = {
  shop: { en: 'This shop is not here', ms: 'Kedai ini tiada di sini', zh: '找不到这家店', ta: 'இந்தக் கடை இங்கே இல்லை' },
  shopHow: { en: 'The address may be incomplete or misspelt, or the shop page is switched off. Ask the shop for its link.', ms: 'Alamat mungkin tidak lengkap atau tersilap ejaan, atau halaman kedai telah ditutup. Minta pautan daripada kedai.', zh: '地址可能不完整或拼写有误，或该店页面已关闭。请向店家索取链接。', ta: 'முகவரி முழுமையாக இல்லாமல் அல்லது தவறாக இருக்கலாம், அல்லது கடைப் பக்கம் அணைக்கப்பட்டிருக்கலாம். கடையிடம் இணைப்பைக் கேளுங்கள்.' },
  link: { en: 'This link is not complete', ms: 'Pautan ini tidak lengkap', zh: '此链接不完整', ta: 'இந்த இணைப்பு முழுமையாக இல்லை' },
  linkHow: { en: 'Part of the address is missing. Open the link again from the message you received, or ask the business for a new one.', ms: 'Sebahagian alamat tiada. Buka semula pautan daripada mesej yang anda terima, atau minta yang baharu daripada perniagaan.', zh: '地址缺少一部分。请从您收到的消息中重新打开链接，或向商家索取新链接。', ta: 'முகவரியின் ஒரு பகுதி இல்லை. உங்களுக்கு வந்த செய்தியிலிருந்து இணைப்பை மீண்டும் திறக்கவும், அல்லது வணிகத்திடம் புதியதைக் கேளுங்கள்.' },
  page: { en: 'This page is not here', ms: 'Halaman ini tiada di sini', zh: '找不到此页面', ta: 'இந்தப் பக்கம் இங்கே இல்லை' },
  pageHow: { en: 'The address may be misspelt, or the page was taken down.', ms: 'Alamat mungkin tersilap ejaan, atau halaman itu telah dibuang.', zh: '网址可能有误，或该页面已被移除。', ta: 'முகவரியில் பிழை இருக்கலாம், அல்லது பக்கம் அகற்றப்பட்டிருக்கலாம்.' },
  front: { en: 'Go to the front page of this website', ms: 'Pergi ke halaman utama laman web ini', zh: '前往此网站的首页', ta: 'இந்த இணையதளத்தின் முதல் பக்கத்திற்குச் செல்' },
  home: { en: 'Go to the home page', ms: 'Pergi ke halaman utama', zh: '前往首页', ta: 'முகப்புப் பக்கத்திற்குச் செல்' },
} satisfies Record<string, Text>

/** A public address without its code, or a shop that does not exist. */
export function LinkMiss({ shop, front }: { shop?: boolean; front?: string }) {
  useLang()
  const title = t(front ? MISS.page : shop ? MISS.shop : MISS.link)
  useEffect(() => { document.title = title }, [title])
  return <CustomerFrame><div className="cu-box grid justify-items-start gap-3" role="alert"><h1>{title}</h1><p>{t(front ? MISS.pageHow : shop ? MISS.shopHow : MISS.linkHow)}</p><a className="btn" href={front ?? '/'}>{t(front ? MISS.front : MISS.home)}</a></div></CustomerFrame>
}
