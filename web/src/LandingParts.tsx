import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, RefObject } from 'react'
import { Icon } from './icons'
import type { IconName } from './icons'
import { t } from './i18n'
import type { Text } from './i18n'
import { Glyph, PATH } from './TradeOrbit'
import type { Lane } from './TradeOrbit'
import { PRICE } from './Pricing'
import './landing.css'

// The animated parts of the public homepage: the ticker, the trade loop and the plans teaser. Everything is illustration with made-up numbers.
// Under prefers-reduced-motion nothing moves and the finished picture shows.
const reducedNow = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches

function useInView(ref: RefObject<Element | null>) {
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') { setSeen(true); return }
    const o = new IntersectionObserver(([e]) => setSeen(e.isIntersecting), { threshold: 0.25 })
    o.observe(el)
    return () => o.disconnect()
  }, [ref])
  return seen
}


export const P = {
  nJourney: { en: 'Order journey', ms: 'Perjalanan pesanan', zh: '订单旅程', ta: 'ஆர்டர் பயணம்' } satisfies Text,
  nPricing: { en: 'Pricing', ms: 'Harga', zh: '价格', ta: 'விலை' } satisfies Text,
  walk: { en: 'See how an order flows', ms: 'Lihat bagaimana pesanan mengalir', zh: '看订单如何流转', ta: 'ஆர்டர் எப்படிச் செல்கிறது என்று பார்' } satisfies Text,
}

// A slow ribbon of things LARIS does all day, drifting past. Decorative: the same facts are in the sections below.
const TK = [
  { icon: 'check', t: { en: 'Quote approved · RM 1,260', ms: 'Sebut harga diluluskan · RM 1,260', zh: '报价已批准 · RM 1,260', ta: 'மேற்கோள் ஒப்புதல் பெற்றது · RM 1,260' } },
  { icon: 'revenue', t: { en: 'Deposit recorded · RM 630', ms: 'Deposit direkodkan · RM 630', zh: '已记录订金 · RM 630', ta: 'முன்பணம் பதிவானது · RM 630' } },
  { icon: 'jobs', t: { en: 'Delivery signed on a phone', ms: 'Penghantaran ditandatangani pada telefon', zh: '送货单已在手机签收', ta: 'டெலிவரி தொலைபேசியில் கையொப்பமிடப்பட்டது' } },
  { icon: 'tracker', t: { en: 'Invoice issued · deposit already taken off', ms: 'Invois dikeluarkan · deposit sudah ditolak', zh: '发票已开出 · 订金已扣除', ta: 'இன்வாய்ஸ் வழங்கப்பட்டது · முன்பணம் ஏற்கெனவே கழிக்கப்பட்டது' } },
  { icon: 'inbox', t: { en: 'Receipt made for a payment', ms: 'Resit dibuat untuk satu bayaran', zh: '已为一笔付款生成收据', ta: 'கட்டணத்திற்கு ரசீது உருவாக்கப்பட்டது' } },
  { icon: 'warn', t: { en: 'Margin below your floor: held for you', ms: 'Margin di bawah lantai anda: ditahan untuk anda', zh: '利润率低于底线：留待您处理', ta: 'லாபம் குறைந்தபட்சத்தை விடக் குறைவு: உங்களுக்காக நிறுத்தப்பட்டது' } },
  { icon: 'alerts', t: { en: 'Supplier price changed: quote flagged', ms: 'Harga pembekal berubah: sebut harga ditandakan', zh: '供应商涨价：相关报价已标出', ta: 'சப்ளையர் விலை மாறியது: மேற்கோள் குறிக்கப்பட்டது' } },
  { icon: 'ask', t: { en: 'Goods received: filament 4 kg', ms: 'Barang diterima: filamen 4 kg', zh: '已收货：耗材 4 公斤', ta: 'பொருட்கள் வந்தன: ஃபிலமென்ட் 4 கிலோ' } },
] satisfies { icon: IconName; t: Text }[]
const TK2 = [  // the second row: different events, so the two rows never read as the same list
  { icon: 'inbox', t: { en: 'New enquiry on Telegram: 200 name cards', ms: 'Pertanyaan baharu di Telegram: 200 kad nama', zh: 'Telegram 新询价：200 张名片', ta: 'Telegram இல் புதிய விசாரணை: 200 பெயர் அட்டைகள்' } },
  { icon: 'revenue', t: { en: 'Quote sent in SGD · books kept in MYR', ms: 'Sebut harga dihantar dalam SGD · akaun dalam MYR', zh: '以新币报价 · 账目仍为马币', ta: 'மேற்கோள் SGD யில் அனுப்பப்பட்டது · கணக்கு MYR இல்' } },
  { icon: 'clock', t: { en: 'Follow-up due: quote opened, no reply', ms: 'Susulan perlu: sebut harga dibuka, tiada balasan', zh: '待跟进：报价已打开，未回复', ta: 'பின்தொடர வேண்டும்: மேற்கோள் திறக்கப்பட்டது, பதில் இல்லை' } },
  { icon: 'check', t: { en: 'SST worksheet ready to check', ms: 'Lembaran kerja SST sedia disemak', zh: 'SST 工作表已可核对', ta: 'SST பணித்தாள் சரிபார்க்கத் தயார்' } },
  { icon: 'pipeline', t: { en: 'Job moved to “Ready to deliver”', ms: 'Kerja dipindah ke “Sedia dihantar”', zh: '工单移至“待送货”', ta: 'வேலை “டெலிவரிக்குத் தயார்” க்கு நகர்த்தப்பட்டது' } },
  { icon: 'warn', t: { en: 'Stock low: acrylic 3 mm, 4 sheets left', ms: 'Stok rendah: akrilik 3 mm, tinggal 4 keping', zh: '库存偏低：3 毫米亚克力仅剩 4 张', ta: 'இருப்பு குறைவு: அக்ரிலிக் 3 மிமீ, 4 தாள்கள் மீதம்' } },
  { icon: 'quote', t: { en: 'Purchase order sent to supplier', ms: 'Pesanan belian dihantar kepada pembekal', zh: '采购订单已发给供应商', ta: 'கொள்முதல் ஆர்டர் சப்ளையருக்கு அனுப்பப்பட்டது' } },
  { icon: 'gauge', t: { en: 'Readiness score up: 72 to 81', ms: 'Skor kesediaan naik: 72 ke 81', zh: '准备度评分上升：72 到 81', ta: 'தயார்நிலை மதிப்பெண் உயர்ந்தது: 72 இலிருந்து 81' } },
] satisfies { icon: IconName; t: Text }[]
export function Ticker() {
  // Two rows drifting opposite ways; each pill "arrives" in turn (its dot flashes), like events landing in the app. Pauses on hover.
  const row = (k: string, list: { icon: IconName; t: Text }[]) => list.map((x, i) => (
    <li key={k + x.t.en} style={{ '--i': i } as CSSProperties} className="lp-pill flex shrink-0 items-center gap-2.5 rounded-full bg-white py-1.5 pl-1.5 pr-4 text-sm font-medium text-[#121417] shadow-[0_8px_20px_-12px_rgb(0_12_24/.6)]">
      <span className="grid size-7 place-items-center rounded-full bg-[#121417] text-white"><Icon name={x.icon} className="size-3.5" /></span>{t(x.t)}<span className="lp-pill-dot" />
    </li>))
  return (
    <div aria-hidden="true" className="lp-ticker grid gap-3 overflow-hidden py-4">
      <ul className="lp-marquee flex w-max gap-3 pl-3">{row('a', TK)}{row('b', TK)}</ul>
      <ul className="lp-marquee lp-marquee-rev flex w-max gap-3 pl-3">{row('c', TK2)}{row('d', TK2)}</ul>
    </div>
  )
}

// ---------------------------------------------------------------- customer, your business, supplier: one order told as a loop that never needs a button
// Eight beats, 2.6 s each. A document or a coin flies along a lane, the node it reaches pulses, and the three cards below keep the score.
const TS = {
  label: { en: 'One order travelling between your customer, your business and your supplier', ms: 'Satu pesanan bergerak antara pelanggan, perniagaan dan pembekal anda', zh: '一张订单在客户、您的企业与供应商之间流转', ta: 'உங்கள் வாடிக்கையாளர், உங்கள் வணிகம், உங்கள் சப்ளையர் இடையே பயணிக்கும் ஓர் ஆர்டர்' },
  customer: { en: 'Customer', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்' }, business: { en: 'Your business', ms: 'Perniagaan anda', zh: '您的企业', ta: 'உங்கள் வணிகம்' }, supplier: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' },
  buys: { en: 'buys from you', ms: 'beli daripada anda', zh: '向您购买', ta: 'உங்களிடம் வாங்குபவர்' }, you: { en: 'your workspace', ms: 'ruang kerja anda', zh: '您的工作区', ta: 'உங்கள் பணியிடம்' }, sells: { en: 'you buy from', ms: 'anda beli daripada', zh: '您向其采购', ta: 'நீங்கள் வாங்குவது' },
  quote: { en: 'Quote', ms: 'Sebut harga', zh: '报价', ta: 'மேற்கோள்' }, order: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' }, deposit: { en: 'Deposit', ms: 'Deposit', zh: '订金', ta: 'முன்பணம்' }, owed: { en: 'Still owed', ms: 'Masih terhutang', zh: '尚欠', ta: 'இன்னும் செலுத்த வேண்டியது' },
  loop: { en: 'Repeats on its own', ms: 'Berulang sendiri', zh: '自动循环', ta: 'தானாகவே மீண்டும் நடக்கும்' },
}
type Fly = { lane: Lane; code: string; coin?: boolean; to: 'customer' | 'business' | 'supplier' }
const FLY: Fly[] = [
  { lane: 'lu', code: 'ASK', to: 'business' }, { lane: 'ld', code: 'QT', to: 'customer' }, { lane: 'lu', code: 'SO', to: 'business' }, { lane: 'lu', code: 'RM', coin: true, to: 'business' },
  { lane: 'ru', code: 'PO', to: 'supplier' }, { lane: 'rd', code: 'GRN', to: 'business' }, { lane: 'ld', code: 'INV', to: 'customer' }, { lane: 'lu', code: 'RM', coin: true, to: 'business' },
]
const CAP: Text[] = [
  { en: 'A customer asks for a price', ms: 'Pelanggan minta harga', zh: '客户询价', ta: 'வாடிக்கையாளர் விலை கேட்கிறார்' }, { en: 'You send a quotation, priced by your rules', ms: 'Anda hantar sebut harga, harga ikut peraturan anda', zh: '您发出报价单，由规则定价', ta: 'உங்கள் விதிகளின்படி விலையிட்ட மேற்கோளை அனுப்புகிறீர்கள்' },
  { en: 'The customer accepts and orders', ms: 'Pelanggan terima dan buat pesanan', zh: '客户接受并下单', ta: 'வாடிக்கையாளர் ஏற்று ஆர்டர் செய்கிறார்' }, { en: '50% deposit arrives and is recorded', ms: 'Deposit 50% diterima dan direkodkan', zh: '收到 50% 订金并记录', ta: '50% முன்பணம் வந்து பதிவாகிறது' },
  { en: 'You order what you need from your supplier', ms: 'Anda pesan keperluan daripada pembekal', zh: '您向供应商下采购订单', ta: 'தேவையானதை உங்கள் சப்ளையரிடம் ஆர்டர் செய்கிறீர்கள்' }, { en: 'The goods arrive and are booked in', ms: 'Barang tiba dan direkodkan', zh: '货物到达并入库记录', ta: 'பொருட்கள் வந்து இருப்பில் பதிவாகின்றன' },
  { en: 'Delivered, signed for and invoiced', ms: 'Dihantar, ditandatangani dan diinvois', zh: '送达、签收并开票', ta: 'டெலிவரி, கையொப்பம், இன்வாய்ஸ்' }, { en: 'The balance is paid and a receipt is made', ms: 'Baki dibayar dan resit dibuat', zh: '余款付清，生成收据', ta: 'மீதித் தொகை செலுத்தப்பட்டு ரசீது உருவாகிறது' },
]
const CUST: Text[] = [
  { en: 'Wants 3 signboards', ms: 'Mahu 3 papan tanda', zh: '想要 3 块招牌', ta: '3 பெயர்ப்பலகைகள் வேண்டும்' }, { en: 'Reading your quotation', ms: 'Membaca sebut harga anda', zh: '正在看您的报价', ta: 'உங்கள் மேற்கோளைப் படிக்கிறார்' }, { en: 'Accepted RM 1,260', ms: 'Terima RM 1,260', zh: '已接受 RM 1,260', ta: 'ஏற்றார் RM 1,260' }, { en: 'Deposit sent RM 630', ms: 'Deposit dihantar RM 630', zh: '已付订金 RM 630', ta: 'முன்பணம் அனுப்பினார் RM 630' },
  { en: 'Waiting for the goods', ms: 'Menunggu barang', zh: '等待货物', ta: 'பொருட்களுக்குக் காத்திருக்கிறார்' }, { en: 'Waiting for the goods', ms: 'Menunggu barang', zh: '等待货物', ta: 'பொருட்களுக்குக் காத்திருக்கிறார்' }, { en: 'Goods received, invoice in hand', ms: 'Barang diterima, invois di tangan', zh: '已收货，持有发票', ta: 'பொருட்கள் வந்தன, இன்வாய்ஸ் கையில்' }, { en: 'Paid in full', ms: 'Dibayar penuh', zh: '已全额付款', ta: 'முழுமையாகச் செலுத்தப்பட்டது' },
]
const SUP: Text[] = [{ en: 'Ready to quote you', ms: 'Sedia memberi sebut harga', zh: '随时为您报价', ta: 'உங்களுக்கு விலை கூறத் தயார்' }, { en: 'Got your purchase order', ms: 'Terima pesanan belian anda', zh: '已收到您的采购订单', ta: 'உங்கள் கொள்முதல் ஆர்டர் கிடைத்தது' }, { en: 'Goods sent to you', ms: 'Barang dihantar kepada anda', zh: '货物已发出', ta: 'பொருட்கள் உங்களுக்கு அனுப்பப்பட்டன' }, { en: 'Order complete', ms: 'Pesanan selesai', zh: '订单完成', ta: 'ஆர்டர் முடிந்தது' }]
const supStage = (s: number) => (s < 4 ? 0 : s === 4 ? 1 : s === 5 ? 2 : 3)
// What the business card shows after each beat: [quote RM, order RM, deposit RM, still owed RM]
const BIZ: [number, number, number, number][] = [[0, 0, 0, 0], [1260, 0, 0, 0], [1260, 1260, 0, 1260], [1260, 1260, 630, 630], [1260, 1260, 630, 630], [1260, 1260, 630, 630], [1260, 1260, 630, 630], [1260, 1260, 630, 0]]
const STEP_MS = 2600
const rmv = (n: number) => (n ? 'RM ' + n.toLocaleString('en-MY') : '-')

export function TradeStory() {
  const ref = useRef<HTMLDivElement>(null)
  const seen = useInView(ref)
  const calm = reducedNow()
  const [step, setStep] = useState(calm ? FLY.length - 1 : 0)
  useEffect(() => {
    if (!seen || calm) return
    const id = setInterval(() => setStep(s => (s + 1) % FLY.length), STEP_MS)
    return () => clearInterval(id)
  }, [seen, calm])
  const f = FLY[step], b = BIZ[step], sup = supStage(step)
  const nodes: { id: 'customer' | 'business' | 'supplier'; x: number; r: number; name: Text; sub: Text }[] = [
    { id: 'customer', x: 100, r: 42, name: TS.customer, sub: TS.buys }, { id: 'business', x: 380, r: 54, name: TS.business, sub: TS.you }, { id: 'supplier', x: 660, r: 42, name: TS.supplier, sub: TS.sells },
  ]
  return (
    <div ref={ref} className="grid gap-4" aria-label={t(TS.label)} role="group">
      <svg viewBox="0 0 760 260" role="img" aria-label={t(TS.label)} className="h-auto w-full" style={{ maxHeight: 300 }}>
        <title>{t(TS.label)}</title>
        {(Object.keys(PATH) as Lane[]).map(l => <path key={l} className="orb-lane" d={PATH[l]} data-on={f.lane === l ? '1' : undefined} />)}
        {nodes.map(n => {
          const hit = f.to === n.id
          return (
            <g key={n.id} className="orb-node" transform={`translate(${n.x} 130)`} style={{ cursor: 'default' }}>
              <circle className="orb-halo" r={n.r + 14} />
              <circle className="orb-ring" r={n.r} data-hit={hit ? '1' : undefined} key={hit ? `h${step}` : 'x'} />
              <circle className="orb-disc" r={n.r} style={hit ? { transform: 'scale(1.08)' } : undefined} />
              <g transform="translate(0 -6)"><Glyph node={n.id} /></g>
              <text className="orb-text" y={n.r + 22}>{t(n.name)}</text>
              <text className="orb-sub" y={n.r + 38}>{t(n.sub)}</text>
            </g>
          )
        })}
        {!calm && (
          <g key={step} className="lp-fly" style={{ offsetPath: `path('${PATH[f.lane]}')` }} aria-hidden="true">
            {f.coin
              ? <><circle r="13" fill="var(--amber)" stroke="var(--ink)" strokeWidth="1.2" /><text textAnchor="middle" y="4" fontSize="10" fontWeight="800" fill="#1b1300">RM</text></>
              : <><rect x="-22" y="-12" width="44" height="24" rx="8" fill="var(--accent)" /><text textAnchor="middle" y="4" fontSize="11" fontWeight="800" fill="var(--on-accent)">{f.code}</text></>}
          </g>
        )}
        {!calm && f.coin && [0, 1, 2, 3, 4].map(i => <circle key={`${step}-${i}`} className="lp-spark" cx={380 + (i - 2) * 16} cy={70} r="3.5" style={{ animationDelay: `${1.25 + i * 0.08}s` }} />)}
      </svg>

      <div className="grid gap-3 md:grid-cols-3" aria-live="off">
        <article className={`card p-4 transition-shadow duration-500 ${f.to === 'customer' ? 'shadow-2 border-accent' : ''}`}>
          <h3 className="text-sm font-semibold text-muted">{t(TS.customer)}</h3>
          <p key={step} className="lp-pop mt-1.5 text-md font-semibold">{t(CUST[step])}</p>
        </article>
        <article className={`card p-4 transition-shadow duration-500 ${f.to === 'business' ? 'shadow-2 border-accent' : ''}`}>
          <h3 className="text-sm font-semibold text-muted">{t(TS.business)}</h3>
          <dl className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
            {([[TS.quote, b[0]], [TS.order, b[1]], [TS.deposit, b[2]], [TS.owed, b[3]]] as const).map(([k, v], i) => (
              <div key={i}><dt className="text-xs text-muted">{t(k)}</dt><dd key={`${step}-${v}`} className="lp-pop font-semibold tabular-nums">{rmv(v)}</dd></div>
            ))}
          </dl>
        </article>
        <article className={`card p-4 transition-shadow duration-500 ${f.to === 'supplier' ? 'shadow-2 border-accent' : ''}`}>
          <h3 className="text-sm font-semibold text-muted">{t(TS.supplier)}</h3>
          <p key={sup} className="lp-pop mt-1.5 text-md font-semibold">{t(SUP[sup])}</p>
        </article>
      </div>

      <div>
        <p key={step} className="lp-pop text-center text-md font-semibold md:text-lg"><span className="text-accent">{step + 1}.</span> {t(CAP[step])}</p>
        <ol className="mt-3 grid grid-cols-8 gap-1.5" aria-hidden="true">
          {FLY.map((_, i) => (
            <li key={i} className="h-1.5 overflow-hidden rounded-full bg-hairline">
              <span className={`block h-full rounded-full bg-accent ${i === step && !calm ? 'lp-seg' : ''}`} style={{ width: i < step || calm ? '100%' : i === step ? undefined : '0%', animationDuration: `${STEP_MS}ms` }} />
            </li>
          ))}
        </ol>
        <p className="mt-2 text-center text-xs text-muted">{t(TS.loop)}</p>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- pricing teaser: the plans flip between monthly and yearly by themselves
const PT = {
  h: { en: 'Simple pricing, monthly or yearly', ms: 'Harga mudah, bulanan atau tahunan', zh: '简单价格，按月或按年', ta: 'எளிய விலை, மாதம் அல்லது ஆண்டு' },
  p: { en: 'One price per business, not per quote. Pay monthly, or yearly and get two months free.', ms: 'Satu harga setiap perniagaan, bukan setiap sebut harga. Bayar bulanan, atau tahunan dan dapat dua bulan percuma.', zh: '按企业收费，不按报价次数。按月付款，或按年付款送两个月。', ta: 'ஒரு வணிகத்திற்கு ஒரு விலை, மேற்கோளுக்கு அல்ல. மாதந்தோறும் செலுத்துங்கள், அல்லது ஆண்டுக்குச் செலுத்தி இரண்டு மாதம் இலவசமாகப் பெறுங்கள்.' },
  month: { en: 'Monthly', ms: 'Bulanan', zh: '按月', ta: 'மாதம்' }, year: { en: 'Yearly', ms: 'Tahunan', zh: '按年', ta: 'ஆண்டு' }, mo: { en: '/ month', ms: '/ bulan', zh: '/ 月', ta: '/ மாதம்' }, yr: { en: '/ year', ms: '/ tahun', zh: '/ 年', ta: '/ ஆண்டு' },
  freeTag: { en: 'FREE PLAN', ms: 'PELAN PERCUMA', zh: '免费套餐', ta: 'இலவசத் திட்டம்' }, freeH: { en: 'Start free: RM 0', ms: 'Mulakan percuma: RM 0', zh: '免费开始：RM 0', ta: 'இலவசமாகத் தொடங்குங்கள்: RM 0' },
  freeSub: { en: '1 seat and 20 quotes sent a month, at no charge.', ms: '1 tempat dan 20 sebut harga dihantar sebulan, tanpa bayaran.', zh: '1 个席位，每月可发送 20 份报价，无需付费。', ta: 'கட்டணமின்றி 1 பயனர், மாதம் 20 மேற்கோள்கள் அனுப்பலாம்.' }, freeCta: { en: 'Create a free account', ms: 'Cipta akaun percuma', zh: '创建免费账户', ta: 'இலவசக் கணக்கை உருவாக்கு' },
  noLimit: { en: 'As many people as you like', ms: 'Seberapa ramai orang pun', zh: '人数不限', ta: 'எத்தனை பேர் வேண்டுமானாலும்' }, seats: { en: 'Up to {0} people', ms: 'Sehingga {0} orang', zh: '最多 {0} 人', ta: '{0} பேர் வரை' }, see: { en: 'See every plan', ms: 'Lihat semua pelan', zh: '查看全部套餐', ta: 'எல்லாத் திட்டங்களையும் பார்' }, free: { en: '2 months free', ms: '2 bulan percuma', zh: '送 2 个月', ta: '2 மாதம் இலவசம்' },
}
const PT_PLANS = [{ k: 'starter', name: 'Lite', seats: 3 }, { k: 'standard', name: 'Standard', seats: 15 }, { k: 'pro', name: 'Pro', seats: null }] as const
export function PricingTeaser() {
  const ref = useRef<HTMLDivElement>(null)
  const seen = useInView(ref)
  const [per, setPer] = useState<'month' | 'year'>('month')
  useEffect(() => {
    if (!seen || reducedNow()) return
    const id = setInterval(() => setPer(p => (p === 'month' ? 'year' : 'month')), 3600)
    return () => clearInterval(id)
  }, [seen])
  return (
    <div ref={ref} className="mt-6">
      <p className="max-w-2xl text-muted">{t(PT.p)}</p>
      <div className="mt-5 inline-flex rounded-full border border-hairline bg-surface p-1" role="img" aria-label={t(per === 'month' ? PT.month : PT.year)}>
        {(['month', 'year'] as const).map(k => (
          <span key={k} className={`rounded-full px-5 py-2 text-sm font-semibold transition-colors duration-500 ${per === k ? 'bg-accent text-on-accent' : 'text-muted'}`}>
            {t(k === 'month' ? PT.month : PT.year)}{k === 'year' && <span className="ml-2 text-xs opacity-90">{t(PT.free)}</span>}
          </span>
        ))}
      </div>
      <a href="#/register" className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-ui border-2 border-accent bg-surface p-4 no-underline shadow-2 md:p-5">
        <span className="grid gap-1"><span className="flex flex-wrap items-center gap-2"><span className="rounded-full bg-accent px-3 py-0.5 text-xs font-bold tracking-wide text-on-accent">{t(PT.freeTag)}</span><span className="text-lg font-bold md:text-xl">{t(PT.freeH)}</span></span><span className="text-sm text-muted">{t(PT.freeSub)}</span></span>
        <span className="btn btn-primary min-h-11">{t(PT.freeCta)}</span>
      </a>
      <div className="mt-4 grid gap-4 md:grid-cols-3">
        {PT_PLANS.map((p, n) => (
          <a key={p.k} href="#/pricing" className={`lp-plan card block p-6 no-underline ${n === 1 ? 'mid border-accent shadow-2' : ''}`}>
            <h3 className="text-lg font-semibold">{p.name}</h3>
            <p className="mt-2 flex items-baseline gap-1"><span key={per} className="lp-pop text-4xl font-bold tabular-nums">RM{PRICE[per][p.k].toLocaleString('en-MY')}</span><span className="text-sm text-muted">{t(per === 'month' ? PT.mo : PT.yr)}</span></p>
            <p className="mt-3 flex items-center gap-2 text-sm font-semibold text-accent"><Icon name="team" className="size-4" />{p.seats === null ? t(PT.noLimit) : t(PT.seats).replace('{0}', String(p.seats))}</p>
          </a>
        ))}
      </div>
      <p className="mt-5"><a className="btn min-h-11 px-6" href="#/pricing">{t(PT.see)}</a></p>
    </div>
  )
}
export const PRICING_TEASER_TITLE = PT.h
