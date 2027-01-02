// LARIS Builder after sign-in: which of its tools. Signed out, /builder shows its page in the product pages instead (main.tsx).
import { useContext } from 'react'
import { LANGS, getLang, setLang, t, useLang } from '../i18n'
import type { Lang, Text } from '../i18n'
import { api } from '../api'
import { Icon } from '../icons'
import type { IconName } from '../icons'
import { Top, Who } from './Top'
import { S } from './words'

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const W = {
  name: x('LARIS Builder', 'LARIS Builder', 'LARIS Builder', 'LARIS Builder'), h: x('What do you want to make?', 'Apa yang anda mahu buat?', '您想制作什么？', 'என்ன உருவாக்க விரும்புகிறீர்கள்?'),
  p: x('It works with the products, customers and quotes you have in {0}.', 'Ia berfungsi dengan produk, pelanggan dan sebut harga anda dalam {0}.', '它使用您在 {0} 中的产品、客户和报价。', '{0} இல் உள்ள உங்கள் பொருட்கள், வாடிக்கையாளர்கள், மேற்கோள்களுடன் செயல்படும்.'),
  owner: x('Only the owner makes the website.', 'Hanya pemilik membuat laman web.', '只有老板可以制作网站。', 'உரிமையாளர் மட்டுமே இணையதளத்தை உருவாக்கலாம்.'),
  more: x('Also here', 'Juga di sini', '还有', 'மேலும்'),
}
const TOOLS: { to: string; icon: IconName; name: Text; says: Text; owner?: boolean }[] = [
  { to: '#/website', icon: 'globe', owner: true, name: x('Website', 'Laman web', '网站', 'இணையதளம்'), says: x('Pages for your shop: products, pictures, opening hours, a form. Customers open them at your own address.', 'Halaman untuk kedai anda: produk, gambar, waktu operasi, borang. Pelanggan membukanya di alamat anda.', '您的店铺页面：产品、图片、营业时间、表单。顾客通过您的网址打开。', 'உங்கள் கடைக்கான பக்கங்கள்: பொருட்கள், படங்கள், திறக்கும் நேரம், படிவம். வாடிக்கையாளர்கள் உங்கள் முகவரியில் திறப்பார்கள்.') },
  { to: '#/forms', icon: 'tracker', name: x('Forms', 'Borang', '表单', 'படிவங்கள்'), says: x('Orders, appointments and questions. What customers pick becomes a quote.', 'Pesanan, temu janji dan soalan. Pilihan pelanggan menjadi sebut harga.', '订单、预约和提问。顾客所选的产品会变成报价。', 'ஆர்டர்கள், சந்திப்புகள், கேள்விகள். வாடிக்கையாளர் தேர்வு மேற்கோளாகிறது.') },
]
const MORE: [IconName, Text, string, boolean?][] = [
  ['upload', x('Upload a website you already have', 'Muat naik laman web yang sudah ada', '上传您已有的网站', 'ஏற்கனவே உள்ள இணையதளத்தைப் பதிவேற்று'), '/#/online-shop', true], ['assistant', x('Let Claude Code or another AI tool make it with you', 'Biar Claude Code atau alat AI lain membuatnya bersama anda', '让 Claude Code 或其他 AI 工具与您一起制作', 'Claude Code அல்லது வேறு AI கருவி உங்களுடன் உருவாக்கட்டும்'), '/#/support/website-with-ai'],
  ['store', x('Choose which products the website shows', 'Pilih produk yang dipapar di laman web', '选择网站显示的产品', 'இணையதளம் காட்டும் பொருட்களைத் தேர்வு செய்'), '/#/catalog'],
]

export function Start({ owner }: { owner: boolean }) {
  useLang()
  const me = useContext(Who)
  return <>
    <Top name={t(W.name)}>
      <select className="input b-lang" aria-label={t(S.language)} value={getLang()} onChange={e => { const l = e.target.value as Lang; setLang(l); void api('PUT', '/me/language', { language: l }).catch(() => undefined) }}>
        {LANGS.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
      </select>
      <a className="btn b-wide" href="/#/home">{t(S.backLaris)}</a>
    </Top>
    <main id="main" className="b-page">
      <div><h1 tabIndex={-1} className="text-2xl font-semibold">{t(W.h)}</h1><p className="text-muted">{t(W.p).replace('{0}', me?.org.name ?? 'LARIS')}{!owner && ` ${t(W.owner)}`}</p></div>
      <div className="s-tools">{TOOLS.filter(k => owner || !k.owner).map(k => <a key={k.to} href={k.to} className="card b-tile s-tool"><span className="glass-icon"><Icon name={k.icon} /></span><span className="min-w-0"><b className="text-lg">{t(k.name)}</b><small>{t(k.says)}</small></span></a>)}</div>
      <section className="card grid gap-3" aria-labelledby="st-h"><h2 id="st-h" className="text-md font-semibold">{t(W.more)}</h2>
        <ul className="b-links">{MORE.filter(k => owner || !k[3]).map(([icon, says, href]) => <li key={href}><a href={href}><Icon name={icon} className="size-5 shrink-0" /><span>{t(says)}</span></a></li>)}</ul></section>
    </main>
  </>
}
