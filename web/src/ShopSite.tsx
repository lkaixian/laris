import { useRef, useState } from 'react'
import { api, fileBlob } from './api'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { ConfirmDialog } from './kit'
import { size } from './Storage'
import { useToast } from './Toast'
import { Async, msg, useFetch } from './ui'

// The business's own web pages in place of the page made above it (src/api/shop_site.py). Owner only, like the rest of Online shop.
interface Site { live: boolean; shop_open: boolean; preview: string; address: string | null; files: number; bytes: number; uploaded_at: string
  notes: { left_out?: string[]; unknown?: string[]; outside?: string[]; rooted?: string[]; not_utf8?: string[]; no_enquiry?: boolean } }
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('Use your own website instead', 'Guna laman web anda sendiri', '改用您自己的网站', 'உங்கள் சொந்த இணையதளத்தைப் பயன்படுத்துங்கள்'),
  p: x('Already have web pages, or someone who makes them? Upload them as one .zip and LARIS shows them at your shop address, with your products filled in. HTML, CSS, JavaScript, pictures and fonts. It counts as storage of your plan.',
    'Sudah ada halaman web, atau seseorang yang membuatnya? Muat naik sebagai satu .zip dan LARIS memaparkannya di alamat kedai anda, dengan produk anda diisi. HTML, CSS, JavaScript, gambar dan fon. Ia dikira sebagai storan pelan anda.',
    '已有网页，或有人为您制作？将它们打包成一个 .zip 上传，LARIS 会在您的店面网址上显示，并填入您的产品。支持 HTML、CSS、JavaScript、图片和字体，计入您套餐的存储空间。',
    'ஏற்கனவே இணையப் பக்கங்கள் உள்ளனவா, அல்லது அவற்றை உருவாக்குபவர் உள்ளாரா? ஒரே .zip ஆகப் பதிவேற்றினால், உங்கள் பொருட்களை நிரப்பி LARIS உங்கள் கடை முகவரியில் காட்டும். HTML, CSS, JavaScript, படங்கள், எழுத்துருக்கள். இது உங்கள் திட்டத்தின் சேமிப்பிடத்தில் கணக்கிடப்படும்.'),
  one: x('On the Free plan it is one page, index.html, with as many styles and pictures as fit.', 'Pada pelan Free, ia satu halaman, index.html, dengan gaya dan gambar seberapa banyak yang muat.', '免费套餐只能有一个页面 index.html，样式和图片放得下即可。', 'Free திட்டத்தில் index.html என்ற ஒரே பக்கம்; பாணிகளும் படங்களும் இடம் உள்ளவரை.'),
  starter: x('Get a starter website', 'Dapatkan laman web permulaan', '下载示例网站', 'தொடக்க இணையதளத்தைப் பெறு'), guide: x('How to make one', 'Cara membuatnya', '制作方法', 'எப்படி உருவாக்குவது'),
  up: x('Upload .zip', 'Muat naik .zip', '上传 .zip', '.zip பதிவேற்று'), again: x('Replace', 'Ganti', '替换', 'மாற்று'), remove: x('Remove', 'Buang', '删除', 'நீக்கு'),
  files: x('{0} files, {1}', '{0} fail, {1}', '{0} 个文件，{1}', '{0} கோப்புகள், {1}'), look: x('Look at it', 'Lihat', '查看', 'பார்'),
  on: x('Customers see this website.', 'Pelanggan melihat laman web ini.', '顾客看到的是此网站。', 'வாடிக்கையாளர்கள் இந்த இணையதளத்தைப் பார்க்கிறார்கள்.'),
  closed: x('Your shop is closed, so nobody sees it yet. Open the shop under Address.', 'Kedai anda ditutup, jadi belum ada sesiapa melihatnya. Buka kedai di bawah Alamat.', '您的店面已关闭，还没有人能看到。请在“网址”中开启店面。', 'உங்கள் கடை மூடப்பட்டுள்ளது; எனவே யாரும் இன்னும் பார்க்க முடியாது. முகவரியின் கீழ் கடையைத் திறக்கவும்.'),
  off: x('Only you can see it, through “Look at it”. Customers see the LARIS page above.', 'Hanya anda boleh melihatnya, melalui “Lihat”. Pelanggan melihat halaman LARIS di atas.', '只有您能通过“查看”看到它。顾客看到的是上面的 LARIS 页面。', '“பார்” மூலம் நீங்கள் மட்டுமே பார்க்க முடியும். வாடிக்கையாளர்கள் மேலுள்ள LARIS பக்கத்தைப் பார்க்கிறார்கள்.'),
  show: x('Show it to customers', 'Paparkan kepada pelanggan', '向顾客显示', 'வாடிக்கையாளர்களுக்குக் காட்டு'), hide: x('Go back to the LARIS page', 'Kembali ke halaman LARIS', '改回 LARIS 页面', 'LARIS பக்கத்துக்குத் திரும்பு'),
  saved: x('Website uploaded', 'Laman web dimuat naik', '网站已上传', 'இணையதளம் பதிவேற்றப்பட்டது'), sure: x('Remove this website? Customers see the LARIS page again.', 'Buang laman web ini? Pelanggan akan melihat halaman LARIS semula.', '删除此网站？顾客将重新看到 LARIS 页面。', 'இந்த இணையதளத்தை நீக்கவா? வாடிக்கையாளர்கள் மீண்டும் LARIS பக்கத்தைப் பார்ப்பார்கள்.'),
  check: x('Please check', 'Sila semak', '请检查', 'சரிபார்க்கவும்'),
  left_out: x('Left out, because LARIS does not serve this kind of file (PHP does not run here):', 'Ditinggalkan, kerana LARIS tidak memaparkan jenis fail ini (PHP tidak berjalan di sini):', '已略过，因为 LARIS 不提供这类文件（这里不运行 PHP）：', 'விடப்பட்டவை; LARIS இவ்வகைக் கோப்பை வழங்காது (PHP இங்கே இயங்காது):'),
  unknown: x('LARIS does not know these words, so they are shown as typed:', 'LARIS tidak kenal perkataan ini, jadi ia dipaparkan seadanya:', 'LARIS 不认识这些词，会原样显示：', 'இச்சொற்கள் LARIS க்குத் தெரியாது; தட்டச்சு செய்தபடியே தெரியும்:'),
  outside: x('Loaded from other websites, which browsers will block. Put these files in the zip:', 'Dimuatkan daripada laman lain, dan pelayar akan menyekatnya. Masukkan fail ini ke dalam zip:', '从其他网站加载，会被浏览器拦截。请将这些文件放入压缩包：', 'பிற தளங்களிலிருந்து ஏற்றப்படுபவை; உலாவி தடுக்கும். இக்கோப்புகளை zip இல் வைக்கவும்:'),
  rooted: x('Addresses that start with / do not work here. Write css/style.css, not /css/style.css, in:', 'Alamat yang bermula dengan / tidak berfungsi di sini. Tulis css/style.css, bukan /css/style.css, dalam:', '以 / 开头的地址在这里无效。请写 css/style.css，而不是 /css/style.css。涉及：', '/ உடன் தொடங்கும் முகவரிகள் இங்கே வேலை செய்யாது. /css/style.css அல்ல, css/style.css என எழுதவும்:'),
  not_utf8: x('Save these pages as UTF-8, or some letters look wrong:', 'Simpan halaman ini sebagai UTF-8, jika tidak sesetengah huruf kelihatan salah:', '请将这些页面保存为 UTF-8，否则部分文字会显示错误：', 'இப்பக்கங்களை UTF-8 ஆகச் சேமிக்கவும்; இல்லையெனில் சில எழுத்துகள் தவறாகத் தெரியும்:'),
  no_enquiry: x('Your enquiry form is off, so “Send an enquiry” leads nowhere. Turn it on under Settings, Customers.', 'Borang pertanyaan anda dimatikan, jadi “Hantar pertanyaan” tidak ke mana-mana. Hidupkan di Tetapan, Pelanggan.', '您的询价表单已关闭，因此“发送询价”没有去处。请在“设置 > 客户”中开启。', 'உங்கள் விசாரணைப் படிவம் அணைக்கப்பட்டுள்ளது; எனவே “விசாரணை அனுப்பு” எங்கும் செல்லாது. அமைப்புகள், வாடிக்கையாளர்கள் பகுதியில் இயக்கவும்.'),
}
const LISTS = ['left_out', 'unknown', 'outside', 'rooted', 'not_utf8'] as const

export function ShopSite() {
  useLang()
  const toast = useToast()
  const s = useFetch<{ site: Site | null; pages?: number | null }>('/shop/site')
  const [busy, setBusy] = useState(false)
  const [ask, setAsk] = useState(false)
  const pick = useRef<HTMLInputElement>(null)
  const run = async (call: () => Promise<unknown>, done?: Text) => {
    setBusy(true)
    try { await call(); if (done) toast(t(done)); s.reload() } catch (e) { toast.error(msg(e)) } finally { setBusy(false); if (pick.current) pick.current.value = '' }
  }
  const send = (file: File) => { const f = new FormData(); f.append('file', file); void run(() => api('PUT', '/shop/site', f), S.saved) }
  const starter = async () => { try { const url = URL.createObjectURL(await fileBlob('/shop/site/starter')), a = document.createElement('a'); a.href = url; a.download = 'shop-website.zip'; a.click(); URL.revokeObjectURL(url) } catch (e) { toast.error(msg(e)) } }
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="own-site" data-guide="shop-own-site">
      <h2 id="own-site" className="text-base font-semibold">{t(S.h)}</h2>
      <p className="max-w-prose text-sm">{t(S.p)} {s.data?.pages === 1 && <strong>{t(S.one)} </strong>}<a className="link" href="#/support/own-shop-website">{t(S.guide)}</a></p>
      <input ref={pick} type="file" hidden accept=".zip,application/zip" onChange={e => { const f = e.target.files?.[0]; if (f) send(f) }} />
      <Async s={s} empty={!s.data} rows={2}>{s.data && <Body site={s.data.site} busy={busy} pick={() => pick.current?.click()} starter={() => void starter()} remove={() => setAsk(true)}
        live={v => void run(() => api('POST', '/shop/site/live', { live: v }))} />}</Async>
      <ConfirmDialog open={ask} danger title={t(S.h)} body={t(S.sure)} confirmLabel={t(S.remove)} onCancel={() => setAsk(false)} onConfirm={() => { setAsk(false); void run(() => api('DELETE', '/shop/site')) }} />
    </section>
  )
}

function Body({ site, busy, pick, starter, remove, live }: { site: Site | null; busy: boolean; pick: () => void; starter: () => void; remove: () => void; live: (v: boolean) => void }) {
  const get = <button type="button" className="btn" onClick={starter}>{t(S.starter)}</button>
  if (!site) return <div className="flex flex-wrap gap-2"><button type="button" className="btn btn-primary" disabled={busy} onClick={pick}>{busy ? '…' : t(S.up)}</button>{get}</div>
  const lists = LISTS.filter(k => site.notes[k]?.length)
  return (
    <>
      <p role="status" className="text-sm"><strong>{t(!site.live ? S.off : site.shop_open ? S.on : S.closed)}</strong><br />
        <span className="text-muted">{t(S.files).replace('{0}', String(site.files)).replace('{1}', size(site.bytes))} ({site.uploaded_at.slice(0, 10)})</span></p>
      {(lists.length > 0 || site.notes.no_enquiry) && <div className="grid gap-1 rounded-ui border border-warn p-3 text-sm"><p className="font-semibold">{t(S.check)}</p>
        <ul className="list-disc pl-5">{lists.map(k => <li key={k} className="break-words">{t(S[k])} {site.notes[k]!.join(', ')}</li>)}{site.notes.no_enquiry && <li>{t(S.no_enquiry)}</li>}</ul></div>}
      <div className="flex flex-wrap gap-2">
        <a className="btn" href={site.preview} target="_blank" rel="noreferrer">{t(S.look)}</a>
        <button type="button" className={site.live ? 'btn' : 'btn btn-primary'} disabled={busy} onClick={() => live(!site.live)}>{t(site.live ? S.hide : S.show)}</button>
        <button type="button" className="btn" disabled={busy} onClick={pick}>{busy ? '…' : t(S.again)}</button>
        {get}
        <button type="button" className="btn btn-danger" disabled={busy} onClick={remove}>{t(S.remove)}</button>
      </div>
    </>
  )
}
