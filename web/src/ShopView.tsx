import { useEffect, useMemo, useRef, useState } from 'react'
import { ApiError, publicApi } from './api'
import { LinkMiss } from './CustomerFrame'
import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { blockItems, DEFAULT_COLORS, matching, waNumber } from './shopLogic'
import type { ShopBlock, ShopColors, ShopItem, ShopLook } from './shopLogic'
import { msg } from './ui'
import './shop.css'

// The storefront as customers see it. The owner's editor (ShopStudio.tsx) draws the same component, so its preview cannot differ from the page.
// What the owner typed is only ever rendered as text; links are made here from checked fields (src/api/customer.py), never from an address they typed.
export interface ShopPageData {
  business: string; logo_url: string | null; banner: string | null; enquiry_url: string | null; colors: ShopColors | null; look: ShopLook
  tagline: string; notice: string; search: boolean; blocks: ShopBlock[]; items: ShopItem[]
}
export type ShopImg = (p: { kind: 'item' | 'picture'; id: string; alt: string }) => React.ReactNode

const S = {
  products: { en: 'Products', ms: 'Produk', zh: '产品', ta: 'பொருட்கள்' }, none: { en: 'Nothing is listed yet.', ms: 'Belum ada produk disenaraikan.', zh: '暂无产品。', ta: 'இன்னும் பொருட்கள் இல்லை.' },
  ask: { en: 'Ask about this', ms: 'Tanya tentang ini', zh: '咨询此产品', ta: 'இதைப் பற்றிக் கேள்' }, enquire: { en: 'Send an enquiry', ms: 'Hantar pertanyaan', zh: '发送询价', ta: 'விசாரணை அனுப்பு' },
  find: { en: 'Search products', ms: 'Cari produk', zh: '搜索产品', ta: 'பொருட்களைத் தேடு' }, all: { en: 'All', ms: 'Semua', zh: '全部', ta: 'அனைத்தும்' },
  noMatch: { en: 'No product matches. Try another word.', ms: 'Tiada produk sepadan. Cuba perkataan lain.', zh: '没有符合的产品，请换个词。', ta: 'பொருந்தும் பொருள் இல்லை. வேறு சொல்லை முயலவும்.' },
  sizes: { en: 'Sizes', ms: 'Saiz', zh: '尺寸', ta: 'அளவுகள்' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' }, details: { en: 'See details', ms: 'Lihat butiran', zh: '查看详情', ta: 'விவரங்களைக் காண்க' },
  phone: { en: 'Phone', ms: 'Telefon', zh: '电话', ta: 'தொலைபேசி' }, email: { en: 'Email', ms: 'E-mel', zh: '电子邮件', ta: 'மின்னஞ்சல்' }, address: { en: 'Address', ms: 'Alamat', zh: '地址', ta: 'முகவரி' },
  hours: { en: 'Opening hours', ms: 'Waktu operasi', zh: '营业时间', ta: 'திறக்கும் நேரம்' }, contact: { en: 'Contact us', ms: 'Hubungi kami', zh: '联系我们', ta: 'எங்களைத் தொடர்பு கொள்ள' },
  map: { en: 'Open in Google Maps', ms: 'Buka di Google Maps', zh: '在 Google 地图中打开', ta: 'Google Maps இல் திற' }, lang: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  loading: { en: 'Loading...', ms: 'Memuatkan...', zh: '加载中…', ta: 'ஏற்றுகிறது...' }, hello: { en: 'Hello, I would like to ask about', ms: 'Salam, saya ingin bertanya tentang', zh: '您好，我想咨询', ta: 'வணக்கம், இதைப் பற்றிக் கேட்க விரும்புகிறேன்:' },
} satisfies Record<string, Text>

const External = ({ href, className, children }: { href: string; className?: string; children: React.ReactNode }) => <a className={className} href={href} target="_blank" rel="noreferrer">{children}</a>

export function ShopView({ d, Img, edit }: { d: ShopPageData; Img: ShopImg; edit?: { selected: number | null; select: (i: number | null) => void } }) {
  const [lang] = useLang()
  const [open, setOpen] = useState<ShopItem | null>(null)
  const c = d.colors ?? DEFAULT_COLORS
  const blocks: ShopBlock[] = d.blocks.length ? d.blocks : [{ type: 'products', title: '', category: null }]
  const contact = blocks.find(b => b.type === 'contact')
  const phone = contact?.type === 'contact' ? contact.phone : ''
  const wa = (about?: string) => `https://wa.me/${waNumber(phone)}${about ? `?text=${encodeURIComponent(`${t(S.hello)} ${about}`)}` : ''}`
  const ask = (about?: string) => `${d.enquiry_url}?lang=${lang}${about ? `&about=${encodeURIComponent(about.slice(0, 200))}` : ''}`
  const cover = d.look.header === 'cover' && d.banner
  const firstProducts = blocks.findIndex(b => b.type === 'products')
  const style = { '--shop-bg': c.background, '--shop-ink': c.text, '--shop-accent': c.accent, '--accent': c.accent } as React.CSSProperties
  return (
    <div className="shop" style={style} data-font={d.look.font} data-corners={d.look.corners} data-header={cover ? 'cover' : d.look.header === 'cover' ? 'left' : d.look.header}>
      <div className="shop-in" onClick={edit && (e => { if (!(e.target as Element).closest('.shop-main')) edit.select(null) })}>
        {d.notice && <p className="shop-notice">{d.notice}</p>}
        <nav className="shop-lang" inert={!!edit} aria-label={t(S.lang)}>{LANGS.map(([code, name, tag]) => <button key={code} type="button" lang={tag} aria-pressed={lang === code} onClick={() => setLang(code)}>{name}</button>)}</nav>
        {cover && <img className="shop-cover" src={d.banner!} alt="" />}
        <header className="shop-head" inert={!!edit}>
          {d.logo_url && <img className="shop-logo" src={d.logo_url} alt="" />}
          <div className="shop-name"><h1>{d.business}</h1>{d.tagline && <p>{d.tagline}</p>}</div>
          {(d.enquiry_url || phone) && <p className="shop-actions">
            {d.enquiry_url && <a className="shop-btn" href={ask()}>{t(S.enquire)}</a>}
            {phone && <External className={d.enquiry_url ? 'shop-btn shop-btn-2' : 'shop-btn'} href={wa()}>WhatsApp</External>}</p>}
        </header>
        <main className="shop-main">
          {blocks.map((b, i) => {
            const body = section(b, i)
            if (!edit) return <div key={i}>{body}</div>
            return <div key={i} data-block={i} className="shop-pick" data-on={edit.selected === i || undefined} onClickCapture={e => { if ((e.target as Element).closest('a, .shop-card button')) { e.preventDefault(); e.stopPropagation() } edit.select(i) }}>{body}</div>
          })}
        </main>
        <footer className="shop-foot">{d.business}</footer>
      </div>
      {open && !edit && <Details item={open} Img={Img} onClose={() => setOpen(null)} ask={d.enquiry_url ? ask(open.description) : null} wa={phone ? wa(open.description) : null} />}
    </div>
  )

  function section(b: ShopBlock, i: number): React.ReactNode {
    switch (b.type) {
      case 'heading': return <h2 className="shop-h2">{b.text}</h2>
      case 'text': return <p className="shop-text">{b.text}</p>
      case 'banner': return d.banner && !cover && <img className="shop-banner" src={d.banner} alt={d.business} />
      case 'image': return <section className="shop-split" data-side={b.side} aria-label={b.title || d.business}>
        <Img kind="picture" id={b.picture} alt={b.title || d.business} />
        {(b.title || b.text) && <div>{b.title && <h2 className="shop-h2">{b.title}</h2>}{b.text && <p className="shop-text">{b.text}</p>}</div>}</section>
      case 'gallery': return <section aria-label={b.title || d.business}>{b.title && <h2 className="shop-h2">{b.title}</h2>}
        <ul className="shop-gallery">{b.pictures.map((id, n) => <li key={`${id}${n}`}><Img kind="picture" id={id} alt={`${b.title || d.business} ${n + 1}`} /></li>)}</ul></section>
      case 'faq': return <section aria-label={b.title || t(S.contact)}>{b.title && <h2 className="shop-h2">{b.title}</h2>}
        <div className="shop-faq">{b.items.map((x, n) => <details key={n}><summary>{x.q}</summary><p className="shop-text">{x.a}</p></details>)}</div></section>
      case 'button': {
        const href = b.action === 'enquire' ? d.enquiry_url && ask() : b.action === 'whatsapp' ? phone && wa() : ''
        if (b.action === 'products') return firstProducts < 0 ? null : <p><button type="button" className="shop-btn" onClick={e => e.currentTarget.closest('.shop')?.querySelector('[data-products]')?.scrollIntoView({ block: 'start' })}>{b.text}</button></p>
        return href ? <p>{b.action === 'whatsapp' ? <External className="shop-btn" href={href}>{b.text}</External> : <a className="shop-btn" href={href}>{b.text}</a>}</p> : null
      }
      case 'contact': return <section aria-label={t(S.contact)}><h2 className="shop-h2">{t(S.contact)}</h2><address className="shop-contact">
        {b.phone && <div><span>{t(S.phone)}</span><a href={`tel:${b.phone.replace(/[^+0-9]/g, '')}`}>{b.phone}</a><External href={wa()}>WhatsApp</External></div>}
        {b.email && <div><span>{t(S.email)}</span><a href={`mailto:${b.email}`}>{b.email}</a></div>}
        {b.address && <div><span>{t(S.address)}</span><b>{b.address}</b><External href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(b.address)}`}>{t(S.map)}</External></div>}
        {b.hours && <div><span>{t(S.hours)}</span><b>{b.hours}</b></div>}</address></section>
      case 'products': return <Products title={b.title} items={blockItems(d.items, b)} tools={d.search && !b.category && !b.items?.length && i === firstProducts} look={d.look.products} Img={Img} onOpen={setOpen} />
    }
  }
}

function Products({ title, items, tools, look, Img, onOpen }: { title: string; items: ShopItem[]; tools: boolean; look: ShopLook['products']; Img: ShopImg; onOpen: (x: ShopItem) => void }) {
  const [word, setWord] = useState('')
  const [category, setCategory] = useState('')
  const cats = useMemo(() => [...new Set(items.flatMap(x => x.category ?? []))], [items])
  const found = matching(items, word, cats.includes(category) ? category : '')
  return (
    <section data-products="" aria-label={title || t(S.products)}>
      {title && <h2 className="shop-h2">{title}</h2>}
      {tools && items.length > 6 && <input type="search" className="shop-find" aria-label={t(S.find)} placeholder={t(S.find)} value={word} onChange={e => setWord(e.target.value)} />}
      {tools && cats.length > 1 && <div className="shop-cats" role="group" aria-label={t(S.products)}>{['', ...cats].map(x => <button key={x} type="button" aria-pressed={category === x} onClick={() => setCategory(x)}>{x || t(S.all)}</button>)}</div>}
      {found.length === 0 && <p role="status" className="shop-text">{t(items.length ? S.noMatch : S.none)}</p>}
      <ul className="shop-products" data-look={look}>{found.map(x => <li key={x.id} className="shop-card">
        <div className="shop-pic">{x.picture ? <Img kind="item" id={x.id} alt="" /> : <span aria-hidden="true">{x.description.slice(0, 1).toUpperCase()}</span>}</div>
        <div className="shop-info"><h3>{x.description}</h3>{(x.category || x.sizes.length > 0) && <p>{[x.category, x.sizes.join(', ')].filter(Boolean).join(' · ')}</p>}
          <button type="button" onClick={() => onOpen(x)}>{t(S.details)}<span className="sr-only">: {x.description}</span></button></div>
      </li>)}</ul>
    </section>
  )
}

function Details({ item, Img, ask, wa, onClose }: { item: ShopItem; Img: ShopImg; ask: string | null; wa: string | null; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} className="shop-dialog" aria-labelledby="shop-item" onClose={onClose} onClick={e => { if (e.target === ref.current) ref.current.close() }}>
      <div>
        {item.picture && <div className="shop-pic"><Img kind="item" id={item.id} alt={item.description} /></div>}
        <h2 id="shop-item">{item.description}</h2>
        {item.category && <p>{item.category}</p>}
        {item.sizes.length > 0 && <p>{t(S.sizes)}: {item.sizes.join(', ')}</p>}
        <p className="shop-actions">
          {ask && <a className="shop-btn" href={ask}>{t(S.ask)}</a>}
          {wa && <External className={ask ? 'shop-btn shop-btn-2' : 'shop-btn'} href={wa}>WhatsApp</External>}
          <button type="button" className="shop-btn shop-btn-2" onClick={() => ref.current?.close()}>{t(S.close)}</button></p>
      </div>
    </dialog>
  )
}

export function ShopPage({ token }: { token: string }) {
  useLang()
  const base = `/public/shop/${encodeURIComponent(token)}`
  const [d, setD] = useState<ShopPageData>()
  const [error, setError] = useState<unknown>()
  useEffect(() => { publicApi<ShopPageData | { site: string }>('GET', base).then(v => {
    if ('site' in v) return location.replace(v.site)  // the business shows a website of its own at /shop/<name>/
    setD(v); document.title = v.business
  }, setError) }, [base])
  if (error instanceof ApiError && error.status === 404) return <LinkMiss shop />
  if (!d) return <main className="mx-auto grid max-w-2xl gap-4 p-4">{error ? <p role="alert">{msg(error)}</p> : <p role="status">{t(S.loading)}</p>}</main>
  return <ShopView d={d} Img={({ kind, id, alt }) => <img src={`/api${base}/${kind === 'item' ? 'image' : 'picture'}/${id}`} alt={alt} loading="lazy" />} />
}
