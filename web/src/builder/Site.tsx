// LARIS Websites, the editor: pages and sections on the left, the real page in the middle, what is chosen on the right. Under 1024px: one at a time.
// The page in the middle is ShopView, the same component customers get. Server: src/api/websites.py, docs/WEBSITES.md.
import { useContext, useEffect, useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { api } from '../api'
import { Async, msg, useFetch } from '../ui'
import { Icon } from '../icons'
import type { IconName } from '../icons'
import { useToast } from '../Toast'
import { pick, t, useLang } from '../i18n'
import type { Text } from '../i18n'
import { addressOk, canReach, cleanSlug, contrast, DEFAULT_COLORS, inLanguage, LEAST, linkName, missing, MOST_PAGES, MOST_SECTIONS, moved, pageAddress, readable, slugOk, spliced, unfinishedSite } from '../shopLogic'
import type { Has, ShopBlock, SiteDraft, SitePage } from '../shopLogic'
import { ShopView } from '../ShopView'
import type { ShopImg, ShopPageData } from '../ShopView'
import { autosave, change, newId, redo, start, undo } from './logic'
import type { Autosave, History } from './logic'
import { BlockForm, Fetched, Field, fresh, GAP, LookPane, NAME, picPath, S } from './SiteParts'
import type { SiteData, SiteState } from './SiteParts'
import { Adder, Steps, Top, Who } from './Top'
import { kept } from './unsaved'
import { Versions } from './Versions'
import { S as F } from './words'

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const W = {
  name: x('LARIS Websites', 'LARIS Websites', 'LARIS Websites', 'LARIS Websites'), all: x('LARIS Builder', 'LARIS Builder', 'LARIS Builder', 'LARIS Builder'),
  pages: x('Pages', 'Halaman', '页面', 'பக்கங்கள்'), addPage: x('Add a page', 'Tambah halaman', '添加页面', 'பக்கம் சேர்'), newPage: x('New page', 'Halaman baharu', '新页面', 'புதிய பக்கம்'),
  free: x('A website on the Free plan has one page.', 'Laman web pada pelan Free mempunyai satu halaman.', '免费套餐的网站只有一个页面。', 'Free திட்டத்தில் இணையதளம் ஒரே பக்கம் கொண்டது.'),
  sections: x('Sections on this page', 'Bahagian pada halaman ini', '此页面的版块', 'இந்தப் பக்கத்தின் பகுதிகள்'), top: x('Top of the page and look', 'Bahagian atas dan rupa', '页面顶部与外观', 'பக்கத்தின் மேல்பகுதியும் தோற்றமும்'),
  add: x('Add a section', 'Tambah bahagian', '添加版块', 'பகுதி சேர்'), edit: x('Edit', 'Sunting', '编辑', 'திருத்து'), look: x('Look', 'Rupa', '外观', 'தோற்றம்'), versions: x('Save points', 'Titik simpan', '存档点', 'சேமிப்புப் புள்ளிகள்'),
  settings: x('Page settings', 'Tetapan halaman', '页面设置', 'பக்க அமைப்புகள்'), title: x('Name of the page', 'Nama halaman', '页面名称', 'பக்கத்தின் பெயர்'), address: x('Address of the page', 'Alamat halaman', '页面网址', 'பக்கத்தின் முகவரி'),
  place: x('Link to it', 'Pautan ke halaman ini', '链接位置', 'இதற்கான இணைப்பு'), menu: x('In the menu at the top', 'Dalam menu di atas', '顶部菜单', 'மேல் பட்டியில்'), foot: x('At the bottom of every page', 'Di bahagian bawah setiap halaman', '每页底部', 'ஒவ்வொரு பக்கத்தின் அடியிலும்'),
  none: x('Nowhere: only people with the address find it', 'Tiada: hanya orang yang ada alamat menemuinya', '不显示：只有知道网址的人能找到', 'எங்கும் இல்லை: முகவரி தெரிந்தவர்கள் மட்டும் காண்பார்கள்'),
  says: x('What search engines and shared links say about it', 'Apa yang dipapar oleh enjin carian dan pautan kongsi', '搜索引擎和分享链接显示的说明', 'தேடுபொறிகளும் பகிர்ந்த இணைப்புகளும் சொல்வது'), saysNote: x('One or two sentences. Left empty, they use the line about you.', 'Satu atau dua ayat. Jika kosong, baris tentang anda digunakan.', '一两句话。留空则使用您的一句话介绍。', 'ஒன்று அல்லது இரண்டு வாக்கியங்கள். காலியாக விட்டால் உங்களைப் பற்றிய வரி பயன்படும்.'),
  footer: x('Words at the bottom of every page', 'Tulisan di bawah setiap halaman', '每页底部的文字', 'ஒவ்வொரு பக்கத்தின் அடியிலும் உள்ள சொற்கள்'), footerEg: x('For example your registration number', 'Contohnya nombor pendaftaran anda', '例如您的注册号码', 'உதாரணமாக உங்கள் பதிவு எண்'),
  delPage: x('Delete this page', 'Padam halaman ini', '删除此页面', 'இந்தப் பக்கத்தை நீக்கு'), upPage: x('Move the page up', 'Naikkan halaman', '上移页面', 'பக்கத்தை மேலே நகர்த்து'), downPage: x('Move the page down', 'Turunkan halaman', '下移页面', 'பக்கத்தைக் கீழே நகர்த்து'),
  hint: x('Press a part to change it. Drag it by its handle.', 'Tekan satu bahagian untuk mengubahnya. Seret dengan pemegangnya.', '点击任何部分即可修改，拖动手柄可移动。', 'மாற்ற ஒரு பகுதியை அழுத்தவும். கைப்பிடியால் இழுக்கவும்.'), drag: x('Drag to move, or press the up and down arrow keys: {0}', 'Seret untuk alih, atau tekan anak panah atas dan bawah: {0}', '拖动移动，或按上下方向键：{0}', 'நகர்த்த இழுக்கவும், அல்லது மேல், கீழ் அம்புக்குறிகளை அழுத்தவும்: {0}'),
  empty: x('This page has no sections yet.', 'Halaman ini belum ada bahagian.', '此页面还没有版块。', 'இந்தப் பக்கத்தில் இன்னும் பகுதிகள் இல்லை.'), start: x('Start from a ready website', 'Mula daripada laman web sedia ada', '从现成网站开始', 'தயார் இணையதளத்திலிருந்து தொடங்கு'), startNote: x('It replaces what is here. Undo brings it back.', 'Ia menggantikan apa yang ada di sini. Buat asal mengembalikannya.', '会替换现有内容，可用“撤销”恢复。', 'இங்குள்ளதை மாற்றும். செயல்தவிர் மீட்டெடுக்கும்.'),
  own: x('Customers see the website you uploaded as files. What you publish here shows when you take that one down.', 'Pelanggan melihat laman web yang anda muat naik sebagai fail. Yang diterbitkan di sini muncul apabila laman itu diturunkan.', '顾客现在看到的是您上传的网站文件。撤下它之后，才会显示这里发布的内容。', 'நீங்கள் கோப்புகளாகப் பதிவேற்றிய இணையதளத்தை வாடிக்கையாளர்கள் பார்க்கிறார்கள். அதை அகற்றியதும் இங்கு வெளியிட்டது தெரியும்.'), ownGo: x('See your uploaded website', 'Lihat laman yang dimuat naik', '查看上传的网站', 'பதிவேற்றிய இணையதளத்தைப் பார்'),
  closed: x('closed', 'ditutup', '已关闭', 'மூடப்பட்டது'),
  canOpen: x('Customers can open the website', 'Pelanggan boleh membuka laman web', '顾客可以打开网站', 'வாடிக்கையாளர்கள் இணையதளத்தைத் திறக்கலாம்'), offNote: x('Switched off, nobody finds it, and its QR code and links do not work until you switch it on again.', 'Jika dimatikan, tiada sesiapa menemuinya, dan kod QR serta pautannya tidak berfungsi sehingga dihidupkan semula.', '关闭后任何人都找不到，二维码和链接也会失效，直到您重新开启。', 'அணைத்தால் யாரும் காண முடியாது; மீண்டும் இயக்கும் வரை QR குறியீடும் இணைப்புகளும் வேலை செய்யாது.'),
  first: x('Publish the website first. Until then customers see only your products.', 'Terbitkan laman web dahulu. Sebelum itu pelanggan hanya melihat produk anda.', '请先发布网站，在此之前顾客只看到您的产品。', 'முதலில் இணையதளத்தை வெளியிடவும். அதுவரை வாடிக்கையாளர்கள் உங்கள் பொருட்களை மட்டும் பார்ப்பார்கள்.'),
  nameNow: x('Change the name', 'Tukar nama', '更改名称', 'பெயரை மாற்று'), showDraft: x('Show the draft to somebody', 'Tunjukkan draf kepada seseorang', '让别人看草稿', 'வரைவை ஒருவருக்குக் காட்டு'),
  draftNote: x('Whoever has this link sees the website as it is here, before you publish. Switch it off to stop sharing; the link then never works again.', 'Sesiapa yang ada pautan ini melihat laman web seperti di sini, sebelum diterbitkan. Matikan untuk berhenti berkongsi; pautan itu tidak akan berfungsi lagi.', '有此链接的人可以在发布前看到这里的网站。关闭即停止分享，该链接将永久失效。', 'இந்த இணைப்பு உள்ளவர்கள், வெளியிடும் முன் இணையதளத்தைப் பார்ப்பார்கள். பகிர்வதை நிறுத்த அணைக்கவும்; அந்த இணைப்பு மீண்டும் வேலை செய்யாது.'),
  noDraft: x('Nothing waits to be published, so the draft looks the same as the website.', 'Tiada apa yang menunggu diterbitkan, jadi draf sama seperti laman web.', '没有待发布的更改，草稿与网站相同。', 'வெளியிட எதுவும் காத்திருக்கவில்லை; வரைவும் இணையதளமும் ஒன்றே.'),
  pressed: x('Published. Customers see it now.', 'Diterbitkan. Pelanggan melihatnya sekarang.', '已发布，顾客现在可以看到。', 'வெளியிடப்பட்டது. வாடிக்கையாளர்கள் இப்போது பார்க்கிறார்கள்.'), pressedOff: x('Published, but the website is switched off. Switch it on below.', 'Diterbitkan, tetapi laman web dimatikan. Hidupkan di bawah.', '已发布，但网站处于关闭状态，请在下方开启。', 'வெளியிடப்பட்டது, ஆனால் இணையதளம் அணைக்கப்பட்டுள்ளது. கீழே இயக்கவும்.'),
  form: x('Your form “{0}” shows here', 'Borang anda “{0}” dipapar di sini', '您的表单“{0}”显示在此', 'உங்கள் “{0}” படிவம் இங்கே தெரியும்'), takenAddress: x('Another page has this address already.', 'Halaman lain sudah menggunakan alamat ini.', '其他页面已使用此网址。', 'வேறு பக்கம் இந்த முகவரியைப் பயன்படுத்துகிறது.'),
} satisfies Record<string, Text>
const ICON: Record<ShopBlock['type'], IconName> = { products: 'store', image: 'camera', gallery: 'camera', heading: 'pencil', text: 'menu', columns: 'pipeline', faq: 'ask', reviews: 'check', form: 'tracker', hours: 'clock', contact: 'contacts', links: 'globe', button: 'right', banner: 'monitor' }
const ORDER: ShopBlock['type'][] = ['products', 'heading', 'text', 'image', 'gallery', 'columns', 'form', 'button', 'faq', 'reviews', 'hours', 'contact', 'links', 'banner']
const ONCE: ShopBlock['type'][] = ['banner', 'contact', 'hours']

interface Entry { meta: SiteData; h: History<SiteDraft>; save: Autosave<SiteDraft> }
const KEY = 'website'
/** A server that was not told its own address sends /shop/...; then it is the one we are on. */
export const whole = (a: string | null) => a && new URL(a, location.origin).href
function entryFor(d: SiteData): Entry {
  const old = kept.get(KEY) as Entry | undefined
  if (old?.save.dirty()) return old
  const entry: Entry = { meta: d, h: start(d.draft), save: autosave<SiteDraft>(async draft => { entry.meta = { ...entry.meta, ...await api<SiteState>('PUT', '/website', { draft }) } }) }
  kept.set(KEY, entry)
  return entry
}

export function Website() {
  useLang()
  const s = useFetch<SiteData>('/website')
  if (s.data) return <Work first={s.data} />
  return <><Top start={<a className="btn" href="#/start">{t(W.all)}</a>} /><main id="main" className="b-page"><Async s={s}>{null}</Async></main></>
}

/** What a page is drawn from: an unfinished section shows what it still needs. */
function drawn(meta: SiteData, d: SiteDraft, page: SitePage | undefined, blocks: ShopBlock[]) {
  const all = [d.blocks, ...d.pages.map(p => p.blocks)].flat()
  const c = d.colors ?? DEFAULT_COLORS, poor = Math.min(contrast(c.text, c.background), contrast(c.accent, c.background)) < LEAST
  const contact = all.find(x => x.type === 'contact' && x.phone)
  const shown: ShopPageData = {
    business: meta.business, logo_url: d.show_logo ? meta.logo_url : null, banner: d.cover ? 'cover' : meta.banner, enquiry_url: meta.web_form ? '#' : null, colors: poor ? { ...c, text: readable(c.text, c.background), accent: readable(c.accent, c.background) } : c,
    look: d.look, tagline: d.tagline, notice: d.notice, search: d.search, footer: d.footer, phone: contact?.type === 'contact' ? contact.phone : '', items: meta.products.map(p => ({ ...p, picture: !!p.image })),
    page: page ?? null, pages: d.pages.map(p => ({ ...p, name: p.name || t(W.newPage) })),
    blocks: blocks.map(k => k.type === 'heading' || k.type === 'text' ? { ...k, text: k.text || `[${t(GAP.text)}]` } : k.type === 'button' ? { ...k, text: k.text || `[${t(GAP.text)}]` } : k.type === 'faq' ? { ...k, items: k.items.map(q => ({ q: q.q || `[${t(S.q)}]`, a: q.a })) }
      : k.type === 'gallery' && !k.pictures.length ? { ...k, pictures: [''] } : k.type === 'columns' ? { ...k, items: k.items.map(q => q.title || q.text || q.picture ? q : { ...q, title: `[${t(S.headline)}]` }) }
      : k.type === 'hours' ? { ...k, items: k.items.map(q => ({ days: q.days || t(S.daysEg), time: q.time || t(S.timeEg) })) } : k.type === 'reviews' ? { ...k, items: k.items.map(q => ({ ...q, text: q.text || `[${t(GAP.text)}]` })) }
      : k.type === 'links' ? { ...k, links: k.links.map((u, n) => ({ url: u || `#${n}`, name: linkName(u) ?? `[${t(S.address)}]` })) } : k),
  }
  const Img: ShopImg = ({ kind, id, alt }) => {
    const path = kind === 'picture' ? id && picPath(id) : meta.products.find(p => p.id === id)?.image
    return path ? <Fetched path={path} alt={alt} /> : <span className="shop-empty">{t(GAP.picture)}</span>
  }
  return { shown, Img }
}

/** The front page as it is in the editor, small, to look at only. */
export function SiteShot({ data, d }: { data: SiteData; d: SiteDraft }) {
  const box = useRef<HTMLDivElement>(null)
  const [room, setRoom] = useState(0)
  useEffect(() => { const o = new ResizeObserver(([e]) => setRoom(e.contentRect.width)); if (box.current) o.observe(box.current); return () => o.disconnect() }, [])
  const { shown, Img } = drawn(data, d, undefined, d.blocks)
  return <div ref={box} className="b-shot" inert aria-hidden="true">{room > 0 && <div style={{ width: room < 480 ? 560 : 1120, zoom: room / (room < 480 ? 560 : 1120) }}><ShopView d={shown} Img={Img} /></div>}</div>
}
/** The website as it is being edited in this tab, when not all of it is sent yet. */
export const siteDraft = (data: SiteData) => (kept.get(KEY) as Entry | undefined)?.h.now ?? data.draft

type Pane = 'list' | 'set' | 'view'
type Panel = 'part' | 'look' | 'versions'
const narrow = () => matchMedia('(max-width: 1023px)').matches

function Work({ first }: { first: SiteData }) {
  const org = useContext(Who)?.org.name ?? 'LARIS'
  const toast = useToast()
  const [entry] = useState(() => entryFor(first))
  const [, setN] = useState(0)
  const redraw = () => setN(n => n + 1)
  const [at, setAt] = useState('home')  // the page that is open
  const [sel, setSel] = useState<number | null>(null)  // a section of it, or the page itself
  const [panel, setPanel] = useState<Panel>('look')
  const [tab, setTab] = useState<Pane>('list')
  const [wide, setWide] = useState(() => matchMedia('(min-width: 80rem)').matches)
  const [sharing, setSharing] = useState(''), [busy, setBusy] = useState(false), [said, setSaid] = useState('')
  const [over, setOver] = useState<number>()
  const drag = useRef<number>(undefined)
  const toForm = useRef(false)
  useEffect(() => {
    const off = entry.save.subscribe(redraw)
    return () => { off(); void entry.save.flush().then(ok => { if (!ok) toast.error(t(F.failed).replace('{0}', msg(entry.save.error))) }) }
  }, [entry])  // eslint-disable-line react-hooks/exhaustive-deps

  const d = entry.h.now, meta = entry.meta, state = entry.save.state
  const page = d.pages.find(p => p.id === at), here = page?.id ?? 'home', blocks = page?.blocks ?? d.blocks
  const b = sel === null ? undefined : blocks[sel]
  const put = (h: History<SiteDraft>) => { if (h === entry.h) return; entry.h = h; entry.save.set(h.now); redraw() }
  const edit = (part: Partial<SiteDraft>, key = '') => put(change(entry.h, { ...entry.h.now, ...part }, key))
  const editPage = (id: string, part: Partial<SitePage>, key = '') => edit({ pages: entry.h.now.pages.map(p => p.id === id ? { ...p, ...part } : p) }, key && `${id}.${key}`)
  const setBlocks = (next: ShopBlock[], key = '') => page ? editPage(page.id, { blocks: next }, key) : edit({ blocks: next }, key && `home.${key}`)
  useEffect(() => { if (toForm.current) { toForm.current = false; document.querySelector<HTMLElement>('#s-part :is(input:not([type=file]), textarea, select, button)')?.focus() } })

  const all = [d.blocks, ...d.pages.map(p => p.blocks)].flat()
  const has: Has = { banner: !!d.cover || !!meta.banner, form: meta.web_form, forms: meta.forms.filter(f => f.ready).map(f => f.id), pages: ['home', ...d.pages.map(p => p.id)] }
  const label = (x: ShopBlock) => ('text' in x && x.text) || ('title' in x && x.title) || ''
  const nameOf = (x: ShopBlock) => [t(NAME[x.type]), label(x).slice(0, 40)].filter(Boolean).join(': ')

  const open = (id: string, section: number | null = null) => { setAt(id); setSel(section); setPanel(section === null && id === 'home' ? 'look' : 'part') }
  const choose = (i: number | null, focus = false) => { setSel(i); setPanel(i === null && here === 'home' ? 'look' : 'part'); toForm.current = focus; if (narrow()) setTab('set') }
  const shift = (from: number, to: number) => {
    if (from === to || to < 0 || to >= blocks.length) return
    const held = document.activeElement as HTMLElement | null
    setBlocks(moved(blocks, from, to))
    if (sel !== null) setSel(sel === from ? to : from < sel && to >= sel ? sel - 1 : from > sel && to <= sel ? sel + 1 : sel)
    setSaid(t(F.moved).replace('{0}', String(to + 1)).replace('{1}', String(blocks.length)))
    requestAnimationFrame(() => held?.focus())
  }
  const insert = (type: ShopBlock['type']) => { const i = sel === null ? blocks.length : sel + 1; setBlocks(spliced(blocks, i, 0, fresh(type, meta.contact))); choose(i, true) }
  const remove = (i: number) => { setBlocks(spliced(blocks, i, 1)); setSel(null); setPanel(here === 'home' ? 'look' : 'part') }
  const more = meta.most_pages === null || 1 + d.pages.length < meta.most_pages
  const addPage = () => {
    const p: SitePage = { id: newId(d.pages), name: t(W.newPage), address: pageAddress('page', d.pages.map(x => x.address)), place: 'menu', description: '', blocks: [] }
    edit({ pages: [...d.pages, p] }); setAt(p.id); choose(null, true); setPanel('part')
  }
  const take = (site: { blocks: unknown[]; pages?: unknown[] }) => {
    edit({ blocks: inLanguage(site.blocks, w => t(w)) as ShopBlock[], ...(site.pages ? { pages: inLanguage(site.pages, w => t(w)) as SitePage[] } : {}) })
    setAt('home'); setSel(null)
  }
  const reload = (next: SiteState) => { entry.meta = { ...entry.meta, ...next }; redraw() }
  const publish = async () => {
    if (busy) return
    const bad = unfinishedSite(entry.h.now, has)
    if (bad) {
      setAt(bad.page); setSel(bad.section < 0 ? null : bad.section); setPanel(bad.why === 'contrast' ? 'look' : 'part'); if (narrow()) setTab('set')
      return toast.error(`${bad.page === 'home' ? t(S.front) : d.pages.find(p => p.id === bad.page)?.name || t(W.pages)}: ${t(GAP[bad.why])}`)
    }
    setBusy(true)
    try {
      if (!await entry.save.flush()) throw entry.save.error
      reload(await api<SiteState>('POST', '/website/publish'))
      setSharing(t(entry.meta.open ? W.pressed : W.pressedOff))
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }

  const { shown, Img } = drawn(meta, d, page, blocks)
  const dropOn = (i: number) => ({
    onDragOver: (e: DragEvent) => { if (drag.current !== undefined) { e.preventDefault(); setOver(i) } },
    onDrop: (e: DragEvent) => { e.preventDefault(); if (drag.current !== undefined) shift(drag.current, i); drag.current = undefined; setOver(undefined) },
  })
  const dragFrom = (i: number) => ({
    draggable: true, onDragStart: (e: DragEvent) => { drag.current = i; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(i)); const part = (e.target as Element).closest('.shop-pick'); if (part) e.dataTransfer.setDragImage(part, 20, 20) },
    onDragEnd: () => { drag.current = undefined; setOver(undefined) },
  })
  const arrows = (i: number, alt: boolean) => (e: React.KeyboardEvent) => { const step = e.altKey === alt ? (e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0) : 0; if (step) { e.preventDefault(); shift(i, i + step) } }

  const status = state === 'failed' ? t(F.failed).replace('{0}', msg(entry.save.error))
    : [t(!meta.published ? F.notPublished : meta.changed || state !== 'saved' ? F.changed : F.published), ...(meta.published && !meta.open ? [t(W.closed)] : []), state === 'saved' ? t(F.savedIn).replace('{0}', org) : t(F[state])].join(' · ')
  const ready = [...(more && !d.pages.length ? meta.websites : []), ...meta.templates]
  const starters = <div className="grid gap-2">{ready.map(k => <button key={k.id} type="button" className="btn justify-start text-left" onClick={() => take(k)}>{pick(k.name)}</button>)}{(all.length > 0) && <p className="text-sm text-muted">{t(W.startNote)}</p>}</div>

  return (
    <div className="b-editor">
      <Top start={<><a className="btn gap-1" href="#/start" aria-label={t(W.all)}><Icon name="back" className="size-4" /><span className="b-wide">{t(W.all)}</span></a>
        <div className="b-name"><h1 tabIndex={-1} className="truncate text-md font-semibold">{t(F.website)}: {meta.business}</h1><p role="status" className={`truncate text-sm ${state === 'failed' ? 'b-bad' : 'text-muted'}`} title={status}>{status}</p></div></>}>
        {state === 'failed' && <button type="button" className="btn" onClick={() => void entry.save.flush()}>{t(F.retry)}</button>}
        <div className="b-actions">
          <Steps back={entry.h.past.length ? () => put(undo(entry.h)) : undefined} on={entry.h.future.length ? () => put(redo(entry.h)) : undefined} />
          <button type="button" className="btn" onClick={() => setSharing(' ')}>{t(F.share)}</button>
          <button type="button" className="tool-quote b-publish" aria-disabled={busy || undefined} onClick={() => void publish()}>{t(busy ? F.publishing : F.publish)}</button>
        </div>
      </Top>
      {meta.own_site && <p role="note" className="s-note">{t(W.own)} <a className="link" href="/#/online-shop">{t(W.ownGo)}</a></p>}
      <div className="b-tabs" role="group" aria-label={t(W.name)}>{([['list', W.pages], ['set', W.edit], ['view', F.preview]] as const).map(([p, name]) => <button key={p} type="button" aria-pressed={tab === p} onClick={() => setTab(p)}>{t(name)}</button>)}</div>
      <main id="main" className="b-cols">
        <section className="card b-pane" data-shown={tab === 'list'} aria-label={t(W.pages)}>
          <h2 className="b-h">{t(W.pages)}</h2>
          <ul className="grid gap-1">{[{ id: 'home', name: t(S.front), place: 'menu' as const }, ...d.pages].map(p =>
            <li key={p.id}><button type="button" className="b-item" aria-current={here === p.id || undefined} onClick={() => open(p.id)}><span className="truncate">{p.name || t(W.newPage)}</span></button></li>)}</ul>
          {d.pages.length < MOST_PAGES - 1 && <button type="button" className="btn gap-2" disabled={!more} onClick={addPage}><Icon name="plus" className="size-4" />{t(W.addPage)}</button>}
          {!more && meta.most_pages === 1 && <p className="text-sm text-muted">{t(W.free)} <a className="link" href="/#/pricing">{t(F.plans)}</a></p>}
          <h2 className="b-h mt-4">{t(W.sections)}</h2>
          <Adder label={t(W.add)} open={!blocks.length && here !== 'home'}>{ORDER.filter(k => k !== 'banner' || (has.banner && d.look.header !== 'cover')).map(k =>
            <button key={k} type="button" disabled={blocks.length >= MOST_SECTIONS || (ONCE.includes(k) && blocks.some(y => y.type === k))} onClick={() => insert(k)}><Icon name={ICON[k]} className="size-4 shrink-0" />{t(NAME[k])}</button>)}</Adder>
          {here === 'home' && <button type="button" className="b-item" aria-current={(sel === null && panel === 'look') || undefined} onClick={() => choose(null)}>{t(W.top)}</button>}
          {!blocks.length && <><p className="text-sm text-muted">{t(here === 'home' ? S.empty : W.empty)}</p>{here === 'home' && <><h3 className="b-h">{t(W.start)}</h3>{starters}</>}</>}
          <ol className="b-questions">{blocks.map((k, i) => {
            const gap = missing(k, all, has)
            return (
              <li key={i} data-over={over === i || undefined} {...dropOn(i)} {...dragFrom(i)}>
                <button type="button" className="b-item" aria-current={sel === i || undefined} onClick={() => choose(i)} onKeyDown={arrows(i, true)}>
                  <span className="flex items-center gap-1.5 text-xs text-muted"><Icon name={ICON[k.type]} className="size-3.5" />{t(NAME[k.type])}</span>{gap ? <span className="truncate text-warn">{t(GAP[gap])}</span> : label(k) && <span className="truncate">{label(k)}</span>}</button>
                <button type="button" className="b-move" aria-label={t(F.up).replace('{0}', nameOf(k))} aria-disabled={!i || undefined} onClick={() => shift(i, i - 1)}><Icon name="down" className="size-4 rotate-180" /></button>
                <button type="button" className="b-move" aria-label={t(F.down).replace('{0}', nameOf(k))} aria-disabled={i === blocks.length - 1 || undefined} onClick={() => shift(i, i + 1)}><Icon name="down" className="size-4" /></button>
              </li>
            )
          })}</ol>
          <p className="sr-only" role="status">{said}</p>
          {here === 'home' && blocks.length > 0 && <details><summary className="min-h-11 cursor-pointer py-2 text-sm font-semibold">{t(W.start)}</summary>{starters}</details>}
        </section>
        <Stage wide={wide} setWide={setWide} shown={tab === 'view'} at={sel} page={here}>
          <ShopView key={here} d={shown} Img={Img} edit={{
            selected: sel, select: i => choose(i !== null && blocks[i] ? i : null), go: id => open(id), form: id => t(W.form).replace('{0}', meta.forms.find(f => f.id === id)?.title || '...'),
            wrap: i => ({ ...dropOn(i), ...(over === i ? { 'data-over': true } : {}) } as object),
            corner: i => blocks[i] && <div className="s-corner">
              <button type="button" className="b-tool b-grip" aria-label={t(W.drag).replace('{0}', nameOf(blocks[i]))} title={t(W.hint)} {...dragFrom(i)} onKeyDown={arrows(i, false)}><Icon name="grip" className="size-4" /></button>
              <button type="button" className="b-tool" aria-label={`${t(W.edit)}: ${nameOf(blocks[i])}`} onClick={() => choose(i, true)}><Icon name="pencil" className="size-4" /></button>
              <button type="button" className="b-tool" aria-label={`${t(S.remove)}: ${nameOf(blocks[i])}`} onClick={() => remove(i)}><Icon name="close" className="size-4" /></button></div>,
          }} />
        </Stage>
        <section id="s-part" className="card b-pane b-set" data-shown={tab === 'set'} aria-label={t(W.edit)}>
          <div className="seg b-panels" role="group" aria-label={t(W.edit)}>{([['part', W.edit], ['look', W.look], ['versions', W.versions]] as const).map(([p, name]) => <button key={p} type="button" className={`seg-btn ${panel === p ? 'on' : ''}`} aria-pressed={panel === p} onClick={() => setPanel(p)}>{t(name)}</button>)}</div>
          {panel === 'versions' ? <Versions<SiteDraft> path="/website" stamp={`${meta.updated_at}${meta.changed}`} flush={() => entry.save.flush()} take={draft => put(change(entry.h, draft))} name={n => n || t(S.front)} />
            : panel === 'look' ? <LookPane data={meta} d={d} change={edit} />
            : b && sel !== null ? <>
              <h2 className="b-h">{t(NAME[b.type])}</h2>
              {b.type === 'products' && !meta.products.length && <div className="grid justify-items-start gap-2 text-sm"><p>{t(S.noProducts)}</p><a className="btn" href="/#/catalog">{t(S.toProducts)}</a></div>}
              <BlockForm key={`${here}.${sel}`} b={b} data={meta} pages={d.pages.filter(p => p.id !== here)} set={(next, key) => setBlocks(blocks.map((y, i) => i === sel ? next : y), key && `${sel}.${key}`)} />
              <div className="flex flex-wrap gap-2 border-t border-hairline pt-3">
                {!ONCE.includes(b.type) && <button type="button" className="btn" disabled={blocks.length >= MOST_SECTIONS} onClick={() => { setBlocks(spliced(blocks, sel + 1, 0, structuredClone(b))); setSel(sel + 1) }}>{t(S.copy)}</button>}
                <button type="button" className="btn btn-danger" onClick={() => remove(sel)}>{t(S.remove)}</button></div>
            </> : <PageSettings key={here} d={d} page={page} edit={edit} editPage={editPage} address={meta.address}
              move={step => { const i = d.pages.findIndex(p => p.id === here), to = i + step; if (to >= 0 && to < d.pages.length) edit({ pages: moved(d.pages, i, to) }) }}
              remove={() => { edit({ pages: d.pages.filter(p => p.id !== here) }); open('home') }} />}
        </section>
      </main>
      {sharing && <Share entry={entry} note={sharing.trim()} reload={reload} reach={canReach(meta.web_form, all)} onClose={() => setSharing('')} />}
    </div>
  )
}

/** The page at a phone's or a computer's real width, made smaller to fit. */
function Stage({ wide, setWide, shown, at, page, children }: { wide: boolean; setWide: (v: boolean) => void; shown: boolean; at: number | null; page: string; children: React.ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  const [room, setRoom] = useState(800)
  useEffect(() => { const o = new ResizeObserver(([e]) => { if (e.contentRect.width) setRoom(e.contentRect.width) }); if (box.current) o.observe(box.current); return () => o.disconnect() }, [])
  useEffect(() => { box.current?.scrollTo(0, 0) }, [page])
  useEffect(() => {  // what is being edited comes into sight
    const frame = box.current, part = at === null ? null : frame?.querySelector(`[data-block="${at}"]`)
    if (!frame || !part) return
    const [f, p] = [frame.getBoundingClientRect(), part.getBoundingClientRect()]
    if (p.top < f.top || p.top > f.bottom - 80) frame.scrollTop += p.top - f.top - 60
  }, [at, wide, shown])
  const width = wide ? 1120 : 390
  return (
    <section className="b-view" data-shown={shown} aria-label={t(F.preview)}>
      <div className="flex flex-wrap items-center justify-center gap-3">
        <div className="seg" role="group" aria-label={t(F.preview)}>{([[false, F.phone, 'phone'], [true, F.computer, 'monitor']] as const).map(([v, text, icon]) =>
          <button key={String(v)} type="button" className={`seg-btn inline-flex items-center gap-2 ${wide === v ? 'on' : ''}`} aria-pressed={wide === v} onClick={() => setWide(v)}><Icon name={icon} className="size-4" />{t(text)}</button>)}</div>
        <p className="b-hint">{t(W.hint)}</p>
      </div>
      <div ref={box} className="b-stage s-stage"><div style={{ width, margin: '0 auto', zoom: Math.min(1, room / width) }}>{children}</div></div>
    </section>
  )
}

function PageSettings({ d, page, edit, editPage, move, remove, address }: { d: SiteDraft; page?: SitePage; edit: (part: Partial<SiteDraft>, key?: string) => void; editPage: (id: string, part: Partial<SitePage>, key?: string) => void; move: (step: number) => void; remove: () => void; address: string | null }) {
  const others = d.pages.filter(p => p !== page).map(p => p.address)
  const own = useRef(page?.address !== pageAddress(page?.name ?? '', others))  // an address the owner typed is left alone; until then it follows the name
  const [typed, setTyped] = useState(page?.address ?? '')
  if (!page) return <>
    <h2 className="b-h">{t(S.front)}</h2>
    <Field label={t(W.says)} note={t(W.saysNote)}><textarea className="input py-2" rows={3} maxLength={200} value={d.description} onChange={e => edit({ description: e.target.value }, 'description')} /></Field>
    <Field label={t(W.footer)} note={t(W.footerEg)}><textarea className="input py-2" rows={3} maxLength={300} value={d.footer} onChange={e => edit({ footer: e.target.value }, 'footer')} /></Field>
  </>
  const fresh = page.name === t(W.newPage)
  return <>
    <h2 className="b-h">{t(W.settings)}</h2>
    <Field label={t(W.title)}><input className="input" maxLength={60} value={page.name} onFocus={e => { if (fresh) e.target.select() }}
      onChange={e => { const name = e.target.value, next = own.current && !fresh ? page.address : pageAddress(name, others); own.current &&= !fresh; setTyped(next); editPage(page.id, { name, address: next }, 'name') }} /></Field>
    <Field label={t(W.address)} note={`${address ?? '.../'}${page.address}`}><input className="input" maxLength={40} value={typed} autoCapitalize="none" spellCheck={false} aria-invalid={typed !== page.address || undefined}
      onChange={e => { const v = e.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-/, ''); own.current = true; setTyped(v); if (addressOk(v) && !others.includes(v)) editPage(page.id, { address: v }, 'address') }} /></Field>
    {typed !== page.address && <p role="alert" className="text-sm text-warn">{t(others.includes(typed) ? W.takenAddress : GAP.address)}</p>}
    <Field label={t(W.place)}><select className="input" value={page.place} onChange={e => editPage(page.id, { place: e.target.value as SitePage['place'] })}>{(['menu', 'foot', 'none'] as const).map(k => <option key={k} value={k}>{t(W[k])}</option>)}</select></Field>
    <Field label={t(W.says)} note={t(W.saysNote)}><textarea className="input py-2" rows={3} maxLength={200} value={page.description} onChange={e => editPage(page.id, { description: e.target.value }, 'description')} /></Field>
    <div className="flex flex-wrap gap-2 border-t border-hairline pt-3">
      <button type="button" className="btn" disabled={d.pages[0] === page} onClick={() => move(-1)}>{t(W.upPage)}</button><button type="button" className="btn" disabled={d.pages.at(-1) === page} onClick={() => move(1)}>{t(W.downPage)}</button>
      <button type="button" className="btn btn-danger" onClick={remove}>{t(W.delPage)}</button></div>
  </>
}

function Share({ entry, note, reload, reach, onClose }: { entry: Entry; note: string; reload: (s: SiteState) => void; reach: boolean; onClose: () => void }) {
  const [said, setSaid] = useState(note)
  const [busy, setBusy] = useState(false)
  const m = entry.meta
  const [slug, setSlug] = useState(m.slug ?? '')
  const address = whole(m.address), preview = whole(m.preview)
  const qr = m.qr && 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(m.qr)
  const copy = (text: string) => void Promise.resolve().then(() => navigator.clipboard.writeText(text)).then(() => setSaid(t(F.copied)), () => setSaid(t(F.copyFail).replace('{0}', text)))
  const run = async (f: () => Promise<SiteState>) => { setBusy(true); setSaid(''); try { reload(await f()) } catch (e) { setSaid(msg(e)) } finally { setBusy(false) } }
  const turn = (enabled: boolean) => run(async () => { await api('PUT', '/settings/shop', { enabled }); return api<SiteState>('GET', '/website') })
  const Switch = ({ on, set, children }: { on: boolean; set: (v: boolean) => void; children: string }) => <label className="flex min-h-11 items-center gap-2 font-semibold"><input type="checkbox" role="switch" className="size-5 accent-(--accent)" checked={on} disabled={busy} onChange={e => set(e.target.checked)} />{children}</label>
  return (
    <dialog ref={k => { if (k && !k.open) k.showModal() }} className="b-dialog" aria-labelledby="ss-h" onClose={onClose}>
      <h2 id="ss-h" className="text-lg font-semibold">{t(F.share)}</h2>
      <p role="status" className="min-h-5 break-words text-sm">{said}</p>
      <Switch on={m.open} set={v => void turn(v)}>{t(W.canOpen)}</Switch>
      {!m.open && <p className="text-sm text-muted">{t(W.offNote)}</p>}
      {m.open && !m.published && <p className="text-sm text-muted">{t(W.first)}</p>}
      {m.open && !reach && <p className="text-sm text-warn">{t(S.unreach)}</p>}
      {address && <>
        <Field label={t(F.address)}><input className="input" readOnly value={address} onFocus={e => e.target.select()} /></Field>
        <div className="flex flex-wrap gap-2"><button type="button" className="btn" onClick={() => copy(address)}>{t(F.copy)}</button><a className="btn" href={address} target="_blank" rel="noreferrer">{t(S.open)}</a>
          <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(`${m.business}\n${address}`)}`} target="_blank" rel="noreferrer">{t(F.whatsapp)}</a></div>
        {qr && <><img src={qr} alt={t(F.qr)} width={160} height={160} className="bg-white" /><div><a className="link" href={qr} download="website-qr.svg">{t(F.qrGet)}</a></div></>}</>}
      <form className="grid gap-2 border-t border-line pt-3" onSubmit={e => { e.preventDefault(); if (!busy && slugOk(slug)) void run(async () => { const s = await api<SiteState>('PUT', '/website/address', { slug: slug || null }); entry.meta = { ...entry.meta, slug: slug || null }; return s }) }}>
        <Field label={t(S.slug)} note={t(S.slugNote)}><input className="input" value={slug} aria-invalid={!slugOk(slug) || undefined} autoCapitalize="none" spellCheck={false} onChange={e => setSlug(cleanSlug(e.target.value))} /></Field>
        {m.slug && slug !== m.slug && <p className="text-sm text-warn">{t(S.slugChange)}</p>}
        <div><button className="btn" disabled={busy || !slugOk(slug) || slug === (m.slug ?? '')}>{t(W.nameNow)}</button></div>
      </form>
      <div className="grid gap-2 border-t border-line pt-3">
        <Switch on={!!m.preview} set={on => void run(async () => { await entry.save.flush(); return api<SiteState>('POST', '/website/preview', { on }) })}>{t(W.showDraft)}</Switch>
        <p className="text-sm text-muted">{t(W.draftNote)}{m.preview && !m.changed ? ` ${t(W.noDraft)}` : ''}</p>
        {m.preview && <><input className="input" readOnly aria-label={t(W.showDraft)} value={preview!} onFocus={e => e.target.select()} /><div><button type="button" className="btn" onClick={() => copy(preview!)}>{t(F.copy)}</button></div></>}
      </div>
      <form method="dialog" className="flex justify-end"><button className="btn btn-primary">{t(F.close)}</button></form>
    </dialog>
  )
}
