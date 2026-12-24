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
]
export const SOURCES: [string, Text][] = [
  ['quotes', x('Quotes I sent', 'Sebut harga yang saya hantar', '我发出的报价单', 'நான் அனுப்பிய மேற்கோள்கள்')],
  ['contacts', x('Address book', 'Buku alamat', '通讯录', 'முகவரிப் புத்தகம்')],
  ['catalog', x('Catalog', 'Katalog', '产品目录', 'பொருள் பட்டியல்')],
  ['costs', x('What I pay (costs)', 'Apa yang saya bayar (kos)', '我的进货成本', 'நான் செலுத்துவது (செலவு)')],
  ['supplier_docs', x('Supplier quotes and prices', 'Sebut harga dan harga pembekal', '供应商报价单和价格', 'வழங்குநர் மேற்கோள்களும் விலைகளும்')],
]
const S = {
  tools: x('What it can do', 'Apa yang boleh dilakukannya', '它可以做什么', 'அது என்ன செய்யலாம்'),
  src: x('Records it can search', 'Rekod yang boleh dicarinya', '它可以搜索的记录', 'அது தேடக்கூடிய பதிவுகள்'),
  days: x('Stops by itself after', 'Berhenti sendiri selepas', '自动停止时间', 'தானாக நிற்கும் காலம்'),
  keep: x('Leave as it is', 'Kekalkan', '保持不变', 'இப்படியே விடு'), never: x('Until I stop it', 'Sehingga saya hentikan', '直到我停止它', 'நான் நிறுத்தும் வரை'),
  n: x('{0} days', '{0} hari', '{0} 天', '{0} நாட்கள்'),
  note: x('Your own instructions (optional)', 'Arahan anda sendiri (pilihan)', '您自己的说明（可选）', 'உங்கள் சொந்த அறிவுறுத்தல்கள் (விருப்பம்)'),
  noteH: x('The tool reads this each time it starts. For example: Answer in Malay. Always say how long delivery takes.', 'Alat membaca ini setiap kali ia bermula. Contohnya: Jawab dalam Bahasa Melayu. Sentiasa nyatakan tempoh penghantaran.', '工具每次启动时都会读取。例如：用中文回答。始终说明送货需要多久。', 'கருவி ஒவ்வொரு முறை தொடங்கும்போதும் இதைப் படிக்கும். எ.கா: தமிழில் பதிலளி. விநியோக காலத்தை எப்போதும் சொல்.'),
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
