import { useState } from 'react'
import { api } from './api'
import { msg } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's storefront page builder. Only data is sent (src/api/customer.py checks it again): a fixed set of blocks, plain text,
// three #rrggbb colours and one picture. No HTML, CSS or links.
export interface ShopColors { background: string; text: string; accent: string }
export type ShopBlock = { type: 'heading'; text: string } | { type: 'text'; text: string } | { type: 'banner' } | { type: 'products'; title: string; category: string | null } | { type: 'contact'; phone: string; email: string; address: string; hours: string }
export interface ShopData {
  enabled: boolean; path: string | null; items: number; web_form: boolean; slug: string | null; banner: string | null; categories: string[]
  page: { show_logo: boolean; colors: ShopColors | null; blocks: ShopBlock[] }
}

const S = {
  title: { en: 'Page design', ms: 'Reka bentuk halaman', zh: '页面设计', ta: 'பக்க வடிவமைப்பு' },
  slugEg: { en: 'A short name for your page link, not an email address. For example: ali-printing', ms: 'Nama pendek untuk pautan halaman anda, bukan alamat e-mel. Contoh: ali-printing', zh: '页面链接用的简短名称，不是邮箱地址。例如：ali-printing' },
  slug: { en: 'Your page link name (small letters, numbers, hyphens)', ms: 'Nama pautan halaman (huruf kecil, nombor, sengkang)', zh: '页面链接名称（小写字母、数字、连字符）', ta: 'உங்கள் சொந்த முகவரி (சிறிய ஆங்கில எழுத்துகள், எண்கள், இணைப்புக்குறி)' },
  logo: { en: 'Show my logo (set it under Business settings)', ms: 'Papar logo saya (tetapkan dalam tetapan perniagaan)', zh: '显示我的标志（在商户设置中上传）', ta: 'என் சின்னத்தைக் காட்டு (வணிக அமைப்புகளில் சேர்க்கவும்)' },
  own: { en: 'Use my own colours', ms: 'Guna warna saya sendiri', zh: '使用自定义颜色', ta: 'என் சொந்த நிறங்களைப் பயன்படுத்து' },
  background: { en: 'Background', ms: 'Latar belakang', zh: '背景', ta: 'பின்னணி' }, text: { en: 'Text', ms: 'Teks', zh: '文字', ta: 'எழுத்து' },
  accent: { en: 'Buttons', ms: 'Butang', zh: '按钮', ta: 'பொத்தான்கள்' },
  banner: { en: 'Banner picture (PNG, JPEG or WebP, up to 500 KB)', ms: 'Gambar sepanduk (PNG, JPEG atau WebP, hingga 500 KB)', zh: '横幅图片（PNG、JPEG 或 WebP，最大 500 KB）', ta: 'பதாகைப் படம் (PNG, JPEG அல்லது WebP, 500 KB வரை)' },
  exif: { en: 'The file is published exactly as it is, including any location data a phone put in it.', ms: 'Fail diterbitkan sebagaimana adanya, termasuk data lokasi yang dimasukkan oleh telefon.', zh: '图片按原样发布，包括手机写入的位置信息。', ta: 'கோப்பு உள்ளபடியே வெளியிடப்படும்; தொலைபேசி சேர்த்த இடத் தரவும் அடங்கும்.' },
  removeBanner: { en: 'Remove picture', ms: 'Buang gambar', zh: '删除图片', ta: 'படத்தை நீக்கு' },
  blocks: { en: 'Blocks, in page order', ms: 'Blok, mengikut susunan halaman', zh: '版块（按页面顺序）', ta: 'பகுதிகள், பக்க வரிசையில்' },
  noBlocks: { en: 'No blocks: the page shows all your listed products.', ms: 'Tiada blok: halaman memaparkan semua produk tersenarai.', zh: '没有版块时，页面显示全部上架产品。', ta: 'பகுதிகள் இல்லை என்றால் பட்டியலிட்ட எல்லாப் பொருட்களும் காட்டப்படும்.' },
  heading: { en: 'Heading', ms: 'Tajuk', zh: '标题', ta: 'தலைப்பு' }, para: { en: 'Text', ms: 'Perenggan', zh: '段落', ta: 'பத்தி' },
  bannerB: { en: 'Banner', ms: 'Sepanduk', zh: '横幅', ta: 'பதாகை' }, products: { en: 'Products', ms: 'Produk', zh: '产品', ta: 'பொருட்கள்' },
  contact: { en: 'Contact details', ms: 'Butiran hubungan', zh: '联系方式', ta: 'தொடர்பு விவரங்கள்' },
  phone: { en: 'Phone (also used for WhatsApp)', ms: 'Telefon (juga untuk WhatsApp)', zh: '电话（也用于 WhatsApp）' }, email: { en: 'Email', ms: 'E-mel', zh: '电子邮件' },
  address: { en: 'Address', ms: 'Alamat', zh: '地址' }, hours: { en: 'Opening hours', ms: 'Waktu operasi', zh: '营业时间' },
  all: { en: 'All categories', ms: 'Semua kategori', zh: '全部类别', ta: 'எல்லா வகைகளும்' },
  add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' }, up: { en: 'Move up', ms: 'Naik', zh: '上移', ta: 'மேலே' }, down: { en: 'Move down', ms: 'Turun', zh: '下移', ta: 'கீழே' },
  remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' }, save: { en: 'Save page', ms: 'Simpan halaman', zh: '保存页面', ta: 'பக்கத்தைச் சேமி' },
  saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>

const NAME = { heading: S.heading, text: S.para, banner: S.bannerB, products: S.products, contact: S.contact }
const START: ShopColors = { background: '#ffffff', text: '#1a1a1a', accent: '#0b5cad' }

export function ShopBuilder({ data, onSaved }: { data: ShopData; onSaved: () => void }) {
  useLang()
  const toast = useToast()
  const [slug, setSlug] = useState(data.slug ?? '')
  const [logo, setLogo] = useState(data.page.show_logo)
  const [colors, setColors] = useState(data.page.colors)
  const [blocks, setBlocks] = useState(data.page.blocks)
  const [banner, setBanner] = useState<string | null | undefined>(undefined)  // undefined = keep what is saved
  const picture = banner === undefined ? data.banner : banner
  const set = (i: number, b: ShopBlock) => setBlocks(blocks.map((x, j) => (j === i ? b : x)))
  const move = (i: number, by: number) => { const n = blocks.slice(); n.splice(i + by, 0, ...n.splice(i, 1)); setBlocks(n) }
  const pick = (f: File | undefined) => { if (!f) return; const r = new FileReader(); r.onload = () => setBanner(String(r.result)); r.readAsDataURL(f) }
  const save = (e: React.FormEvent) => {
    e.preventDefault()
    void api('PUT', '/settings/shop-page', { slug: slug || null, show_logo: logo, colors, blocks, ...(banner === undefined ? {} : { banner }) })
      .then(() => { toast(t(S.saved)); onSaved() }).catch(x => toast.error(msg(x)))
  }
  const check = 'size-5 accent-(--accent)'
  return (
    <details className="grid gap-3"><summary className="min-h-11 cursor-pointer font-semibold">{t(S.title)}</summary>
      <form className="mt-2 grid gap-3" onSubmit={save}>
        <label className="grid gap-1 text-sm"><span>{t(S.slug)}</span><input className="input" value={slug} onChange={e => setSlug(e.target.value.split('@')[0].toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-/, ''))} pattern="[a-z0-9][a-z0-9\-]{1,38}[a-z0-9]" maxLength={40} /><span className="text-muted">{t(S.slugEg)}</span></label>
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className={check} checked={logo} onChange={e => setLogo(e.target.checked)} />{t(S.logo)}</label>
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className={check} checked={!!colors} onChange={e => setColors(e.target.checked ? START : null)} />{t(S.own)}</label>
        {colors && <div className="flex flex-wrap gap-3">{(['background', 'text', 'accent'] as const).map(k =>
          <label key={k} className="grid gap-1 text-sm"><span>{t(S[k])}</span><input type="color" className="h-11 w-20" value={colors[k]} onChange={e => setColors({ ...colors, [k]: e.target.value })} /></label>)}</div>}
        <label className="grid gap-1 text-sm"><span>{t(S.banner)}</span><input type="file" accept="image/png,image/jpeg,image/webp" onChange={e => pick(e.target.files?.[0])} /></label>
        <p className="text-muted text-sm">{t(S.exif)}</p>
        {picture && <div className="grid justify-items-start gap-2"><img src={picture} alt={t(S.bannerB)} className="max-h-32 max-w-full object-contain" />
          <button type="button" className="btn btn-sm" onClick={() => { setBanner(null); setBlocks(blocks.filter(b => b.type !== 'banner')) }}>{t(S.removeBanner)}</button></div>}
        <fieldset className="grid gap-2"><legend className="text-sm font-semibold">{t(S.blocks)}</legend>
          {blocks.length === 0 && <p className="text-muted text-sm">{t(S.noBlocks)}</p>}
          {blocks.map((b, i) => <div key={i} className="grid gap-2 rounded-ui border border-hairline p-2">
            <div className="flex flex-wrap items-center gap-2"><span className="text-sm font-semibold">{i + 1}. {t(NAME[b.type])}</span>
              <button type="button" className="btn btn-sm" disabled={i === 0} onClick={() => move(i, -1)}>{t(S.up)}</button>
              <button type="button" className="btn btn-sm" disabled={i === blocks.length - 1} onClick={() => move(i, 1)}>{t(S.down)}</button>
              <button type="button" className="btn btn-sm" onClick={() => setBlocks(blocks.filter((_, j) => j !== i))}>{t(S.remove)}</button></div>
            {b.type === 'heading' && <input className="input" aria-label={t(S.heading)} value={b.text} onChange={e => set(i, { ...b, text: e.target.value })} required maxLength={120} />}
            {b.type === 'text' && <textarea className="input" rows={3} aria-label={t(S.para)} value={b.text} onChange={e => set(i, { ...b, text: e.target.value })} required maxLength={2000} />}
            {b.type === 'contact' && <div className="grid gap-2 sm:grid-cols-2">{(['phone', 'email', 'address', 'hours'] as const).map(k =>
              <input key={k} className="input" type={k === 'email' ? 'email' : 'text'} aria-label={t(S[k])} placeholder={t(S[k])} value={b[k]} maxLength={k === 'phone' ? 30 : k === 'address' ? 300 : 120} onChange={e => set(i, { ...b, [k]: e.target.value })} />)}</div>}
            {b.type === 'products' && <div className="flex flex-wrap gap-2">
              <input className="input" aria-label={t(S.heading)} placeholder={t(S.heading)} value={b.title} onChange={e => set(i, { ...b, title: e.target.value })} maxLength={120} />
              <select className="input" aria-label={t(S.products)} value={b.category ?? ''} onChange={e => set(i, { ...b, category: e.target.value || null })}>
                <option value="">{t(S.all)}</option>
                {[...new Set([...data.categories, ...(b.category ? [b.category] : [])])].map(c => <option key={c}>{c}</option>)}</select></div>}
          </div>)}
          <div className="flex flex-wrap gap-2">{(['heading', 'text', 'banner', 'products', 'contact'] as const).map(type =>
            <button key={type} type="button" className="btn btn-sm" disabled={blocks.length >= 20 || (type === 'banner' && (!picture || blocks.some(b => b.type === 'banner')))}
              onClick={() => setBlocks([...blocks, type === 'banner' ? { type } : type === 'products' ? { type, title: '', category: null } : type === 'contact' ? { type, phone: '', email: '', address: '', hours: '' } : { type, text: '' }])}>{t(S.add)}: {t(NAME[type])}</button>)}</div>
        </fieldset>
        <div><button type="submit" className="btn">{t(S.save)}</button></div>
      </form>
    </details>
  )
}
