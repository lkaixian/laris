import { ContactUs } from './ContactUs'
import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { getToken } from './api'
import { Icon } from './icons'
import type { IconName } from './icons'
import { t, useLang } from './i18n'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { JohorMap } from './LandingMap'
import { PRICING_TEASER_TITLE, PricingTeaser, Ticker, TradeStory } from './LandingParts'
import { FeatureTiles } from './LandingFeatures'
import { LoopSteps, Numbers, ReadinessCard, useInView } from './LandingLoop'
import type { Text } from './i18n'

// Public homepage for signed-out visitors (#/welcome, and the bare address), in the app's own look: the ocean backdrop with white glass panels.
// Order: hero (readiness card), every feature as a tile, the six-step JS-SEZ loop, quoting from chat, the trade loop, numbers, trust, plans, call to action.
// Tamil falls back to English where a string has no `ta`. Nothing here calls the staff API; the status dot reads the public /health only.
const S = {
  eyebrow: { en: 'Johor Innovation Challenge 2026 · JS-SEZ readiness', ms: 'Johor Innovation Challenge 2026 · Kesediaan JS-SEZ', zh: '2026 柔佛创新挑战赛 · JS-SEZ 就绪', ta: 'Johor Innovation Challenge 2026 · JS-SEZ தயார்நிலை' },
  h1a: { en: 'Be the supplier', ms: 'Jadilah pembekal', zh: '成为', ta: 'நம்பகமான சப்ளையர் ஆகுங்கள்,' },
  h1b: { en: 'JS-SEZ buyers', ms: 'yang dipercayai', zh: 'JS-SEZ 买家', ta: 'JS-SEZ வாங்குபவர்கள்' },
  h1c: { en: 'can trust.', ms: 'pembeli JS-SEZ.', zh: '信得过的供应商。', ta: 'உங்களை நம்பட்டும்.' },
  lead: { en: 'LARIS gets Johor SMEs ready for the Johor–Singapore Special Economic Zone. See what buyers will ask for, prove it with your own business records, and get found by the buyers moving in. All from the chats you already use.', ms: 'LARIS menyediakan PKS Johor untuk Zon Ekonomi Khas Johor–Singapura. Lihat apa yang pembeli akan minta, buktikannya dengan rekod perniagaan anda sendiri, dan ditemui oleh pembeli yang masuk. Semuanya dari sembang yang anda sudah guna.', zh: 'LARIS 帮助柔佛中小企业为柔新经济特区做好准备：了解买家会要求什么，用您自己的业务记录证明实力，并让进驻的买家找到您。一切都在您常用的聊天软件里完成。', ta: 'ஜோகூர்–சிங்கப்பூர் சிறப்புப் பொருளாதார மண்டலத்திற்கு ஜோகூர் சிறு, நடுத்தர நிறுவனங்களை LARIS தயார்படுத்துகிறது. வாங்குபவர்கள் என்ன கேட்பார்கள் என்று பாருங்கள், உங்கள் சொந்த வணிகப் பதிவுகளால் நிரூபியுங்கள், வரும் வாங்குபவர்கள் உங்களைக் கண்டறியட்டும். எல்லாம் நீங்கள் ஏற்கெனவே பயன்படுத்தும் உரையாடல்களிலிருந்தே.' },
  create: { en: 'Start free readiness check', ms: 'Mula semakan kesediaan percuma', zh: '免费开始就绪检查', ta: 'இலவசத் தயார்நிலைச் சோதனையைத் தொடங்கு' },
  signIn: { en: 'Sign in', ms: 'Log masuk', zh: '登录', ta: 'உள்நுழை' },
  open: { en: 'Open LARIS', ms: 'Buka LARIS', zh: '打开 LARIS', ta: 'LARIS ஐத் திற' },
  how: { en: 'See how it works', ms: 'Lihat cara ia berfungsi', zh: '了解运作方式', ta: 'எப்படி வேலை செய்கிறது' },
  chips: [{ en: 'No card needed', ms: 'Tanpa kad', zh: '无需信用卡', ta: 'அட்டை தேவையில்லை' }, { en: 'English · Malay · 中文 · தமிழ்', ms: 'English · Melayu · 中文 · தமிழ்', zh: 'English · Melayu · 中文 · தமிழ்', ta: 'English · Malay · 中文 · தமிழ்' }, { en: 'WhatsApp and Telegram', ms: 'WhatsApp dan Telegram', zh: 'WhatsApp 与 Telegram', ta: 'WhatsApp மற்றும் Telegram' }] satisfies Text[],
  statusUp: { en: 'All systems running', ms: 'Semua sistem berjalan', zh: '所有系统运行正常', ta: 'எல்லாச் சேவைகளும் இயங்குகின்றன' },
  statusDown: { en: 'Service not reachable right now', ms: 'Perkhidmatan tidak dapat dicapai sekarang', zh: '服务暂时无法连接', ta: 'சேவையை இப்போது அணுக முடியவில்லை' },
  statusWait: { en: 'Checking service…', ms: 'Menyemak perkhidmatan…', zh: '正在检查服务…', ta: 'சேவையைச் சரிபார்க்கிறது…' },
  loopK: { en: 'The readiness loop', ms: 'Kitaran kesediaan', zh: '就绪循环', ta: 'தயார்நிலைச் சுழற்சி' },
  loopH: { en: 'Six steps from "are we ready?" to "we got the order."', ms: 'Enam langkah dari "sudah bersedia?" ke "kami dapat pesanan."', zh: '六步，从“我们准备好了吗？”到“我们拿到订单了。”', ta: '"நாங்கள் தயாரா?" என்பதிலிருந்து "ஆர்டர் கிடைத்தது" வரை ஆறு படிகள்.' },
  loopP: { en: 'Each step is a working screen today, not a slide. Pick one, or let it play.', ms: 'Setiap langkah ialah skrin yang berfungsi hari ini, bukan slaid. Pilih satu, atau biarkan ia bermain.', zh: '每一步都是今天就能用的真实页面，而不是幻灯片。点选一步，或让它自动播放。', ta: 'ஒவ்வொரு படியும் இன்றே வேலை செய்யும் திரை, வெறும் விளக்கப்படம் அல்ல. ஒன்றைத் தேர்வு செய்யுங்கள், அல்லது தானாக ஓடட்டும்.' },
  quoteK: { en: 'Daily work', ms: 'Kerja harian', zh: '日常工作', ta: 'அன்றாட வேலை' },
  quoteH: { en: 'Quote from the chat you already use. Price it by rules, not guesses.', ms: 'Sebut harga dari sembang yang anda guna. Harga ikut peraturan, bukan agakan.', zh: '在常用聊天里报价。价格由规则决定，而不是凭猜。', ta: 'நீங்கள் ஏற்கெனவே பயன்படுத்தும் உரையாடலிலிருந்தே மேற்கோள் கொடுங்கள். விலை விதிகளின்படி, ஊகத்தால் அல்ல.' },
  quoteP: { en: 'A customer asks on WhatsApp or Telegram, by text or voice note. LARIS reads it, your cost book and margin floor set the price, you approve, and it chases the quotes nobody answered.', ms: 'Pelanggan bertanya di WhatsApp atau Telegram, melalui teks atau nota suara. LARIS membacanya, buku kos dan lantai margin anda menetapkan harga, anda lulus, dan ia mengejar sebut harga yang tidak dijawab.', zh: '客户在 WhatsApp 或 Telegram 发文字或语音询价。LARIS 读懂需求，由您的成本表和最低利润率定价，您审批，并跟进无人回复的报价。', ta: 'வாடிக்கையாளர் WhatsApp அல்லது Telegram இல் உரை அல்லது குரல் செய்தியாகக் கேட்கிறார். LARIS அதைப் படிக்கிறது, உங்கள் செலவுப் பதிவும் குறைந்தபட்ச லாப விகிதமும் விலையை நிர்ணயிக்கின்றன, நீங்கள் ஒப்புதல் அளிக்கிறீர்கள், பதில் வராத மேற்கோள்களை அது பின்தொடர்கிறது.' },
  steps: [
    { icon: 'ask', h: { en: 'Customer asks', ms: 'Pelanggan bertanya', zh: '客户询价', ta: 'வாடிக்கையாளர் கேட்கிறார்' }, p: { en: 'Text or a Manglish voice note.', ms: 'Teks atau nota suara Manglish.', zh: '文字或 Manglish 语音。', ta: 'உரை அல்லது கலப்பு மொழிக் குரல் செய்தி.' } },
    { icon: 'settings', h: { en: 'Rules price it', ms: 'Peraturan tetapkan harga', zh: '规则定价', ta: 'விதிகள் விலையிடுகின்றன' }, p: { en: 'Your costs and margin floor. Never AI.', ms: 'Kos dan lantai margin anda. Bukan AI.', zh: '依据成本与最低利润率，绝不用 AI。', ta: 'உங்கள் செலவும் குறைந்தபட்ச லாபமும். AI ஒருபோதும் அல்ல.' } },
    { icon: 'check', h: { en: 'You approve', ms: 'Anda luluskan', zh: '您审批', ta: 'நீங்கள் ஒப்புதல் அளிக்கிறீர்கள்' }, p: { en: 'Nothing goes out until you say so.', ms: 'Tiada apa dihantar tanpa kelulusan anda.', zh: '您确认前什么都不会发出。', ta: 'நீங்கள் சொல்லும் வரை எதுவும் வெளியே போகாது.' } },
    { icon: 'tracker', h: { en: 'It chases', ms: 'Ia mengejar', zh: '自动跟进', ta: 'அது பின்தொடர்கிறது' }, p: { en: 'Accepted from a link, or followed up.', ms: 'Diterima melalui pautan, atau disusuli.', zh: '客户点链接接受，或自动跟进。', ta: 'இணைப்பின் மூலம் ஏற்கப்படும், அல்லது பின்தொடரப்படும்.' } },
  ] satisfies { icon: IconName; h: Text; p: Text }[],
  exNote: { en: 'Illustration with made-up numbers, not a real quote.', ms: 'Ilustrasi dengan nombor rekaan, bukan sebut harga sebenar.', zh: '示意图，数字为虚构，并非真实报价。', ta: 'கற்பனை எண்களுடன் கூடிய விளக்கம், உண்மையான மேற்கோள் அல்ல.' },
  tradeK: { en: 'One record', ms: 'Satu rekod', zh: '一份记录', ta: 'ஒரே பதிவு' },
  tradeH: { en: 'Customer, business and supplier in one trade loop', ms: 'Pelanggan, perniagaan dan pembekal dalam satu kitaran', zh: '客户、企业与供应商，同一个贸易循环', ta: 'வாடிக்கையாளர், வணிகம், சப்ளையர் ஒரே வர்த்தகச் சுழற்சியில்' },
  tradeP: { en: 'Quote, order, deliver, invoice and get paid. Every step is recorded, so the evidence a buyer or a bank asks for already exists.', ms: 'Sebut harga, pesan, hantar, invois dan terima bayaran. Setiap langkah direkod, jadi bukti yang diminta pembeli atau bank sudah sedia ada.', zh: '报价、下单、送货、开票、收款，每一步都有记录，买家或银行要的证据早已齐备。', ta: 'மேற்கோள், ஆர்டர், டெலிவரி, இன்வாய்ஸ், கட்டணம். ஒவ்வொரு படியும் பதிவாகிறது, எனவே வாங்குபவரோ வங்கியோ கேட்கும் சான்று ஏற்கெனவே இருக்கும்.' },
  numK: { en: 'By design', ms: 'Mengikut reka bentuk', zh: '设计原则', ta: 'வடிவமைப்பிலேயே' },
  trustK: { en: 'Trust', ms: 'Kepercayaan', zh: '信任', ta: 'நம்பிக்கை' },
  trustH: { en: 'Your costs stay yours', ms: 'Kos anda kekal milik anda', zh: '您的成本只属于您', ta: 'உங்கள் செலவுகள் உங்களிடமே' },
  trust: [
    { icon: 'settings', h: { en: 'Rules set prices, never AI', ms: 'Peraturan tetapkan harga, bukan AI', zh: '价格由规则决定，不是 AI', ta: 'விலையை விதிகள் நிர்ணயிக்கின்றன, AI அல்ல' }, p: { en: 'AI only reads the request. A rules engine prices it from your cost book.', ms: 'AI hanya membaca permintaan. Enjin peraturan menghargakan daripada buku kos anda.', zh: 'AI 只负责读懂需求，定价由规则引擎依据您的成本表完成。', ta: 'AI கோரிக்கையை மட்டுமே படிக்கிறது. உங்கள் செலவுப் பதிவிலிருந்து விதிகள் விலையைக் கணக்கிடுகின்றன.' } },
    { icon: 'lock', h: { en: 'One business cannot see another', ms: 'Satu perniagaan tidak nampak yang lain', zh: '各企业数据互相隔离', ta: 'ஒரு வணிகம் மற்றொன்றைப் பார்க்க முடியாது' }, p: { en: 'Row-level security in the database keeps every business apart.', ms: 'Keselamatan peringkat baris dalam pangkalan data mengasingkan setiap perniagaan.', zh: '数据库行级安全把每家企业的数据隔开。', ta: 'தரவுத்தளத்தின் வரிசை நிலைப் பாதுகாப்பு ஒவ்வொரு வணிகத்தையும் தனியாக வைக்கிறது.' } },
    { icon: 'team', h: { en: 'Partners see groups, not prices', ms: 'Rakan melihat kumpulan, bukan harga', zh: '伙伴只看群体，不看价格', ta: 'கூட்டாளர்கள் குழுக்களைப் பார்க்கிறார்கள், விலைகளை அல்ல' }, p: { en: 'A programme partner reads cohort figures only, from at least three businesses that chose to share.', ms: 'Rakan program hanya membaca angka kohort, daripada sekurang-kurangnya tiga perniagaan yang memilih untuk berkongsi.', zh: '项目伙伴只能看到梯队数据，且来自至少三家自愿分享的企业。', ta: 'திட்டக் கூட்டாளர், பகிரச் சம்மதித்த குறைந்தது மூன்று வணிகங்களின் குழு எண்களை மட்டுமே பார்ப்பார்.' } },
    { icon: 'activity', h: { en: 'Every action is logged', ms: 'Setiap tindakan direkod', zh: '每个操作都有记录', ta: 'ஒவ்வொரு செயலும் பதிவாகிறது' }, p: { en: 'An activity log you can filter and download, plus PDPA export and erase.', ms: 'Log aktiviti yang boleh ditapis dan dimuat turun, serta eksport dan padam PDPA.', zh: '可筛选、可下载的活动记录，另有 PDPA 导出与删除。', ta: 'வடிகட்டிப் பதிவிறக்கக்கூடிய செயல்பாட்டுப் பதிவு, PDPA ஏற்றுமதி மற்றும் அழிப்புடன்.' } },
  ] satisfies { icon: IconName; h: Text; p: Text }[],
  devK: { en: 'For developers', ms: 'Untuk pembangun', zh: '开发者', ta: 'உருவாக்குநர்களுக்கு' },
  devH: { en: 'Connect the programs you already use', ms: 'Sambungkan program yang anda sudah guna', zh: '连接您已经在用的程序', ta: 'நீங்கள் ஏற்கனவே பயன்படுத்தும் நிரல்களை இணைக்கவும்' },
  devP: { en: 'Your website, your accounts or an AI tool can work with LARIS. The owner decides what each one may see, and can stop it at any time.', ms: 'Laman web, sistem akaun atau alat AI anda boleh berfungsi dengan LARIS. Pemilik menentukan apa yang setiap satu boleh lihat, dan boleh menghentikannya pada bila-bila masa.', zh: '您的网站、账务系统或 AI 工具都可以与 LARIS 配合使用。负责人决定每个程序能看到什么，并可随时停用。', ta: 'உங்கள் இணையதளம், கணக்கு நிரல் அல்லது AI கருவி LARIS உடன் இணைந்து செயல்படலாம். ஒவ்வொன்றும் எதைப் பார்க்கலாம் என்பதை உரிமையாளர் முடிவு செய்வார்; எப்போது வேண்டுமானாலும் நிறுத்தலாம்.' },
  dev: [
    { to: 'prices', h: { en: 'Show LARIS prices on your website', ms: 'Paparkan harga LARIS di laman web anda', zh: '在您的网站上显示 LARIS 价格', ta: 'உங்கள் இணையதளத்தில் LARIS விலைகளைக் காட்ட' } },
    { to: 'events', h: { en: 'Be told about new orders and payments', ms: 'Dimaklumkan tentang pesanan dan bayaran baharu', zh: '接收新订单和付款通知', ta: 'புதிய ஆர்டர்கள், கட்டணங்களை அறிய' } },
    { to: 'ai', h: { en: 'Let Claude or another AI tool look things up', ms: 'Benarkan Claude atau alat AI lain mencari maklumat', zh: '让 Claude 或其他 AI 工具查询信息', ta: 'Claude அல்லது வேறு AI கருவி தகவல் தேட அனுமதிக்க' } },
    { to: 'examples', h: { en: 'Copy a program that works', ms: 'Salin program yang berfungsi', zh: '复制可直接运行的示例程序', ta: 'இயங்கும் நிரலை நகலெடுக்க' } },
  ],
  devGo: { en: 'Open the developer pages', ms: 'Buka halaman pembangun', zh: '打开开发者页面', ta: 'உருவாக்குநர் பக்கங்களைத் திற' },
  devCode: { en: 'Ask for a price', ms: 'Minta harga', zh: '查询价格', ta: 'விலை கேட்க' },
  plansK: { en: 'Plans', ms: 'Pelan', zh: '方案', ta: 'திட்டங்கள்' },
  ctaH: { en: 'Find out how ready you are in two minutes.', ms: 'Ketahui tahap kesediaan anda dalam dua minit.', zh: '两分钟了解您的就绪程度。', ta: 'நீங்கள் எவ்வளவு தயார் என்று இரண்டு நிமிடத்தில் அறியுங்கள்.' },
  ctaP: { en: 'Open a free account and run the ten checks on your own records, or send /ready to our Telegram bot without signing up.', ms: 'Buka akaun percuma dan jalankan sepuluh semakan pada rekod anda, atau hantar /siap kepada bot Telegram kami tanpa mendaftar.', zh: '免费开户，用自己的记录跑完十项检查；或不注册，直接在 Telegram 向我们的机器人发送 /ready。', ta: 'இலவசக் கணக்கைத் திறந்து உங்கள் சொந்தப் பதிவுகளில் பத்துச் சோதனைகளை இயக்குங்கள், அல்லது பதிவு செய்யாமலே எங்கள் Telegram பாட்டுக்கு /ready அனுப்புங்கள்.' },
  exTag: { en: 'Example enquiry', ms: 'Contoh pertanyaan', zh: '询价示例', ta: 'மாதிரி விசாரணை' },
  exMsg: { en: '“Boss, 3 pcs 4×2 ft acrylic signboard, white LED, need by Friday.”', ms: '“Boss, 3 keping papan tanda akrilik 4×2 kaki, LED putih, perlu hari Jumaat.”', zh: '“老板，3 块 4×2 尺亚克力招牌，白色 LED，周五要。”', ta: '“முதலாளி, 4×2 அடி அக்ரிலிக் பெயர்ப்பலகை 3, வெள்ளை LED, வெள்ளிக்கிழமைக்குள் வேண்டும்.”' },
  exReading: { en: 'Reading the request…', ms: 'Membaca permintaan…', zh: '正在读取需求…', ta: 'கோரிக்கையைப் படிக்கிறது…' },
  exDraft: { en: 'Draft quote', ms: 'Draf sebut harga', zh: '报价草稿', ta: 'வரைவு மேற்கோள்' },
  exLine: { en: 'Acrylic signboard, LED × 3', ms: 'Papan tanda akrilik, LED × 3', zh: '亚克力招牌，LED × 3', ta: 'அக்ரிலிக் பெயர்ப்பலகை, LED × 3' },
  exMargin: { en: 'Margin 34%, above your 25% floor', ms: 'Margin 34%, melebihi lantai 25% anda', zh: '利润率 34%，高于您设定的 25% 下限', ta: 'லாப விகிதம் 34%, உங்கள் குறைந்தபட்சம் 25% ஐ விட அதிகம்' },
  exSgd: { en: 'Also shown in SGD at your rate', ms: 'Turut dipaparkan dalam SGD pada kadar anda', zh: '同时按您的汇率显示新元', ta: 'உங்கள் மாற்று விகிதத்தில் SGD யிலும் காட்டப்படும்' },
}

const reduced = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches

function useHealth() {
  const [up, setUp] = useState<boolean>()
  useEffect(() => {
    const c = new AbortController()
    fetch('/health', { signal: c.signal }).then(r => setUp(r.ok), () => { if (!c.signal.aborted) setUp(false) })
    return () => c.abort()
  }, [])
  return up
}

// A section that rises into place the first time it scrolls into view (the finished state shows straight away under reduced motion).
function Reveal({ children, className = '' }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const seen = useInView(ref, 0.12)
  return <div ref={ref} data-in={seen || reduced()} className={'lp-reveal ' + className}>{children}</div>
}

// What the price API takes and gives (src/api/public_api.py); the whole of it is on the developer pages.
const DEV_SAMPLE = `POST /api/v1/quote-price

{ "items": [
    { "recipe_key": "signboard_60x30",
      "qty": 2 } ] }


200 OK

{ "lines": [
    { "description": "Signboard 60 x 30 cm",
      "qty": "2",
      "unit_price": "85.00",
      "line_total": "170.00" } ],
  "total": "170.00",
  "currency": "RM" }`

function Head({ k, h, p, id }: { k: Text; h: Text; p?: Text; id: string }) {
  return <div className="max-w-3xl"><p className="lp-kicker">{t(k)}</p><h2 id={id} className="lp-sec-title mt-3 text-white">{t(h)}</h2>{p && <p className="mt-4 text-[17px] leading-relaxed text-white/80">{t(p)}</p>}</div>
}

// Chat to draft quote, looping: message arrives, "reading", the draft pops in, hold, again.
function QuoteDemo() {
  const [step, setStep] = useState(reduced() ? 3 : 0)
  useEffect(() => {
    if (reduced()) return
    const id = setInterval(() => setStep(s => (s >= 6 ? 0 : s + 1)), 1100)
    return () => clearInterval(id)
  }, [])
  return (
    <figure className="m-0 grid gap-3" aria-label={t(S.exTag)}>
      <div className="lp-glass min-h-44 p-5" aria-live="polite">
        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">{t(S.exTag)} · Telegram</p>
        <p className="lp-step mt-3 max-w-[85%] rounded-2xl rounded-tl-sm bg-[#e2f2fa] p-3 text-sm" data-on={step >= 1}>{t(S.exMsg)}</p>
        <p className="lp-step mt-3 flex items-center gap-2 text-sm text-muted" data-on={step === 2}><span className="lp-typing" aria-hidden><span /><span /><span /></span>{t(S.exReading)}</p>
      </div>
      <div className="lp-glass lp-step p-5" data-on={step >= 3}>
        <div className="flex items-center justify-between gap-2"><p className="font-semibold">{t(S.exDraft)}</p><span className="rounded-full bg-[#121417] px-3 py-1 text-xs font-semibold text-white">RM 1,260.00</span></div>
        <dl className="mt-3 grid grid-cols-[1fr_auto] gap-y-1 text-sm"><dt>{t(S.exLine)}</dt><dd className="text-right tabular-nums">RM 1,260.00</dd><dt className="text-muted">{t(S.exSgd)}</dt><dd className="text-right tabular-nums text-muted">≈ SGD 378</dd></dl>
        <p className="mt-3 flex items-center gap-2 text-sm font-medium text-[#1f7a55]"><Icon name="check" className="size-4" />{t(S.exMargin)}</p>
      </div>
      <figcaption className="text-xs text-white/70">{t(S.exNote)}</figcaption>
    </figure>
  )
}

export default function Landing({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const up = useHealth()
  const signedIn = !!getToken()
  useEffect(() => {  // #/welcome?at=features: from the Product menu
    const go = () => { const at = location.hash.split('?at=')[1]; if (at) document.getElementById(at)?.scrollIntoView() }
    go(); addEventListener('hashchange', go)
    return () => removeEventListener('hashchange', go)
  }, [])
  useEffect(() => { document.title = 'LARIS · ' + t(S.eyebrow) }, [lang])
  const sec = 'mx-auto w-full max-w-6xl scroll-mt-24 px-4 py-16 md:py-24'
  return (
    <div className="lp-page min-h-screen">
      <a href="#content" onClick={e => { e.preventDefault(); document.getElementById('content')?.focus() }} className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-full focus:bg-white focus:p-3 focus:text-black">Skip to content</a>
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="home" />

      <main id="content" tabIndex={-1} className="outline-none">
        <section className="relative isolate overflow-hidden" aria-labelledby="hero-h">
          <div aria-hidden className="lp-aurora" />
          <div className="mx-auto grid w-full max-w-6xl gap-12 px-4 pb-16 pt-10 md:pb-24 md:pt-16 lg:grid-cols-[1.15fr_0.85fr] lg:items-center">
            <div>
              <p className="lp-eyebrow lp-rise">{t(S.eyebrow)}</p>
              <h1 id="hero-h" className="lp-rise mt-6 text-[2.6rem] font-bold leading-[1.04] tracking-[-0.035em] md:text-[4.2rem]" style={{ '--d': 1 } as CSSProperties}>
                {t(S.h1a)} <span className="lp-shine">{t(S.h1b)}</span> {t(S.h1c)}
              </h1>
              <p className="lp-rise mt-6 max-w-xl text-[17px] leading-relaxed text-white/85 md:text-lg" style={{ '--d': 2 } as CSSProperties}>{t(S.lead)}</p>
              <div className="lp-rise mt-8 flex flex-wrap gap-3" style={{ '--d': 3 } as CSSProperties}>
                {signedIn
                  ? <a className="lp-btn lp-btn-white" href="#/home">{t(S.open)}<Icon name="right" className="size-4" /></a>
                  : <><a className="lp-btn lp-btn-white" href="#/register">{t(S.create)}<Icon name="right" className="size-4" /></a><a className="lp-btn lp-btn-ghost" href="#/login">{t(S.signIn)}</a></>}
                <a className="lp-btn lp-btn-ghost" href="#loop" onClick={e => { e.preventDefault(); document.getElementById('loop')?.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth' }) }}>{t(S.how)}</a>
              </div>
              <ul className="lp-rise mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-white/80" style={{ '--d': 4 } as CSSProperties}>
                {S.chips.map(c => <li key={c.en} className="flex items-center gap-1.5"><Icon name="check" className="size-4 text-[#3ee08f]" />{t(c)}</li>)}
                <li><span role="status"><a href="/status" className="flex items-center gap-1.5 text-white/80 underline-offset-4 hover:underline">
                  <span aria-hidden className={`size-2 rounded-full ${up ? 'bg-[#3ee08f]' : up === false ? 'bg-[#f5a524]' : 'bg-white/40'}`} />
                  {up === undefined ? t(S.statusWait) : up ? t(S.statusUp) : t(S.statusDown)}
                </a></span></li>
              </ul>
            </div>
            <div className="lp-rise" style={{ '--d': 3 } as CSSProperties}><ReadinessCard /></div>
          </div>
          <Ticker />
        </section>

        <FeatureTiles id="features-h" />

        <section id="zone" className={sec} aria-labelledby="map-h"><JohorMap /></section>

        <section id="loop" className={sec} aria-labelledby="loop-h">
          <Reveal><Head id="loop-h" k={S.loopK} h={S.loopH} p={S.loopP} /><LoopSteps /></Reveal>
        </section>

        <section id="quote" className={sec} aria-labelledby="quote-h">
          <Reveal className="grid gap-10 lg:grid-cols-[1fr_1fr] lg:items-center">
            <div>
              <Head id="quote-h" k={S.quoteK} h={S.quoteH} p={S.quoteP} />
              <ol className="mt-8 grid gap-4 sm:grid-cols-2">
                {S.steps.map((s, n) => (
                  <li key={s.icon} className="lp-dark-glass flex gap-3 p-4">
                    <span className="grid size-10 shrink-0 place-items-center rounded-full bg-white text-[#0b1b26]"><Icon name={s.icon} className="size-5" /></span>
                    <span><span className="block text-xs font-semibold text-white/60">0{n + 1}</span><span className="block font-semibold text-white">{t(s.h)}</span><span className="block text-sm text-white/75">{t(s.p)}</span></span>
                  </li>
                ))}
              </ol>
            </div>
            <QuoteDemo />
          </Reveal>
        </section>

        <section id="trade" className={sec} aria-labelledby="trade-h">
          <Reveal><Head id="trade-h" k={S.tradeK} h={S.tradeH} p={S.tradeP} /><div className="lp-glass mt-8 p-4 md:p-6">
            <TradeStory />
          </div></Reveal>
        </section>

        <section className={sec} aria-label={t(S.numK)}>
          <Reveal><p className="lp-kicker mb-8">{t(S.numK)}</p><Numbers /></Reveal>
        </section>

        <section id="trust" className={sec} aria-labelledby="trust-h">
          <Reveal><Head id="trust-h" k={S.trustK} h={S.trustH} />
            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {S.trust.map(p => (
                <div key={p.h.en} className="lp-glass-soft p-6">
                  <span className="grid size-11 place-items-center rounded-2xl bg-[#121417] text-white"><Icon name={p.icon} className="size-5" /></span>
                  <h3 className="mt-4 font-semibold">{t(p.h)}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted">{t(p.p)}</p>
                </div>
              ))}
            </div>
          </Reveal>
        </section>

        <section id="developers" className={sec} aria-labelledby="dev-h">
          <Reveal className="grid items-center gap-10 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
            <div>
              <Head id="dev-h" k={S.devK} h={S.devH} p={S.devP} />
              <ul className="lp-dev mt-8">{S.dev.map(d => <li key={d.to}><a href={`#/developers/${d.to}`}>{t(d.h)}<Icon name="right" className="size-5 shrink-0" /></a></li>)}</ul>
              <p className="mt-8"><a className="lp-btn lp-btn-white" href="#/developers">{t(S.devGo)}</a></p>
            </div>
            <div className="dev-code lp-dev-code"><div className="dev-code-top"><span className="py-3">{t(S.devCode)}</span></div>
              <pre tabIndex={0} aria-label={t(S.devCode)}><code>{DEV_SAMPLE}</code></pre></div>
          </Reveal>
        </section>

        <section id="plans" className={sec} aria-labelledby="plans-h">
          <Reveal><Head id="plans-h" k={S.plansK} h={PRICING_TEASER_TITLE} /><div className="lp-glass mt-8 p-6 md:p-8"><PricingTeaser /></div></Reveal>
        </section>

        <section className="mx-auto w-full max-w-6xl px-4 pb-20" aria-labelledby="cta-h">
          <Reveal><div className="lp-cta"><div className="px-6 py-12 text-center md:px-16 md:py-16">
            <h2 id="cta-h" className="lp-sec-title mx-auto max-w-2xl text-white">{t(S.ctaH)}</h2>
            <p className="mx-auto mt-4 max-w-xl text-white/80">{t(S.ctaP)}</p>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              {signedIn
                ? <a className="lp-btn lp-btn-white" href="#/home">{t(S.open)}<Icon name="right" className="size-4" /></a>
                : <><a className="lp-btn lp-btn-white" href="#/register">{t(S.create)}<Icon name="right" className="size-4" /></a><a className="lp-btn lp-btn-ghost" href="#/login">{t(S.signIn)}</a></>}
              <ContactUs className="lp-btn lp-btn-ghost" wrap="contents text-white/85 [&>span]:w-full" />
            </div>
          </div></div></Reveal>
        </section>
      </main>

      <SiteFooter dark={dark} />
    </div>
  )
}
