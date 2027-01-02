// LARIS Builder after sign-in: the website and the forms there are, and the way to a new one. Signed out, /builder shows its page in the product pages instead (main.tsx).
import { useContext } from 'react'
import { t, useLang } from '../i18n'
import type { Text } from '../i18n'
import { Async, useFetch } from '../ui'
import { Icon } from '../icons'
import type { IconName } from '../icons'
import { Badges, READY, useMake, when } from './Forms'
import type { Summary } from './logic'
import { SiteShot, siteDraft, whole } from './Site'
import type { SiteData } from './SiteParts'
import { Top, Who } from './Top'
import { S } from './words'

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const W = {
  h: x('Your website and forms', 'Laman web dan borang anda', '您的网站和表单', 'உங்கள் இணையதளமும் படிவங்களும்'),
  p: x('It works with the products, customers and quotes you have in {0}.', 'Ia berfungsi dengan produk, pelanggan dan sebut harga anda dalam {0}.', '它使用您在 {0} 中的产品、客户和报价。', '{0} இல் உள்ள உங்கள் பொருட்கள், வாடிக்கையாளர்கள், மேற்கோள்களுடன் செயல்படும்.'),
  owner: x('Only the owner makes the website.', 'Hanya pemilik membuat laman web.', '只有老板可以制作网站。', 'உரிமையாளர் மட்டுமே இணையதளத்தை உருவாக்கலாம்.'),
  more: x('Also here', 'Juga di sini', '还有', 'மேலும்'),
  site: x('Pages for your shop: products, pictures, opening hours, a form. Customers open them at your own address.', 'Halaman untuk kedai anda: produk, gambar, waktu operasi, borang. Pelanggan membukanya di alamat anda.', '您的店铺页面：产品、图片、营业时间、表单。顾客通过您的网址打开。', 'உங்கள் கடைக்கான பக்கங்கள்: பொருட்கள், படங்கள், திறக்கும் நேரம், படிவம். வாடிக்கையாளர்கள் உங்கள் முகவரியில் திறப்பார்கள்.'),
  forms: x('Orders, appointments and questions. What customers pick becomes a quote.', 'Pesanan, temu janji dan soalan. Pilihan pelanggan menjadi sebut harga.', '订单、预约和提问。顾客所选的产品会变成报价。', 'ஆர்டர்கள், சந்திப்புகள், கேள்விகள். வாடிக்கையாளர் தேர்வு மேற்கோளாகிறது.'),
  make: x('Make your website', 'Buat laman web anda', '制作您的网站', 'உங்கள் இணையதளத்தை உருவாக்குங்கள்'), edit: x('Edit the website', 'Sunting laman web', '编辑网站', 'இணையதளத்தைத் திருத்து'),
  open: x('Open', 'Buka', '打开', 'திற'), closed: x('Closed to customers', 'Ditutup kepada pelanggan', '顾客无法打开', 'வாடிக்கையாளர்களுக்கு மூடப்பட்டது'),
  own: x('Customers see the website you uploaded', 'Pelanggan melihat laman web yang anda muat naik', '顾客看到的是您上传的网站', 'நீங்கள் பதிவேற்றிய இணையதளத்தை வாடிக்கையாளர்கள் பார்க்கிறார்கள்'),
  pages: x('Pages: {0}', 'Halaman: {0}', '页面：{0}', 'பக்கங்கள்: {0}'),
}
const MORE: [IconName, Text, string, boolean?][] = [
  ['upload', x('Upload a website you already have', 'Muat naik laman web yang sudah ada', '上传您已有的网站', 'ஏற்கனவே உள்ள இணையதளத்தைப் பதிவேற்று'), '/#/online-shop', true], ['assistant', x('Let Claude Code or another AI tool make it with you', 'Biar Claude Code atau alat AI lain membuatnya bersama anda', '让 Claude Code 或其他 AI 工具与您一起制作', 'Claude Code அல்லது வேறு AI கருவி உங்களுடன் உருவாக்கட்டும்'), '/#/support/website-with-ai'],
  ['store', x('Choose which products the website shows', 'Pilih produk yang dipapar di laman web', '选择网站显示的产品', 'இணையதளம் காட்டும் பொருட்களைத் தேர்வு செய்'), '/#/catalog'],
]

export function Start({ owner }: { owner: boolean }) {
  useLang()
  const me = useContext(Who)
  return <>
    <Top at="start" />
    <main id="main" className="b-page">
      <div><h1 tabIndex={-1} className="text-2xl font-semibold">{t(owner ? W.h : S.forms)}</h1><p className="text-muted">{t(W.p).replace('{0}', me?.org.name ?? 'LARIS')}{!owner && ` ${t(W.owner)}`}</p></div>
      <div className={owner ? 'b-home' : ''}>{owner && <Site />}<Recent owner={owner} /></div>
      <section aria-labelledby="st-h"><h2 id="st-h" className="b-h">{t(W.more)}</h2>
        <ul className="b-links">{MORE.filter(k => owner || !k[3]).map(([icon, says, href]) => <li key={href}><a href={href}><Icon name={icon} className="size-5 shrink-0" /><span>{t(says)}</span></a></li>)}</ul></section>
    </main>
  </>
}

function Site() {
  const s = useFetch<SiteData>('/website')
  const m = s.data, d = m && siteDraft(m), none = d && !m.published && !d.blocks.length && !d.pages.length, address = m && whole(m.address)
  return (
    <section className="card b-home-site" aria-labelledby="hs-h">
      <Async s={s}>{m && d && <>
        <a href="#/website" className="b-shot-link" tabIndex={-1} aria-hidden="true"><SiteShot data={m} d={d} /></a>
        <div className="grid gap-3">
          <div className="grid gap-1.5"><h2 id="hs-h" className="text-lg font-semibold">{t(S.website)}</h2>
            {none ? <p className="text-sm text-muted">{t(W.site)}</p> : <>
              <p className="flex flex-wrap items-center gap-2"><span className="badge">{t(m.published ? S.published : S.notPublished)}</span>{m.published && m.changed && <span className="badge badge-warn">{t(S.changed)}</span>}{m.published && !m.open && <span className="badge badge-warn">{t(W.closed)}</span>}
                <span className="text-sm text-muted">{t(W.pages).replace('{0}', String(1 + d.pages.length))}{m.updated_at && ` · ${t(S.lastChange).replace('{0}', when(m.updated_at))}`}</span></p>
              {m.own_site && <p className="text-sm">{t(W.own)}</p>}
              {address && m.open && <p className="break-all text-sm">{address.replace(/^https?:\/\//, '')}</p>}</>}
          </div>
          <div className="flex flex-wrap gap-2"><a className="btn btn-primary gap-2" href="#/website"><Icon name="pencil" className="size-4" />{t(none ? W.make : W.edit)}</a>
            {address && m.open && <a className="btn" href={address} target="_blank" rel="noreferrer">{t(W.open)}</a>}</div>
        </div></>}</Async>
    </section>
  )
}

/** The newest forms. With none yet: three ready-made ones to begin with. */
function Recent({ owner }: { owner: boolean }) {
  const s = useFetch<{ forms: Summary[] }>('/forms')
  const { busy, make } = useMake()
  const forms = s.data?.forms ?? []
  return (
    <section className="card b-home-forms" aria-labelledby="hf-h">
      <div className="b-head"><h2 id="hf-h" className="text-lg font-semibold">{t(S.forms)}</h2>{owner && <a className="btn gap-2" href="#/forms/new"><Icon name="plus" className="size-4" />{t(S.newForm)}</a>}</div>
      <Async s={s}>{forms.length ? <>
        <ul className="b-lines">{forms.slice(0, 5).map(f => <li key={f.id}>
          <div className="min-w-0"><a className="b-main-link" href={`#/form/${f.id}${owner ? '' : '/answers'}`}>{f.title || t(S.untitled)}</a><Badges f={f} /></div>
          <a className="b-count" href={`#/form/${f.id}/answers`} aria-label={`${f.title || t(S.untitled)}, ${t(S.answersN).replace('{0}', String(f.answers))}`}><b>{f.answers}</b>{t(S.answers)}</a></li>)}</ul>
        <p><a className="link" href="#/forms">{t(S.allForms)}{forms.length > 5 && ` (${forms.length})`}</a></p></>
        : <><p className="text-sm text-muted">{t(owner ? W.forms : S.noForms)}</p>
          {owner && <ul className="b-lines">{READY.slice(1, 4).map(r => <li key={r.name.en}><button type="button" className="b-pick" aria-disabled={busy || undefined} onClick={() => make(r)}><Icon name={r.icon} className="size-5 shrink-0" /><span><b>{t(r.name)}</b><small>{t(r.says)}</small></span></button></li>)}</ul>}</>}
      </Async>
    </section>
  )
}
