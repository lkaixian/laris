import { useState } from 'react'
import { api } from './api'
import { Icon } from './icons'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { ShopSite } from './ShopSite'
import { useToast } from './Toast'
import { Async, msg, PageHeader, useFetch } from './ui'

// The shop website inside LARIS: whether it is open, its address, and the way to the editor (LARIS Websites, src/builder/Site.tsx). The website itself is made there.
export interface ShopInfo { enabled: boolean; items: number; slug: string | null; web_form: boolean }
interface Site { open: boolean; address: string | null; qr: string | null; published: boolean; changed: boolean; preview: string | null }
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  title: x('Online shop', 'Kedai dalam talian', '网上店面', 'இணைய அங்காடி'), lead: x('Your website, with the products you choose to show.', 'Laman web anda, dengan produk yang anda pilih untuk dipapar.', '您的网站，显示您选择的产品。', 'நீங்கள் காட்டத் தேர்ந்தெடுத்த பொருட்களுடன் உங்கள் இணையதளம்.'),
  isOn: x('Customers can open your website.', 'Pelanggan boleh membuka laman web anda.', '顾客可以打开您的网站。', 'வாடிக்கையாளர்கள் உங்கள் இணையதளத்தைத் திறக்கலாம்.'), isOff: x('Your website is switched off. Nobody else can see it.', 'Laman web anda dimatikan. Tiada orang lain boleh melihatnya.', '您的网站已关闭，其他人看不到。', 'உங்கள் இணையதளம் அணைக்கப்பட்டுள்ளது. வேறு யாரும் பார்க்க முடியாது.'),
  turnOn: x('Switch it on', 'Hidupkan', '开启', 'இயக்கு'), turnOff: x('Switch it off', 'Matikan', '关闭', 'அணை'), edit: x('Edit in LARIS Websites', 'Sunting dalam LARIS Websites', '在 LARIS Websites 中编辑', 'LARIS Websites இல் திருத்து'), make: x('Make your website', 'Bina laman web anda', '制作您的网站', 'உங்கள் இணையதளத்தை உருவாக்கு'),
  see: x('Open the website', 'Buka laman web', '打开网站', 'இணையதளத்தைத் திற'), copy: x('Copy address', 'Salin alamat', '复制网址', 'முகவரியை நகலெடு'), copied: x('Address copied', 'Alamat disalin', '网址已复制', 'முகவரி நகலெடுக்கப்பட்டது'),
  never: x('It shows your products until you publish pages of your own.', 'Ia memaparkan produk anda sehingga anda menerbitkan halaman sendiri.', '在您发布自己的页面之前，它会显示您的产品。', 'நீங்கள் சொந்தப் பக்கங்களை வெளியிடும் வரை உங்கள் பொருட்களைக் காட்டும்.'), waits: x('Your draft has changes that are not published.', 'Draf anda ada perubahan yang belum diterbitkan.', '草稿中有未发布的更改。', 'உங்கள் வரைவில் வெளியிடாத மாற்றங்கள் உள்ளன.'),
  shared: x('Your draft can be opened by whoever has its link. Stop that in the editor, under Share.', 'Draf anda boleh dibuka oleh sesiapa yang ada pautannya. Hentikan dalam editor, di bawah Kongsi.', '任何有链接的人都可以打开您的草稿。可在编辑器的“分享”中停止。', 'இணைப்பு உள்ள எவரும் உங்கள் வரைவைத் திறக்கலாம். எடிட்டரில் பகிர் பகுதியில் நிறுத்தலாம்.'),
  none: x('No product shows in the shop yet. Photograph your products under Catalog photos, confirm them, then tick "Show on public storefront" on each one.', 'Belum ada produk dipapar di kedai. Ambil foto produk di Foto katalog, sahkan, kemudian tandakan "Papar di kedai awam" pada setiap satu.', '店面还没有产品。请在“目录照片”中拍摄并确认产品，然后在每个产品上勾选“在公开店面显示”。', 'அங்காடியில் இன்னும் பொருள் இல்லை. பட்டியல் படங்களில் பொருட்களைப் படம் எடுத்து, உறுதிசெய்து, ஒவ்வொன்றிலும் "பொது அங்காடியில் காட்டு" என்பதைத் தேர்வு செய்யவும்.'),
  n: x('Products shown: {0}', 'Produk dipapar: {0}', '显示的产品：{0}', 'காட்டப்படும் பொருட்கள்: {0}'), choose: x('Choose products', 'Pilih produk', '选择产品', 'பொருட்களைத் தேர்வு செய்'), qr: x('QR code of your website', 'Kod QR laman web anda', '您网站的二维码', 'உங்கள் இணையதளத்தின் QR குறியீடு'), get: x('Download QR code', 'Muat turun kod QR', '下载二维码', 'QR குறியீட்டைப் பதிவிறக்கு'),
}

export function OnlineShop() {
  useLang()
  const s = useFetch<Site & ShopInfo & { products: unknown[] }>('/website')
  return <><PageHeader title={t(S.title)} description={t(S.lead)} /><Async s={s} rows={3}>{s.data && <Card d={s.data} reload={s.reload} />}</Async><ShopSite /></>
}

function Card({ d, reload }: { d: Site & { products: unknown[] }; reload: () => void }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const address = d.address && new URL(d.address, location.origin).href
  const qr = d.qr && 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(d.qr)
  const turn = async () => { setBusy(true); try { await api('PUT', '/settings/shop', { enabled: !d.open }); reload() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) } }
  const copy = () => void Promise.resolve().then(() => navigator.clipboard.writeText(address!)).then(() => toast(t(S.copied)), () => toast.error(address!))
  return (
    <section className="card flex flex-wrap items-start justify-between gap-6" aria-labelledby="shop-state" data-guide="shop-site">
      <div className="grid min-w-0 flex-1 gap-3">
        <h2 id="shop-state" role="status" className="text-lg font-semibold">{t(d.open ? S.isOn : S.isOff)}</h2>
        {address && <p className="break-all">{address}</p>}
        {(!d.published || d.changed) && <p className="text-sm text-muted">{t(d.published ? S.waits : S.never)}</p>}
        {d.preview && <p className="text-sm text-muted">{t(S.shared)}</p>}
        <div className="flex flex-wrap gap-2">
          <a className="btn btn-primary" href="/builder#/website"><Icon name="pencil" className="size-4" />{t(d.published ? S.edit : S.make)}</a>
          {address && <><a className="btn" href={address} target="_blank" rel="noreferrer">{t(S.see)}</a><button type="button" className="btn" onClick={copy}>{t(S.copy)}</button></>}
          <button type="button" className="btn" disabled={busy} onClick={() => void turn()}>{t(d.open ? S.turnOff : S.turnOn)}</button>
        </div>
        <p className="text-sm">{d.products.length ? t(S.n).replace('{0}', String(d.products.length)) : t(S.none)} <a className="link" href="#/catalog">{t(S.choose)}</a></p>
      </div>
      {qr && <div className="grid justify-items-center gap-2"><img src={qr} alt={t(S.qr)} width={144} height={144} className="bg-white" /><a className="link text-sm" href={qr} download="website-qr.svg">{t(S.get)}</a></div>}
    </section>
  )
}
