import { t, useLang } from './i18n'
import type { Text } from './i18n'

// What an AI tool may do in one business: asked when it is connected (AiConnect.tsx) and changed later (AiTools.tsx). The names are those of
// src/api/ai_connect.py (TOOLS) and src/rag.py (SOURCES).
export interface Limits { tools: string[]; sources: string[]; days: number; note: string }
export const FRESH: Limits = { tools: ['search', 'list_products', 'price_items'], sources: ['quotes', 'contacts', 'catalog'], days: 90, note: '' }

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
export const TOOLS: [string, Text][] = [
  ['search', x('Search my records', 'Cari dalam rekod saya', '搜索我的记录', 'என் பதிவுகளில் தேடு')],
  ['list_products', x('See which products can be priced', 'Lihat produk yang boleh dinilai harganya', '查看可计价的产品', 'விலை கணக்கிடக்கூடிய பொருட்களைப் பார்')],
  ['price_items', x('Work out selling prices with my price rules', 'Kira harga jualan dengan peraturan harga saya', '用我的定价规则计算售价', 'என் விலை விதிகளைக் கொண்டு விற்பனை விலையைக் கணக்கிடு')],
  ['list_orders', x('See my orders and what is still to pay, without customer names', 'Lihat pesanan saya dan baki belum dibayar, tanpa nama pelanggan', '查看我的订单和未付余额，不含客户姓名', 'என் ஆர்டர்களையும் மீதிக் கட்டணத்தையும் பார்க்க, வாடிக்கையாளர் பெயர்கள் இல்லாமல்')],
  ['document_templates', x('Suggest a new look for my invoices and other papers', 'Cadangkan rupa baharu untuk invois dan dokumen lain saya', '为我的发票和其他单据建议新样式', 'என் இன்வாய்ஸ் மற்றும் பிற ஆவணங்களுக்குப் புதிய தோற்றத்தைப் பரிந்துரை')],
  ['forms', x('Read my forms and write drafts of forms', 'Baca borang saya dan tulis draf borang', '查看我的表单并撰写表单草稿', 'என் படிவங்களைப் படித்து, படிவ வரைவுகளை எழுது')],
  ['form_answers', x('Read what customers answered in my forms, without their names and contacts', 'Baca jawapan pelanggan dalam borang saya, tanpa nama dan butiran hubungan', '查看顾客在我的表单中的回复，不含姓名和联系方式', 'என் படிவங்களில் வாடிக்கையாளர்களின் பதில்களைப் படி, பெயர் மற்றும் தொடர்பு விவரம் இல்லாமல்')],
  ['website', x('Read my website and write drafts of it', 'Baca laman web saya dan tulis drafnya', '查看我的网站并撰写草稿', 'என் இணையதளத்தைப் படித்து, அதன் வரைவுகளை எழுது')],
  ['website_publish', x('Publish my website, and share it or stop sharing it', 'Terbitkan laman web saya, dan kongsi atau berhenti berkongsi', '发布我的网站，并分享或停止分享', 'என் இணையதளத்தை வெளியிடு, பகிர் அல்லது பகிர்வதை நிறுத்து')],
]
// What a key for the business's own programs may read besides prices (src/api/read_api.py).
export const READS: [string, Text][] = [
  ['orders', x('Orders, with what is still to pay', 'Pesanan, dengan baki yang belum dibayar', '订单及未付余额', 'ஆர்டர்கள், மீதிக் கட்டணத்துடன்')],
  ['papers', x('Invoices, delivery orders, receipts and other papers', 'Invois, pesanan penghantaran, resit dan dokumen lain', '发票、送货单、收据和其他单据', 'இன்வாய்ஸ், டெலிவரி ஆணை, ரசீது மற்றும் பிற ஆவணங்கள்')],
  ['customers', x('Customers, with phone and address', 'Pelanggan, dengan telefon dan alamat', '客户及电话和地址', 'வாடிக்கையாளர்கள், தொலைபேசி மற்றும் முகவரியுடன்')],
  ['form_answers', x('Answers to my forms, with names and contacts', 'Jawapan borang saya, dengan nama dan butiran hubungan', '我的表单回复，含姓名和联系方式', 'என் படிவங்களின் பதில்கள், பெயர் மற்றும் தொடர்பு விவரத்துடன்')],
]
export const SOURCES: [string, Text][] = [
  ['quotes', x('Quotes I sent', 'Sebut harga yang saya hantar', '我发出的报价单', 'நான் அனுப்பிய மேற்கோள்கள்')],
  ['contacts', x('Address book', 'Buku alamat', '通讯录', 'முகவரிப் புத்தகம்')],
  ['catalog', x('Catalog', 'Katalog', '产品目录', 'பொருள் பட்டியல்')],
  ['costs', x('What I pay (costs)', 'Apa yang saya bayar (kos)', '我的进货成本', 'நான் செலுத்துவது (செலவு)')],
  ['supplier_docs', x('Supplier quotes and prices', 'Sebut harga dan harga pembekal', '供应商报价单和价格', 'வழங்குநர் மேற்கோள்களும் விலைகளும்')],
]
const S = {
  reads: x('Besides prices, it may read', 'Selain harga, ia boleh membaca', '除价格外，还可以读取', 'விலைகள் தவிர, இது படிக்கலாம்'),
  readsH: x('Tick only what the program needs. It can never change anything, and never sees costs or margins.', 'Tandakan hanya yang diperlukan oleh program itu. Ia tidak boleh mengubah apa-apa dan tidak pernah nampak kos atau margin.', '只勾选程序需要的内容。它不能更改任何内容，也看不到成本或利润。', 'நிரலுக்குத் தேவையானதை மட்டும் குறிக்கவும். இது எதையும் மாற்றாது; செலவு அல்லது லாபத்தை ஒருபோதும் பார்க்காது.'),
  tools: x('What it can do', 'Apa yang boleh dilakukannya', '它可以做什么', 'அது என்ன செய்யலாம்'),
  src: x('Records it can search', 'Rekod yang boleh dicarinya', '它可以搜索的记录', 'அது தேடக்கூடிய பதிவுகள்'),
  days: x('Stops by itself after', 'Berhenti sendiri selepas', '自动停止时间', 'தானாக நிற்கும் காலம்'),
  keep: x('Leave as it is', 'Kekalkan', '保持不变', 'இப்படியே விடு'), never: x('Until I stop it', 'Sehingga saya hentikan', '直到我停止它', 'நான் நிறுத்தும் வரை'),
  n: x('{0} days', '{0} hari', '{0} 天', '{0} நாட்கள்'),
  note: x('Your own instructions (optional)', 'Arahan anda sendiri (pilihan)', '您自己的说明（可选）', 'உங்கள் சொந்த அறிவுறுத்தல்கள் (விருப்பம்)'),
  noteH: x('The tool reads this each time it starts. For example: Answer in Malay. Always say how long delivery takes.', 'Alat membaca ini setiap kali ia bermula. Contohnya: Jawab dalam Bahasa Melayu. Sentiasa nyatakan tempoh penghantaran.', '工具每次启动时都会读取。例如：用中文回答。始终说明送货需要多久。', 'கருவி ஒவ்வொரு முறை தொடங்கும்போதும் இதைப் படிக்கும். எ.கா: தமிழில் பதிலளி. விநியோக காலத்தை எப்போதும் சொல்.'),
}

export function ReadsFields({ v, set }: { v: string[]; set: (r: string[]) => void }) {
  useLang()
  return (
    <div role="group" aria-label={t(S.reads)} className="mb-3"><p className="text-sm font-semibold">{t(S.reads)}</p>
      {READS.map(([id, l]) => <label key={id} className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" className="size-5 shrink-0" checked={v.includes(id)} onChange={e => set(e.target.checked ? [...v, id] : v.filter(k => k !== id))} />{t(l)}</label>)}
      <p className="text-sm text-muted">{t(S.readsH)}</p></div>)
}

/** days -1 = leave the end date as it is (only offered when changing). */
export function LimitsFields({ v, set, changing }: { v: Limits; set: (l: Limits) => void; changing?: boolean }) {
  useLang()
  const box = (key: 'tools' | 'sources', id: string, label: Text) => (
    <label key={id} className="flex min-h-11 items-center gap-2 text-sm">
      <input type="checkbox" className="size-5 shrink-0" checked={v[key].includes(id)} onChange={e => set({ ...v, [key]: e.target.checked ? [...v[key], id] : v[key].filter(k => k !== id) })} />{t(label)}</label>)
  return (
    <div className="grid gap-4">
      <div role="group" aria-label={t(S.tools)}><p className="text-sm font-semibold">{t(S.tools)}</p>{TOOLS.map(([id, l]) => box('tools', id, l))}</div>
      {v.tools.includes('search') && <div role="group" aria-label={t(S.src)}><p className="text-sm font-semibold">{t(S.src)}</p><div className="grid sm:grid-cols-2">{SOURCES.map(([id, l]) => box('sources', id, l))}</div></div>}
      <EndsAfter days={v.days} set={days => set({ ...v, days })} changing={changing} />
      <label className="grid gap-1 text-sm font-semibold">{t(S.note)}
        <textarea className="input min-h-20 font-normal" maxLength={500} value={v.note} onChange={e => set({ ...v, note: e.target.value })} />
        <span className="font-normal text-muted">{t(S.noteH)}</span></label>
    </div>)
}

export function EndsAfter({ days, set, changing }: { days: number; set: (d: number) => void; changing?: boolean }) {
  return (
    <label className="grid max-w-xs gap-1 text-sm font-semibold">{t(S.days)}
      <select className="input font-normal" value={days} onChange={e => set(Number(e.target.value))}>
        {changing && <option value={-1}>{t(S.keep)}</option>}
        {[30, 90, 365].map(d => <option key={d} value={d}>{t(S.n).replace('{0}', String(d))}</option>)}
        <option value={0}>{t(S.never)}</option>
      </select></label>)
}

/** How the last step goes, in the AI tools page and the developer pages. */
export const CODEX = x('Your browser opens here: sign in and press Allow. To sign in again later, run codex mcp login laris.', 'Pelayar anda dibuka di sini: log masuk dan tekan Benarkan. Untuk log masuk semula nanti, jalankan codex mcp login laris.', '浏览器会打开此处：登录并点击“允许”。以后要重新登录，请运行 codex mcp login laris。', 'உங்கள் உலாவி இங்கே திறக்கும்: உள்நுழைந்து, அனுமதி என்பதை அழுத்தவும். பின்னர் மீண்டும் உள்நுழைய codex mcp login laris ஐ இயக்கவும்.')
export const CLAW = x('Your browser opens here: sign in and press Allow. Everybody who can message this OpenClaw then uses your sign-in, so connect only one that answers you alone.', 'Pelayar anda dibuka di sini: log masuk dan tekan Benarkan. Semua orang yang boleh menghantar mesej kepada OpenClaw ini akan menggunakan log masuk anda, jadi sambungkan hanya yang menjawab anda seorang.', '浏览器会打开此处：登录并点击“允许”。之后，所有能给这个 OpenClaw 发消息的人都会使用您的登录，因此请只连接仅回复您本人的 OpenClaw。', 'உங்கள் உலாவி இங்கே திறக்கும்: உள்நுழைந்து, அனுமதி என்பதை அழுத்தவும். இந்த OpenClaw க்குச் செய்தி அனுப்பக்கூடிய அனைவரும் உங்கள் உள்நுழைவைப் பயன்படுத்துவர்; எனவே உங்களுக்கு மட்டும் பதிலளிப்பதை மட்டுமே இணைக்கவும்.')
/** The commands that connect one, for the address of this server. */
export const codexAdd = (url: string) => `codex mcp add laris --url ${url}`
export const clawAdd = (url: string) => `openclaw mcp add laris --url ${url} --transport streamable-http --auth oauth\nopenclaw mcp login laris`
