import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, RefObject } from 'react'
import { Icon } from './icons'
import type { IconName } from './icons'
import { Shot } from './LandingShot'
import { t } from './i18n'
import type { Text } from './i18n'
import './landing.css'

// Motion graphics for the public homepage (Landing.tsx): the readiness card in the hero, the six-step JS-SEZ loop, and the numbers strip.
// All figures are illustration with made-up numbers. Under prefers-reduced-motion nothing loops: the finished picture shows and the tabs still work.
const still = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches

export function useInView(ref: RefObject<Element | null>, threshold = 0.3) {
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') { setSeen(true); return }
    const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); o.disconnect() } }, { threshold })
    o.observe(el)
    return () => o.disconnect()
  }, [ref, threshold])
  return seen
}

function useCount(to: number, on: boolean, ms = 1400) {
  const [v, setV] = useState(still() ? to : 0)
  useEffect(() => {
    if (!on || still()) { if (on) setV(to); return }
    let raf = 0
    const t0 = performance.now()
    const tick = (now: number) => { const p = Math.min((now - t0) / ms, 1); setV(Math.round(to * (1 - (1 - p) ** 3))); if (p < 1) raf = requestAnimationFrame(tick) }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [to, on, ms])
  return v
}

// ---------------------------------------------------------------- hero: a readiness card that fills, ticks and gets a buyer match
const R = {
  title: { en: 'JS-SEZ readiness', ms: 'Kesediaan JS-SEZ', zh: 'JS-SEZ 就绪度', ta: 'JS-SEZ தயார்நிலை' },
  biz: { en: 'Sample signage workshop, Pasir Gudang', ms: 'Contoh bengkel papan tanda, Pasir Gudang', zh: '示例：巴西古当招牌工坊', ta: 'மாதிரி பெயர்ப்பலகைப் பட்டறை, பாசிர் கூடாங்' },
  of: { en: 'of 100', ms: 'daripada 100', zh: '/ 100', ta: '100 இல்' },
  checks: [
    { en: 'SST registration', ms: 'Pendaftaran SST', zh: 'SST 注册', ta: 'SST பதிவு' },
    { en: 'Tax and e-Invoice details filled in', ms: 'Butiran cukai dan e-Invois diisi', zh: '税务与电子发票资料已填写', ta: 'வரி மற்றும் மின்-இன்வாய்ஸ் விவரங்கள் நிரப்பப்பட்டன' },
    { en: 'Quotes out in under a day', ms: 'Sebut harga keluar dalam sehari', zh: '一天内发出报价', ta: 'ஒரு நாளுக்குள் மேற்கோள்கள் அனுப்பப்படுகின்றன' },
    { en: 'On-time delivery on record', ms: 'Penghantaran tepat masa direkodkan', zh: '准时交货有记录', ta: 'சரியான நேர டெலிவரி பதிவில் உள்ளது' },
    { en: 'ESG: electricity and waste logged', ms: 'ESG: elektrik dan sisa direkod', zh: 'ESG：已记录用电与废料', ta: 'ESG: மின்சாரமும் கழிவும் பதிவாகின்றன' },
  ] satisfies Text[],
  match: { en: 'New buyer need: cable trays, Kulai', ms: 'Keperluan pembeli baharu: dulang kabel, Kulai', zh: '新买家需求：电缆桥架，古来', ta: 'புதிய வாங்குபவர் தேவை: கேபிள் டிரேக்கள், கூலாய்' },
  matchSub: { en: 'Matched to you. Quote it in one tap.', ms: 'Dipadankan kepada anda. Sebut harga dengan satu ketik.', zh: '已为您匹配，一键报价。', ta: 'உங்களுக்குப் பொருந்துகிறது. ஒரே தட்டலில் மேற்கோள் கொடுங்கள்.' },
  note: { en: 'Illustration with made-up numbers.', ms: 'Ilustrasi dengan nombor rekaan.', zh: '示意图，数字为虚构。', ta: 'கற்பனை எண்களுடன் கூடிய விளக்கம்.' },
}
const CIRC = 2 * Math.PI * 52

export function ReadinessCard() {
  const [tick, setTick] = useState(still() ? 99 : 0)
  useEffect(() => {
    if (still()) return
    const id = setInterval(() => setTick(n => (n >= 11 ? 0 : n + 1)), 900)  // 0 empty, 1-5 checks tick, 6 match pops, hold, loop
    return () => clearInterval(id)
  }, [])
  const done = Math.min(tick, R.checks.length)
  const score = [42, 54, 63, 72, 81, 90][done]
  const shown = useCount(score, true, 700)
  return (
    <figure className="lp-rcard m-0" aria-label={t(R.title)}>
      <div className="lp-glass relative p-5 md:p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">{t(R.title)}</p>
            <p className="mt-1 text-sm font-medium">{t(R.biz)}</p>
          </div>
          <span className="lp-live">{t({ en: 'Example', ms: 'Contoh', zh: '示例', ta: 'மாதிரி' })}</span>
        </div>
        <div className="mt-5 grid items-center gap-5 sm:grid-cols-[auto_1fr]">
          <div className="relative mx-auto size-36" role="img" aria-label={`${score} ${t(R.of)}`}>
            <svg viewBox="0 0 120 120" className="size-36 -rotate-90">
              <defs><linearGradient id="lp-ring" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stopColor="#38d3ff" /><stop offset="1" stopColor="#1f9d6b" /></linearGradient></defs>
              <circle cx="60" cy="60" r="52" fill="none" stroke="currentColor" strokeOpacity=".1" strokeWidth="10" />
              <circle cx="60" cy="60" r="52" fill="none" stroke="url(#lp-ring)" strokeWidth="10" strokeLinecap="round" strokeDasharray={CIRC} strokeDashoffset={CIRC * (1 - score / 100)} className="lp-ring" />
            </svg>
            <div className="absolute inset-0 grid place-items-center text-center"><div><p className="text-4xl font-bold tabular-nums leading-none">{shown}</p><p className="mt-1 text-xs text-muted">{t(R.of)}</p></div></div>
          </div>
          <ul className="grid gap-1.5 text-sm">
            {R.checks.map((c, i) => (
              <li key={c.en} className="lp-check flex items-center gap-2" data-on={i < done}>
                <span className="lp-tick" aria-hidden><Icon name="check" className="size-3" /></span>{t(c)}
              </li>
            ))}
          </ul>
        </div>
        <div className="lp-match mt-5 flex items-center gap-3 rounded-2xl p-3" data-on={tick >= 6}>
          <span className="lp-bell grid size-9 shrink-0 place-items-center rounded-full"><Icon name="bell" className="size-4" /></span>
          <div className="min-w-0"><p className="truncate text-sm font-semibold">{t(R.match)}</p><p className="truncate text-xs text-muted">{t(R.matchSub)}</p></div>
        </div>
      </div>
      <figcaption className="mt-2 text-xs text-white/70">{t(R.note)}</figcaption>
    </figure>
  )
}

// ---------------------------------------------------------------- the six-step loop (the JIC brief's challenges, in the order a business meets them)
interface Step { k: string; shot?: string; icon: IconName; n: Text; h: Text; p: Text; proof: Text }
export const LOOP_STEPS: Step[] = [
  { k: 'assess', shot: 'readiness', icon: 'check', n: { en: 'Assess', ms: 'Nilai', zh: '评估', ta: 'மதிப்பிடு' }, h: { en: 'Know exactly what a zone buyer will ask for', ms: 'Tahu apa yang pembeli zon akan minta', zh: '清楚知道特区买家会要求什么', ta: 'மண்டல வாங்குபவர் என்ன கேட்பார் என்பதைத் தெளிவாக அறியுங்கள்' },
    p: { en: 'Ten readiness checks run on your own records, by fixed rules, not AI. Each gap says what to do next. No account? Send /ready to the Telegram bot.', ms: 'Sepuluh semakan kesediaan dijalankan pada rekod anda sendiri, dengan peraturan tetap, bukan AI. Setiap jurang menyatakan langkah seterusnya. Tiada akaun? Hantar /siap kepada bot Telegram.', zh: '十项就绪检查基于您自己的记录、按固定规则运行，不用 AI。每个缺口都告诉您下一步。没有账户？在 Telegram 发送 /ready。', ta: 'பத்துத் தயார்நிலைச் சோதனைகள் உங்கள் சொந்தப் பதிவுகளில், நிலையான விதிகளின்படி நடக்கின்றன, AI ஆல் அல்ல. ஒவ்வொரு இடைவெளியும் அடுத்து என்ன செய்வது என்று சொல்கிறது. கணக்கு இல்லையா? Telegram பாட்டுக்கு /ready அனுப்புங்கள்.' },
    proof: { en: 'Readiness page · Telegram /ready', ms: 'Halaman kesediaan · Telegram /siap', zh: '就绪度页面 · Telegram /ready', ta: 'தயார்நிலைப் பக்கம் · Telegram /ready' } },
  { k: 'verify', shot: 'government', icon: 'lock', n: { en: 'Verify', ms: 'Sahkan', zh: '核实', ta: 'சரிபார்' }, h: { en: 'Your tax records in one place', ms: 'Rekod cukai anda di satu tempat', zh: '税务记录集中在一处', ta: 'உங்கள் வரிப் பதிவுகள் ஒரே இடத்தில்' },
    p: { en: 'The SST worksheet is worked out from your own invoices, for you to check and file. Checks and e-invoices through LHDN MyInvois come later: LARIS does not officially support them yet.', ms: 'Lembaran kerja SST dikira daripada invois anda sendiri, untuk anda semak dan failkan. Semakan dan e-invois melalui MyInvois LHDN akan datang kemudian: LARIS belum menyokongnya secara rasmi.', zh: 'SST 工作表根据您自己的发票计算，由您核对并申报。通过 LHDN MyInvois 的核验和电子发票将在之后推出：LARIS 目前尚未正式支持。', ta: 'SST பணித்தாள் உங்கள் சொந்த இன்வாய்ஸ்களிலிருந்து கணக்கிடப்படுகிறது; நீங்கள் சரிபார்த்துச் சமர்ப்பிக்கலாம். LHDN MyInvois மூலம் சரிபார்ப்பும் மின்-இன்வாய்ஸும் பின்னர் வரும்: LARIS அவற்றை இன்னும் அதிகாரப்பூர்வமாக ஆதரிக்கவில்லை.' },
    proof: { en: 'Government page · SST worksheet', ms: 'Halaman Kerajaan · lembaran kerja SST', zh: '政府页面 · SST 工作表', ta: 'அரசுப் பக்கம் · SST பணித்தாள்' } },
  { k: 'improve', shot: 'esg', icon: 'settings', n: { en: 'Improve', ms: 'Tambah baik', zh: '改进', ta: 'மேம்படுத்து' }, h: { en: 'Close the gaps inside the work you already do', ms: 'Tutup jurang dalam kerja harian anda', zh: '在日常工作中补齐缺口', ta: 'நீங்கள் ஏற்கெனவே செய்யும் வேலைக்குள்ளேயே இடைவெளிகளை நிரப்புங்கள்' },
    p: { en: 'Quote in ringgit and Singapore dollars, sign deliveries on a phone, log electricity and waste for a starter ESG report with the official grid factor.', ms: 'Sebut harga dalam ringgit dan dolar Singapura, tandatangan penghantaran di telefon, rekod elektrik dan sisa untuk laporan ESG permulaan dengan faktor grid rasmi.', zh: '用令吉和新元报价，手机签收送货，记录用电与废料，用官方电网系数生成入门 ESG 报告。', ta: 'ரிங்கிட்டிலும் சிங்கப்பூர் டாலரிலும் மேற்கோள் கொடுங்கள், தொலைபேசியில் டெலிவரிக்குக் கையொப்பம் பெறுங்கள், அதிகாரப்பூர்வ மின்கட்டக் காரணியுடன் தொடக்க ESG அறிக்கைக்கு மின்சாரத்தையும் கழிவையும் பதிவு செய்யுங்கள்.' },
    proof: { en: 'SGD quotes · ESG report', ms: 'Sebut harga SGD · laporan ESG', zh: '新元报价 · ESG 报告', ta: 'SGD மேற்கோள்கள் · ESG அறிக்கை' } },
  { k: 'prove', shot: 'reports', icon: 'revenue', n: { en: 'Prove', ms: 'Buktikan', zh: '证明', ta: 'நிரூபி' }, h: { en: 'Evidence a bank or a buyer can read in a minute', ms: 'Bukti yang boleh dibaca bank atau pembeli dalam seminit', zh: '银行或买家一分钟就能看懂的证据', ta: 'வங்கியோ வாங்குபவரோ ஒரு நிமிடத்தில் படிக்கக்கூடிய சான்று' },
    p: { en: 'One financing pack: twelve months of sales, money owed, on-time delivery and your readiness trend, on your letterhead. Plus a buyer profile link.', ms: 'Satu pek pembiayaan: dua belas bulan jualan, hutang, penghantaran tepat masa dan trend kesediaan anda, atas kepala surat anda. Serta pautan profil pembeli.', zh: '一份融资资料包：十二个月的销售、应收款、准时交货率和就绪度趋势，印在您的信头上。另附买家资料链接。', ta: 'ஒரே நிதி ஆவணம்: பன்னிரண்டு மாத விற்பனை, வர வேண்டிய பணம், சரியான நேர டெலிவரி, தயார்நிலைப் போக்கு, உங்கள் கடிதத் தலைப்பில். கூடவே வாங்குபவருக்கான சுயவிவர இணைப்பு.' },
    proof: { en: 'Financing pack PDF · buyer profile', ms: 'PDF pek pembiayaan · profil pembeli', zh: '融资资料包 PDF · 买家资料', ta: 'நிதி ஆவண PDF · வாங்குபவர் சுயவிவரம்' } },
  { k: 'scale', icon: 'team', n: { en: 'Scale', ms: 'Skala', zh: '扩展', ta: 'விரிவாக்கு' }, h: { en: 'Programmes follow a whole cohort, not one firm', ms: 'Program mengikuti seluruh kohort, bukan satu firma', zh: '项目跟进整个梯队，而不只是一家企业', ta: 'திட்டங்கள் ஒரு நிறுவனத்தை அல்ல, முழுக் குழுவையும் பின்தொடர்கின்றன' },
    p: { en: 'A partner such as SME Corp or a chamber sees group progress week by week. Never a price, a customer or a quote. Each owner opts in and can leave.', ms: 'Rakan seperti SME Corp atau dewan perniagaan melihat kemajuan kumpulan setiap minggu. Tidak pernah harga, pelanggan atau sebut harga. Setiap pemilik memilih untuk menyertai dan boleh keluar.', zh: '像 SME Corp 或商会这样的伙伴可按周查看群体进展，但看不到任何价格、客户或报价。每位老板自愿加入，可随时退出。', ta: 'SME Corp அல்லது வர்த்தக சபை போன்ற கூட்டாளர் குழுவின் முன்னேற்றத்தை வாரந்தோறும் பார்ப்பார். விலை, வாடிக்கையாளர், மேற்கோள் எதையும் பார்க்க மாட்டார். ஒவ்வொரு உரிமையாளரும் தாமாகச் சேர்கிறார், விலகவும் முடியும்.' },
    proof: { en: 'Partner dashboard · cohort report', ms: 'Papan pemuka rakan · laporan kohort', zh: '伙伴仪表板 · 梯队报告', ta: 'கூட்டாளர் பலகை · குழு அறிக்கை' } },
  { k: 'connect', shot: 'opportunities', icon: 'plug', n: { en: 'Connect', ms: 'Hubung', zh: '对接', ta: 'இணை' }, h: { en: 'Buyers in the zone find you', ms: 'Pembeli dalam zon menemui anda', zh: '特区买家找到您', ta: 'மண்டலத்தின் வாங்குபவர்கள் உங்களைக் கண்டறிகிறார்கள்' },
    p: { en: 'A buyer posts one need. Ready businesses in that trade are told first and quote it in a tap. The buyer’s email stays private until a quote is sent.', ms: 'Pembeli menyiarkan satu keperluan. Perniagaan yang bersedia dalam bidang itu dimaklumkan dahulu dan memberi sebut harga dengan satu ketik. E-mel pembeli kekal peribadi sehingga sebut harga dihantar.', zh: '买家发布一项需求，相关行业中已就绪的企业优先收到通知，一键报价。报价发出前，买家的电邮保持私密。', ta: 'வாங்குபவர் ஒரு தேவையைப் பதிவிடுகிறார். அந்தத் துறையில் தயாராக உள்ள வணிகங்களுக்கு முதலில் தெரிவிக்கப்படுகிறது; ஒரே தட்டலில் மேற்கோள் கொடுக்கலாம். மேற்கோள் அனுப்பப்படும் வரை வாங்குபவரின் மின்னஞ்சல் மறைவாக இருக்கும்.' },
    proof: { en: 'Opportunity board', ms: 'Papan peluang', zh: '商机看板', ta: 'வாய்ப்புப் பலகை' } },
]
const L = {
  list: { en: 'The JS-SEZ readiness loop', ms: 'Kitaran kesediaan JS-SEZ', zh: 'JS-SEZ 就绪循环', ta: 'JS-SEZ தயார்நிலைச் சுழற்சி' },
  where: { en: 'Where you see it', ms: 'Di mana anda melihatnya', zh: '在哪里看到', ta: 'எங்கே பார்க்கலாம்' },
}

export function LoopSteps() {
  const ref = useRef<HTMLDivElement>(null)
  const seen = useInView(ref, 0.25)
  const [i, setI] = useState(0)
  const [auto, setAuto] = useState(!still())
  useEffect(() => {
    if (!seen || !auto) return
    const id = setInterval(() => setI(n => (n + 1) % LOOP_STEPS.length), 4200)
    return () => clearInterval(id)
  }, [seen, auto])
  const pick = (n: number) => { setAuto(false); setI(n) }
  const key = (e: KeyboardEvent) => {
    const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const n = (i + d + LOOP_STEPS.length) % LOOP_STEPS.length
    pick(n); document.getElementById('loop-tab-' + n)?.focus()
  }
  const s = LOOP_STEPS[i]
  return (
    <div ref={ref} className="mt-8">
      <div className="relative">
        <div aria-hidden className="lp-track absolute left-[8%] right-[8%] top-7 hidden h-1 rounded-full md:block"><span style={{ width: `${(i / (LOOP_STEPS.length - 1)) * 100}%` }} /></div>
        <div role="tablist" aria-label={t(L.list)} onKeyDown={key} className="relative grid grid-cols-3 gap-4 md:grid-cols-6">
          {LOOP_STEPS.map((x, n) => (
            <button key={x.k} id={'loop-tab-' + n} role="tab" type="button" aria-selected={i === n} aria-controls="loop-panel" tabIndex={i === n ? 0 : -1} onClick={() => pick(n)}
              className="lp-stop group grid justify-items-center gap-2 rounded-2xl p-1 text-center" data-s={n < i ? 'done' : n === i ? 'now' : 'next'}>
              <span className="lp-dot"><Icon name={x.icon} className="size-5" /></span>
              <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/60">0{n + 1}</span>
              <span className="text-sm font-semibold text-white">{t(x.n)}</span>
            </button>
          ))}
        </div>
      </div>
      <div id="loop-panel" role="tabpanel" aria-labelledby={'loop-tab-' + i} aria-live="polite" className="lp-glass mt-6 p-6 md:p-8">
        <div key={s.k} className="lp-swap grid gap-6 md:grid-cols-[1.3fr_1fr] md:items-center">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-accent">0{i + 1} · {t(s.n)}</p>
            <h3 className="mt-2 text-2xl font-bold leading-tight tracking-tight">{t(s.h)}</h3>
            <p className="mt-3 text-[15px] leading-relaxed text-muted">{t(s.p)}</p>
            {s.shot && <Shot name={s.shot} title={t(s.h)} className="mt-4 max-w-md" />}
          </div>
          <div className="lp-proof rounded-2xl p-5">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">{t(L.where)}</p>
            <p className="mt-2 flex items-center gap-2 font-semibold"><Icon name={s.icon} className="size-5 text-accent" />{t(s.proof)}</p>
            {auto && seen && <div aria-hidden className="lp-timer mt-4 h-1 overflow-hidden rounded-full"><span key={i} /></div>}
          </div>
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- numbers that are true of the product (not of customers)
const N = [
  { v: 10, suf: '', l: { en: 'readiness checks, run by fixed rules', ms: 'semakan kesediaan, dengan peraturan tetap', zh: '项就绪检查，按固定规则运行', ta: 'நிலையான விதிகளால் இயங்கும் தயார்நிலைச் சோதனைகள்' } },
  { v: 0, suf: '', l: { en: 'prices set by AI. Your cost book decides', ms: 'harga ditetapkan AI. Buku kos anda yang menentukan', zh: '个价格由 AI 决定，定价靠您的成本表', ta: 'AI நிர்ணயித்த விலைகள். உங்கள் செலவுப் பதிவே முடிவு செய்கிறது' } },
  { v: 12, suf: '', l: { en: 'months of evidence in one financing PDF', ms: 'bulan bukti dalam satu PDF pembiayaan', zh: '个月的证据汇成一份融资 PDF', ta: 'மாதச் சான்றுகள் ஒரே நிதி PDF இல்' } },
  { v: 4, suf: '', l: { en: 'languages: English, Malay, Chinese, Tamil', ms: 'bahasa: Inggeris, Melayu, Cina, Tamil', zh: '种语言：英文、马来文、中文、淡米尔文', ta: 'மொழிகள்: ஆங்கிலம், மலாய், சீனம், தமிழ்' } },
] satisfies { v: number; suf: string; l: Text }[]

function Num({ v, suf, l, on }: { v: number; suf: string; l: Text; on: boolean }) {
  const n = useCount(v, on)
  return <div className="lp-stat"><p className="text-5xl font-bold tabular-nums tracking-tight text-white">{n}{suf}</p><p className="mt-2 text-sm text-white/75">{t(l)}</p></div>
}

export function Numbers() {
  const ref = useRef<HTMLDivElement>(null)
  const on = useInView(ref, 0.4)
  return <div ref={ref} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{N.map(x => <Num key={x.l.en} {...x} on={on} />)}</div>
}
