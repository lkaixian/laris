import { useEffect, useState } from 'react'
import { MOCK, api, getToken } from './api'
import type { License } from './api'
import { Icon } from './icons'
import { planName } from './PlanBadge'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { buyLink, planMove } from './planMove'
import type { Per, Region } from './planMove'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { ContactUs, Promised, SALES } from './ContactUs'

// Public pricing page (#/pricing). Works signed out.
// Prices in RM per business, monthly or yearly, for the plan keys the server knows (starter is sold as LARIS Lite; seats in src/license.py).
// Yearly is the monthly price with a zero added (ten months' price for twelve). The server bills from PRICE in src/license.py: change both (tests/test_billing.py compares them).
export const PRICE = { month: { starter: 39, standard: 89, pro: 169 }, year: { starter: 390, standard: 890, pro: 1690 } } as const
type Key = keyof typeof PRICE.month
export interface Slots { left: number; of: number }  // places on a plan (src/slots.py)

export const S = {
  navPricing: { en: 'Pricing', ms: 'Harga', zh: '价格', ta: 'விலை' },
  h1: { en: 'One price per business, not per quote', ms: 'Satu harga setiap perniagaan, bukan setiap sebut harga', zh: '按企业收费，不按报价次数', ta: 'ஒரு வணிகத்திற்கு ஒரு விலை, மேற்கோளுக்கு அல்ல' },
  lead: { en: 'Every plan has all the features. You pay for the number of people, higher monthly limits and, on Pro, priority support.', ms: 'Setiap pelan mempunyai semua ciri. Anda membayar untuk bilangan orang, had bulanan yang lebih tinggi dan, pada Pro, sokongan keutamaan.', zh: '每个套餐都包含全部功能。价格差别在于人数、更高的每月额度，以及 Pro 的优先支持。', ta: 'ஒவ்வொரு திட்டத்திலும் எல்லா அம்சங்களும் உள்ளன. ஆட்களின் எண்ணிக்கை, கூடுதல் மாத வரம்புகள், Pro-வில் முன்னுரிமை ஆதரவு ஆகியவற்றுக்கே கட்டணம்.' },
  forever: { en: 'no time limit', ms: 'tiada had masa', zh: '长期免费', ta: 'கால வரம்பு இல்லை' }, oneSeat: { en: '1 seat', ms: '1 tempat', zh: '1 个席位', ta: '1 பயனர்' },
  freeCta: { en: 'Start free', ms: 'Mula percuma', zh: '免费开始', ta: 'இலவசமாகத் தொடங்கு' }, freeHow: { en: 'Every new account starts on this plan.', ms: 'Setiap akaun baharu bermula dengan pelan ini.', zh: '每个新账户都从此套餐开始。', ta: 'ஒவ்வொரு புதிய கணக்கும் இந்தத் திட்டத்தில் தொடங்கும்.' },
  customH: { en: 'Need a custom plan?', ms: 'Perlukan pelan khas?', zh: '需要定制套餐？', ta: 'தனிப்பயன் திட்டம் தேவையா?' },
  indicative: { en: 'Prices in MYR, per business, before SST.', ms: 'Harga dalam MYR, setiap perniagaan, sebelum SST.', zh: '价格为每家企业的马币价格，未含 SST。', ta: 'விலைகள் MYR இல், ஒரு வணிகத்திற்கு, SST க்கு முன்.' },
  month: { en: '/ month', ms: '/ bulan', zh: '/ 月', ta: '/ மாதம்' }, year: { en: '/ year', ms: '/ tahun', zh: '/ 年', ta: '/ ஆண்டு' },
  billing: { en: 'Billing period', ms: 'Tempoh bil', zh: '计费周期', ta: 'கட்டணக் காலம்' }, monthly: { en: 'Monthly', ms: 'Bulanan', zh: '按月', ta: 'மாதம்' }, yearly: { en: 'Yearly', ms: 'Tahunan', zh: '按年', ta: 'ஆண்டு' },
  free2: { en: '2 months free', ms: '2 bulan percuma', zh: '送 2 个月', ta: '2 மாதம் இலவசம்' }, yearNote: { en: 'Yearly is ten months’ price for twelve.', ms: 'Tahunan ialah harga sepuluh bulan untuk dua belas bulan.', zh: '按年付款：付 10 个月的钱，用 12 个月。', ta: 'ஆண்டுக் கட்டணம்: பத்து மாத விலையில் பன்னிரண்டு மாதங்கள்.' },
  seats: (n: number | null): Text => n === null ? { en: 'Unlimited seats', ms: 'Tempat tanpa had', zh: '席位不限', ta: 'வரம்பற்ற இடங்கள்' } : { en: `${n} seats`, ms: `${n} tempat`, zh: `${n} 个席位`, ta: `${n} பயனர்கள்` },
  current: { en: 'Your current plan', ms: 'Pelan semasa anda', zh: '您当前的套餐', ta: 'உங்கள் தற்போதைய திட்டம்' },
  active: { en: 'Active plan', ms: 'Pelan aktif', zh: '当前套餐', ta: 'செயலில் உள்ள திட்டம்' },
  ended: { en: 'Your plan, not active', ms: 'Pelan anda, tidak aktif', zh: '您的套餐，未生效', ta: 'உங்கள் திட்டம், செயலில் இல்லை' },
  start: { en: 'Create an account', ms: 'Cipta akaun', zh: '创建账户', ta: 'கணக்கை உருவாக்கு' },
  plans: { en: 'Plans', ms: 'Pelan', zh: '套餐', ta: 'திட்டங்கள்' },
  byTalk: { en: 'On your own server. The price is agreed with you.', ms: 'Di pelayan anda sendiri. Harga dipersetujui bersama anda.', zh: '在您自己的服务器上运行，价格与您商定。', ta: 'உங்கள் சொந்தச் சேவையகத்தில். விலை உங்களுடன் பேசி முடிவு செய்யப்படும்.' },
  popular: { en: 'Most teams', ms: 'Kebanyakan pasukan', zh: '多数团队之选', ta: 'பெரும்பாலான குழுக்களுக்கு' },
  none: { en: 'Your business is not on a paid plan yet.', ms: 'Perniagaan anda belum mempunyai pelan berbayar.', zh: '您的企业尚未订阅付费套餐。', ta: 'உங்கள் வணிகம் இன்னும் கட்டணத் திட்டத்தில் இல்லை.' },
  more: { en: 'Several branches, or something of your own? Contact us for a custom plan.', ms: 'Beberapa cawangan, atau keperluan sendiri? Hubungi kami untuk pelan khas.', zh: '有多家分店或特殊需求？联系我们定制套餐。', ta: 'பல கிளைகள், அல்லது உங்களுக்கென ஒன்றா? தனிப்பயன் திட்டத்திற்கு எங்களைத் தொடர்பு கொள்ளுங்கள்.' },
  every: { en: 'In every plan, Free too', ms: 'Dalam setiap pelan, termasuk Percuma', zh: '每个套餐都有，包括免费套餐', ta: 'இலவசம் உட்பட ஒவ்வொரு திட்டத்திலும்' },
  statusH: { en: 'Service status', ms: 'Status perkhidmatan', zh: '服务状态', ta: 'சேவை நிலை' },
  up: { en: 'Service is up', ms: 'Perkhidmatan aktif', zh: '服务正常', ta: 'சேவை இயங்குகிறது' },
  down: { en: 'Service not reachable right now', ms: 'Perkhidmatan tidak dapat dicapai sekarang', zh: '服务暂时无法连接', ta: 'சேவையை இப்போது அணுக முடியவில்லை' },
  wait: { en: 'Checking service…', ms: 'Menyemak perkhidmatan…', zh: '正在检查服务…', ta: 'சேவையைச் சரிபார்க்கிறது…' },
  again: { en: 'Check again', ms: 'Semak semula', zh: '再检查一次', ta: 'மீண்டும் சரிபார்' },
  checked: { en: 'Last checked', ms: 'Disemak pada', zh: '上次检查', ta: 'கடைசியாகச் சரிபார்த்தது' },
  reply: { en: 'Response time', ms: 'Masa respons', zh: '响应时间', ta: 'பதிலளிக்கும் நேரம்' },
  statusNote: { en: 'This page asks the server whether it is running. It does not show details about any business.', ms: 'Halaman ini bertanya kepada pelayan sama ada ia berjalan. Ia tidak menunjukkan butiran mana-mana perniagaan.', zh: '本页只询问服务器是否在运行，不显示任何企业的信息。', ta: 'இந்தப் பக்கம் சேவையகம் இயங்குகிறதா என்று மட்டும் கேட்கிறது. எந்த வணிகத்தின் விவரங்களையும் காட்டாது.' },
}

// Monthly AI allowance per plan. Keep in step with PLANS in src/license.py (ai_month, photos_month, voice_month: minutes).
const AI_MONTH = { starter: [800, 300, 500], standard: [3000, 1200, 1500], pro: [8000, 2700, 3000] } as const
const aiLine = (k: Key): Text => { const [m, p] = AI_MONTH[k]; return { en: `${m.toLocaleString()} AI messages and ${p.toLocaleString()} photo reads a month`, ms: `${m.toLocaleString()} mesej AI dan ${p.toLocaleString()} bacaan foto sebulan`, zh: `每月 ${m.toLocaleString()} 次 AI 消息和 ${p.toLocaleString()} 次照片识别`, ta: `மாதம் ${m.toLocaleString()} AI செய்திகள், ${p.toLocaleString()} பட வாசிப்புகள்` } }
const voice = (min: number): Text => { const n = min.toLocaleString(); return { en: `${n} minutes of customers’ voice notes a month`, ms: `${n} minit nota suara pelanggan sebulan`, zh: `每月 ${n} 分钟客户语音留言`, ta: `மாதம் ${n} நிமிட வாடிக்கையாளர் குரல் பதிவுகள்` } }

// tools_month in src/license.py; Free has twice its AI messages (TOOLS_TIMES in src/ai_quota.py).
const TOOLS_MONTH: Record<Key, number> = { starter: 2000, standard: 10000, pro: 80000 }
const tools = (lookups: number): Text => { const n = lookups.toLocaleString(); return { en: `${n} lookups a month by your own AI tools (Claude, ChatGPT)`, ms: `${n} carian sebulan oleh alat AI anda sendiri (Claude, ChatGPT)`, zh: `您自己的 AI 工具（Claude、ChatGPT）每月可查询 ${n} 次`, ta: `உங்கள் சொந்த AI கருவிகளால் (Claude, ChatGPT) மாதம் ${n} தேடல்கள்` } }

// Half of the monthly number, as close_month in src/ai_quota.py.
const kept = (photos: number): Text => { const n = Math.floor(photos / 2).toLocaleString(); return { en: `Unused photo reads are saved, up to ${n}`, ms: `Bacaan foto yang tidak digunakan disimpan, sehingga ${n}`, zh: `未用完的照片识别次数可保留，最多 ${n} 次`, ta: `பயன்படுத்தாத படம் வாசிப்புகள் சேமிக்கப்படும், ${n} வரை` } }
// Keep in step with PLANS['free'] in src/license.py.
const room = (n: string): Text => ({ en: `${n} of storage for your records and photos`, ms: `${n} storan untuk rekod dan foto anda`, zh: `${n} 存储空间，用于记录和照片`, ta: `பதிவுகளுக்கும் படங்களுக்கும் ${n} சேமிப்பகம்` })  // storage_mb in src/license.py
export const FREE_PTS: Text[] = [
  { en: '20 quotes sent a month', ms: '20 sebut harga dihantar sebulan', zh: '每月可发送 20 份报价', ta: 'மாதம் 20 மேற்கோள்கள் அனுப்பலாம்' },
  { en: '100 AI messages and 10 photo reads a month', ms: '100 mesej AI dan 10 bacaan foto sebulan', zh: '每月 100 次 AI 消息和 10 次照片识别', ta: 'மாதம் 100 AI செய்திகள், 10 பட வாசிப்புகள்' },
  voice(20),
  tools(200),
  kept(10),
  room('100 MB'),
  { en: 'Online shop, or your own website of one page', ms: 'Kedai dalam talian, atau laman web sendiri satu halaman', zh: '网上店面，或自己的单页网站', ta: 'ஆன்லைன் கடை, அல்லது ஒரு பக்கச் சொந்த இணையதளம்' },
  { en: 'No card needed', ms: 'Tiada kad diperlukan', zh: '无需银行卡', ta: 'அட்டை தேவையில்லை' },
]

const NO_LIMIT: Text = { en: 'No limit on quotes sent', ms: 'Tiada had sebut harga dihantar', zh: '发送报价数量不限', ta: 'அனுப்பும் மேற்கோள்களுக்கு வரம்பு இல்லை' }
const pts = (k: Key, gb: string): Text[] => [aiLine(k), voice(AI_MONTH[k][2]), tools(TOOLS_MONTH[k]), kept(AI_MONTH[k][1]), room(gb), NO_LIMIT]
// Only what really differs. No feature is held back by plan; the desk lists Pro first (src/api/tickets.py).
export const PLANS: { key: Key; name: string; seats: number | null; pop?: boolean; pts: Text[] }[] = [
  { key: 'starter', name: 'LARIS Lite', seats: 3, pts: pts('starter', '1 GB') },
  { key: 'standard', name: 'LARIS Standard', seats: 15, pop: true, pts: pts('standard', '3 GB') },
  { key: 'pro', name: 'LARIS Pro', seats: null, pts: [...pts('pro', '5 GB'),
    { en: 'Priority support: we answer you first', ms: 'Sokongan keutamaan: kami menjawab anda dahulu', zh: '优先支持：我们先答复您', ta: 'முன்னுரிமை ஆதரவு: உங்களுக்கு முதலில் பதிலளிப்போம்' }] },
]
const EVERY: Text[] = [
  { en: 'Quote from Telegram text and voice notes', ms: 'Sebut harga dari teks dan nota suara Telegram', zh: '用 Telegram 文字和语音报价', ta: 'Telegram உரை, குரல் செய்திகளிலிருந்து மேற்கோள்' },
  { en: 'Rules pricing with your margin floor', ms: 'Harga ikut peraturan dengan lantai margin anda', zh: '规则定价，守住您的最低利润率', ta: 'உங்கள் குறைந்தபட்ச லாபத்துடன் விதிகளின்படி விலை' },
  { en: 'Quote tracker and follow-ups', ms: 'Penjejak sebut harga dan tindakan susulan', zh: '报价追踪与跟进', ta: 'மேற்கோள் கண்காணிப்பும் பின்தொடர்தலும்' },
  { en: 'PDF, XLSX and CSV export', ms: 'Eksport PDF, XLSX dan CSV', zh: '导出 PDF、XLSX、CSV', ta: 'PDF, XLSX, CSV ஏற்றுமதி' },
  { en: 'Roles and permissions per staff member', ms: 'Peranan dan kebenaran bagi setiap staf', zh: '按员工设定角色与权限', ta: 'ஒவ்வொரு ஊழியருக்கும் பங்குகளும் அனுமதிகளும்' },
  { en: 'Activity log with CSV and PDF download', ms: 'Log aktiviti dengan muat turun CSV dan PDF', zh: '活动记录，可下载 CSV 与 PDF', ta: 'CSV, PDF பதிவிறக்கத்துடன் செயல்பாட்டுப் பதிவு' },
  { en: 'Job board from accepted quotes', ms: 'Papan kerja daripada sebut harga diterima', zh: '由已接受报价生成工作看板', ta: 'ஏற்கப்பட்ட மேற்கோள்களிலிருந்து வேலைப் பலகை' },
  { en: 'Catalog photos and price list import', ms: 'Foto katalog dan import senarai harga', zh: '目录照片与价目表导入', ta: 'பட்டியல் படங்களும் விலைப்பட்டியல் இறக்குமதியும்' },
  { en: 'Suppliers: directory, price comparison, contracts', ms: 'Pembekal: direktori, perbandingan harga, kontrak', zh: '供应商：名录、比价、合同', ta: 'சப்ளையர்கள்: அடைவு, விலை ஒப்பீடு, ஒப்பந்தங்கள்' },
  { en: 'API access for your own systems', ms: 'Akses API untuk sistem anda sendiri', zh: '为您自己的系统开放 API', ta: 'உங்கள் சொந்த மென்பொருள்களுக்கு API அணுகல்' },
  { en: 'Ask LARIS assistant', ms: 'Pembantu Tanya LARIS', zh: '问 LARIS 助手', ta: 'LARIS உதவியாளர்' },
]
export function EveryPlan() {
  return (
    <section aria-labelledby="every" className="card my-4">
      <h2 id="every" className="text-lg font-semibold">{t(S.every)}</h2>
      <ul className="mt-2 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2 lg:grid-cols-3">{EVERY.map(x => <li key={x.en} className="flex items-start gap-2"><Icon name="check" className="mt-0.5 size-4 shrink-0 text-accent" />{t(x)}</li>)}</ul>
    </section>
  )
}


// LARIS Enterprise: the customer runs the server, the web page and the backups (docs/ENTERPRISE.md). No price is shown: it is by agreement.
export const ENT = {
  h: { en: 'LARIS Enterprise: run it on your own server', ms: 'LARIS Enterprise: jalankan di pelayan anda sendiri', zh: 'LARIS Enterprise：在您自己的服务器上运行', ta: 'LARIS Enterprise: உங்கள் சொந்த சேவையகத்தில் இயக்குங்கள்' },
  lead: { en: 'For a business that wants its own server, its own web address and its own backups. It is the same LARIS, installed with one file or one command; only the licence check talks to us.', ms: 'Untuk perniagaan yang mahu pelayan, alamat web dan sandaran sendiri. Ia LARIS yang sama, dipasang dengan satu fail atau satu arahan; hanya semakan lesen yang berhubung dengan kami.', zh: '适合想要自己的服务器、自己的网址和自己的备份的企业。它就是同一个 LARIS，一个文件或一条命令即可安装；只有许可证检查会与我们联系。', ta: 'தங்கள் சொந்த சேவையகம், சொந்த இணைய முகவரி, சொந்த காப்புப்பிரதி வேண்டும் வணிகங்களுக்கு. இது அதே LARIS, ஒரே கோப்பிலோ ஒரே கட்டளையிலோ நிறுவப்படும்; உரிமச் சரிபார்ப்பு மட்டுமே எங்களுடன் தொடர்புகொள்ளும்.' },
  pts: [
    { en: 'Your server, your web page and your own domain', ms: 'Pelayan anda, halaman web anda dan domain anda sendiri', zh: '您的服务器、网页和自有域名', ta: 'உங்கள் சேவையகம், இணையப் பக்கம், சொந்த டொமைன்' },
    { en: 'No limit on people, or on lookups by your own AI tools', ms: 'Tiada had bilangan orang atau carian oleh alat AI anda sendiri', zh: '人数不限，自有 AI 工具的查询次数也不限', ta: 'ஆட்களுக்கும், உங்கள் சொந்த AI கருவிகளின் தேடல்களுக்கும் வரம்பு இல்லை' },
    { en: 'Your own encrypted backups, in a bucket you own', ms: 'Sandaran disulitkan anda sendiri, dalam baldi milik anda', zh: '加密备份保存在您自己的存储桶', ta: 'உங்கள் சொந்தக் கூடையில் மறையாக்கப்பட்ட காப்புப்பிரதி' },
    { en: 'Install, update, roll back and remove with one tool', ms: 'Pasang, kemas kini, undur dan buang dengan satu alat', zh: '一个工具完成安装、更新、回滚和卸载', ta: 'ஒரே கருவியில் நிறுவல், புதுப்பிப்பு, பின்னோக்கு, நீக்கம்' },
    { en: 'A built-in check that says what is wrong and how to fix it', ms: 'Semakan terbina dalam yang memberitahu apa yang salah dan cara membetulkannya', zh: '内置检查，告诉您问题所在及修复方法', ta: 'என்ன தவறு, எப்படிச் சரிசெய்வது என்று சொல்லும் உள்ளமைந்த சோதனை' },
    { en: 'Keeps working for 14 days if our licence service cannot be reached; a fully offline key is possible', ms: 'Terus berfungsi 14 hari jika perkhidmatan lesen kami tidak dapat dihubungi; kunci luar talian sepenuhnya boleh diatur', zh: '若无法连接我们的许可证服务，仍可继续使用 14 天；也可使用完全离线的密钥', ta: 'எங்கள் உரிமச் சேவையை அடைய முடியாவிட்டால் 14 நாட்கள் தொடர்ந்து இயங்கும்; முழுமையாக இணையமற்ற விசையும் சாத்தியம்' },
    { en: 'All the features of the hosted LARIS', ms: 'Semua ciri LARIS yang dihos', zh: '具备托管版 LARIS 的全部功能', ta: 'ஹோஸ்ட் செய்யப்பட்ட LARIS இன் அனைத்து அம்சங்களும்' },
  ] as Text[],
  cta: { en: 'See LARIS Enterprise', ms: 'Lihat LARIS Enterprise', zh: '了解 LARIS Enterprise', ta: 'LARIS Enterprise ஐப் பாருங்கள்' },
}

/** "3 of 16 places left", or that the plan is full. Nothing when the plan has no limit set. */
export function Places({ s }: { s?: Slots }) {
  useLang()
  if (!s) return null
  return <span className={`block text-sm font-semibold ${s.left ? 'text-accent' : 'text-warn'}`}>{s.left
    ? t({ en: `${s.left} of ${s.of} places left`, ms: `${s.left} daripada ${s.of} tempat masih ada`, zh: `剩余 ${s.left} / ${s.of} 个名额`, ta: `${s.of} இடங்களில் ${s.left} மீதம்` })
    : t({ en: `Full: all ${s.of} places are taken`, ms: `Penuh: semua ${s.of} tempat telah diambil`, zh: `已满：${s.of} 个名额均已用完`, ta: `நிரம்பியது: ${s.of} இடங்களும் எடுக்கப்பட்டன` })}</span>
}

// The plan you are on (green) and the one you are choosing (blue), in colour and in words. ocean.css .plan-now, .plan-pick
export const planLook = (now: boolean, pick: boolean) => `${now ? 'plan-now' : ''} ${pick ? 'plan-pick' : ''}`
export function PlanTags({ now, live, pick }: { now: boolean; live: boolean; pick: boolean }) {
  return now || pick ? <span className="mb-2 flex flex-wrap gap-1.5">
    {now && <span className="plan-tag plan-tag-now">{t(live ? S.active : S.ended)}</span>}
    {pick && <span className="plan-tag plan-tag-pick">{t({ en: 'Selected', ms: 'Dipilih', zh: '已选', ta: 'தேர்ந்தெடுக்கப்பட்டது' })}</span>}
  </span> : null
}

// The one label for the button on a card and the title of the checkout page.
export const goLabel = (cur: string | null | undefined, key: string): Text => {
  const n = SHORT[key] ?? key
  return { now: { en: 'Renew or change', ms: 'Perbaharui atau ubah', zh: '续期或更改', ta: 'புதுப்பி அல்லது மாற்று' },
    up: { en: `Upgrade to ${n}`, ms: `Naik taraf ke ${n}`, zh: `升级到 ${n}`, ta: `${n}-க்கு மேம்படுத்து` },
    down: { en: `Downgrade to ${n}`, ms: `Turun taraf ke ${n}`, zh: `降级到 ${n}`, ta: `${n}-க்குத் தரமிறக்கு` },
    choose: { en: `Choose ${n}`, ms: `Pilih ${n}`, zh: `选择 ${n}`, ta: `${n}-ஐத் தேர்ந்தெடு` } }[planMove(cur, key)]
}
const SHORT: Record<string, string> = { free: 'Free', starter: 'Lite', standard: 'Standard', pro: 'Pro', enterprise: 'Enterprise' }
export const planPts = (k: string) => k === 'free' ? FREE_PTS : PLANS.find(p => p.key === k)?.pts ?? ENT.pts

function Switch<K extends string>({ label, value, set, options }: { label: string; value: K; set: (k: K) => void; options: [K, Text, Text?][] }) {
  const n = options.length
  return (
    <div role="radiogroup" aria-label={label} className="relative inline-grid rounded-full border border-hairline bg-surface p-1" style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
      <span aria-hidden className="absolute inset-y-1 left-1 rounded-full bg-accent shadow-1 transition-transform duration-300 ease-out" style={{ width: `calc((100% - 0.5rem) / ${n})`, transform: `translateX(${options.findIndex(o => o[0] === value) * 100}%)` }} />
      {options.map(([k, name, extra]) => (
        <button key={k} type="button" role="radio" aria-checked={value === k} onClick={() => set(k)}
          className={`relative z-10 min-h-11 cursor-pointer whitespace-nowrap rounded-full px-4 text-sm font-semibold transition-colors duration-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent sm:px-5 ${value === k ? 'text-on-accent' : 'text-muted hover:text-ink'}`}>
          {t(name)}{extra && <span className={`ml-2 text-xs max-sm:ml-0 max-sm:block ${value === k ? 'opacity-90' : 'text-accent'}`}>{t(extra)}</span>}
        </button>))}
    </div>
  )
}
const REGIONS: [Region, Text][] = [['my', { en: 'Malaysia', ms: 'Malaysia', zh: '马来西亚', ta: 'மலேசியா' }], ['sg', { en: 'Singapore', ms: 'Singapura', zh: '新加坡', ta: 'சிங்கப்பூர்' }], ['global', { en: 'Global', ms: 'Global', zh: '全球', ta: 'உலகளவில்' }]]
export function PlanSwitches({ per, setPer, region, setRegion }: { per: Per; setPer: (p: Per) => void; region: Region; setRegion: (r: Region) => void }) {
  useLang()
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Switch label={t({ en: 'Where your business is', ms: 'Lokasi perniagaan anda', zh: '您的企业所在地', ta: 'உங்கள் வணிகம் உள்ள இடம்' })} value={region} set={setRegion} options={REGIONS} />
      {region === 'my' ? <Switch label={t(S.billing)} value={per} set={setPer} options={[['month', S.monthly], ['year', S.yearly, S.free2]]} />
        : <p role="status" className="text-sm text-muted">{t({ en: 'Tell us about your business and we agree a price with you.', ms: 'Ceritakan tentang perniagaan anda dan kami persetujui harga bersama anda.', zh: '告诉我们您的企业情况，我们与您商定价格。', ta: 'உங்கள் வணிகத்தைப் பற்றிச் சொல்லுங்கள், விலையை உங்களுடன் பேசி முடிவு செய்வோம்.' })}</p>}
    </div>
  )
}

export const TALK: Text = { en: 'Talk to sales', ms: 'Bincang dengan jualan', zh: '联系销售', ta: 'விற்பனைக் குழுவிடம் பேசுங்கள்' }

/** The plan cards of the pricing page and of Get a licence. Signed in, a click on a card selects it and the bar below goes on to its checkout; the link inside goes there at once. */
export function PlanTiles({ per, region = 'my', cur, live = false, pick: first, onPick, slots, signedIn = true, enterprise }: { per: Per; region?: Region; cur?: string | null; live?: boolean; pick?: string; onPick?: (k: string) => void; slots?: Record<string, Slots>; signedIn?: boolean; enterprise?: boolean }) {
  useLang()
  const [pick, setPick] = useState(first)
  const linkOf = (k: string) => {
    const p = PLANS.find(x => x.key === k), talk = k === 'enterprise' || (!!p && region !== 'my')  // no price to show: agreed with us
    if (!signedIn) return talk ? `mailto:${SALES}?subject=${encodeURIComponent(`LARIS ${SHORT[k]} (${region.toUpperCase()})`)}` : '#/register'
    return (cur !== k && slots?.[k]?.left === 0) || (cur === k && k === 'free') ? null : buyLink(k, p && !talk ? per : 'month', p ? region : 'my')
  }
  const go = signedIn && pick ? linkOf(pick) : null, chosen = PLANS.find(p => p.key === pick)
  return (<>
    <ul aria-label={t(S.plans)} className="mt-6 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      {['free', ...PLANS.map(p => p.key), ...(enterprise ? ['enterprise'] : [])].map(k => {
        const p = PLANS.find(x => x.key === k), mine = cur === k, wide = k === 'enterprise', pop = !!p?.pop && pick !== k && !PLANS.some(x => x.key === cur)
        const talk = wide || (!!p && region !== 'my')  // no price to show: agreed with us
        const href = linkOf(k)
        return (
          <li key={k} className={`card relative flex flex-col ${planLook(mine, pick === k)} ${pop ? 'picked' : ''} ${href ? 'plan-tile' : ''} ${wide ? 'md:col-span-2 lg:col-span-4' : ''}`}
            onClick={e => { if (!href || (e.target as HTMLElement).closest('a')) return; if (signedIn) { setPick(k); onPick?.(k) } else location.href = href }}>
            {pop && <span className="badge absolute -top-3 right-4 bg-surface">{t(S.popular)}</span>}
            <PlanTags now={mine} live={live} pick={pick === k} />
            <h2 className="text-lg font-semibold">LARIS {SHORT[k]}</h2>
            {p && talk ? <p className="mt-2 text-xl font-semibold">{t({ en: 'Price on request', ms: 'Harga atas permintaan', zh: '价格面议', ta: 'விலை கேட்டறியவும்' })}</p>
              : p ? <p className="mt-2"><span key={per} className="price-swap inline-block text-3xl font-bold tabular-nums">RM {PRICE[per][p.key].toLocaleString('en-MY')}</span> <span className="text-muted">{t(per === 'month' ? S.month : S.year)}</span></p>
              : k === 'free' ? <p className="mt-2"><span className="inline-block text-3xl font-bold tabular-nums">RM 0</span> <span className="text-muted">{t(S.forever)}</span></p>
              : <p className="mt-1 text-sm text-muted">{t(S.byTalk)}</p>}
            {p && !talk && per === 'year' && <p className="mt-1 text-xs text-accent">{t(S.yearNote)}</p>}
            {!wide && <p className="mt-1 text-sm font-semibold text-accent">{t(p ? S.seats(p.seats) : S.oneSeat)}</p>}
            {slots?.[k] ? <Places s={slots[k]} /> : wide && slots && Object.keys(slots).length > 0 && <p className="text-sm font-semibold text-accent">{t({ en: 'No limit on places', ms: 'Tiada had tempat', zh: '名额不限', ta: 'இடங்களுக்கு வரம்பு இல்லை' })}</p>}
            <ul className={`mt-4 grid gap-2 text-sm ${wide ? 'sm:grid-cols-2 lg:grid-cols-3' : ''}`}>
              {planPts(k).map(x => <li key={x.en} className="flex items-start gap-2"><Icon name="check" className="mt-0.5 size-4 shrink-0 text-accent" />{t(x)}</li>)}
            </ul>
            {(href || mine) && <div className="mt-auto pt-6">
              {k === 'free' && !signedIn && <p className="mb-2 text-xs text-muted">{t(S.freeHow)}</p>}
              {href ? <a className={`btn min-h-11 ${wide ? '' : 'w-full'} ${planMove(cur, k) === 'up' || !signedIn ? 'btn-primary' : ''}`} href={href}>{talk ? <>{t(TALK)}<span aria-hidden className="ml-1.5">›</span></> : t(!signedIn ? k === 'free' ? S.freeCta : S.start : goLabel(cur, k))}</a>
                : <p className="flex min-h-11 items-center justify-center text-sm font-semibold">{t(live ? S.active : S.ended)}</p>}
            </div>}
          </li>)
      })}
    </ul>
    <div role="status" className="sticky bottom-3 z-20 mt-4">{go && <div className="card plan-pick flex flex-wrap items-center justify-between gap-x-4 gap-y-2 max-sm:pr-20 sm:mr-24">
      <p><span className="text-sm">{t({ en: 'Selected', ms: 'Dipilih', zh: '已选择', ta: 'தேர்ந்தெடுத்தது' })}:</span> <b>LARIS {SHORT[pick!]}</b>{chosen && region === 'my' && <span className="tabular-nums"> · RM {PRICE[per][chosen.key].toLocaleString('en-MY')} {t(per === 'month' ? S.month : S.year)}</span>}</p>
      <a className="btn btn-primary min-h-11" href={go}>{pick === 'enterprise' || (chosen && region !== 'my') ? t(TALK) : t({ en: 'Continue to checkout', ms: 'Teruskan ke pembayaran', zh: '前往结账', ta: 'கட்டணப் பக்கத்துக்குச் செல்' })}</a>
    </div>}</div>
  </>)
}

// How many places each plan has left: GET /api/license/plans, open to everybody. Nothing shows until it answers.
export function usePlaces() {
  const [s, set] = useState<Record<string, Slots>>()
  useEffect(() => { void api<{ plans: { key: string; slots?: Slots }[] }>('GET', '/license/plans', undefined, { quiet: true }).then(r => set(Object.fromEntries(r.plans.flatMap(p => p.slots ? [[p.key, p.slots]] : []))), () => undefined) }, [])
  return s
}

type Props = { dark: boolean; setDark: (d: boolean) => void }

export function Pricing({ dark, setDark }: Props) {
  useLang()
  const [lic, setLic] = useState<License | null>()  // undefined: not asked yet or signed out, null: asked and failed
  const signedIn = !!getToken() || MOCK
  useEffect(() => {
    document.title = 'LARIS · ' + t(S.navPricing)
    if (signedIn) api<License>('GET', '/license').then(setLic, () => setLic(null))
  }, [signedIn])
  const [per, setPer] = useState<Per>('month')
  const [region, setRegion] = useState<Region>('my')
  const cur = lic?.plan ?? null
  const slots = usePlaces()
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="pricing" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl px-4 py-12 outline-none md:py-16">
        <h1 className="text-3xl font-bold md:text-4xl">{t(S.h1)}</h1>
        <p className="mt-4 max-w-2xl text-md text-muted">{t(S.lead)}</p>
        <div className="mt-6"><PlanSwitches per={per} setPer={setPer} region={region} setRegion={setRegion} /></div>
        {region !== 'my' && !signedIn && <div className="mt-4"><ContactUs subject={`LARIS (${region.toUpperCase()})`} label={TALK} wrap="flex flex-wrap items-center gap-x-5" /></div>}
        {signedIn && lic && !PLANS.some(p => p.key === cur) && cur !== 'free' && <p role="status" className="card mt-6 text-sm">{cur ? <>{t(S.current)}: <b>{planName(cur, lic.custom)}</b></> : t(S.none)}</p>}
        <PlanTiles per={per} region={region} cur={cur} live={!!lic && !lic.read_only} slots={slots} signedIn={signedIn} />
        <EveryPlan />
        <Promised className="mt-6 max-w-3xl text-sm" />
        {region === 'my' && <p className="mt-6 text-sm text-muted">{t(S.indicative)}</p>}
        <section aria-labelledby="ent" className="card mt-8 grid gap-4 p-5 md:grid-cols-[1fr_auto] md:p-6">
          <div className="grid gap-2">
            <h2 id="ent" className="text-xl font-bold">{t(ENT.h)}</h2>
            <p className="max-w-3xl text-sm text-muted">{t(ENT.lead)}</p>
            <ul className="mt-1 grid gap-1 text-sm md:grid-cols-2">{ENT.pts.map((p, i) => <li key={i} className="flex gap-2"><span aria-hidden>•</span><span>{t(p)}</span></li>)}</ul>
          </div>
          <div className="grid content-start gap-2">
            <a className="btn btn-primary min-h-11" href="#/enterprise">{t(ENT.cta)}</a>
          </div>
        </section>
        <section aria-labelledby="custom" className="card mt-8 flex flex-wrap items-center justify-between gap-4 border-2 border-accent p-5 md:p-6">
          <div className="grid gap-1">
            <h2 id="custom" className="text-xl font-bold">{t(S.customH)}</h2>
            <p className="max-w-2xl text-sm text-muted">{t(S.more)}</p>
            <p className="text-sm font-semibold break-all">{SALES}</p>
          </div>
          <ContactUs subject="LARIS custom plan" />
        </section>
      </main>
      <SiteFooter dark={dark} />
    </div>
  )
}
