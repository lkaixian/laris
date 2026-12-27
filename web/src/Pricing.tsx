import { useEffect, useState } from 'react'
import { MOCK, api, getToken } from './api'
import type { License } from './api'
import { Icon } from './icons'
import { planName } from './PlanBadge'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { ContactUs, SALES } from './ContactUs'

// Public pricing page (#/pricing). Works signed out.
// Prices in RM per business, monthly or yearly, for the plan keys the server knows (starter is sold as LARIS Lite; seats in src/license.py).
// Yearly is the monthly price with a zero added (ten months' price for twelve). The server bills from PRICE in src/license.py: change both (tests/test_billing.py compares them).
export const PRICE = { month: { starter: 59, standard: 189, pro: 499 }, year: { starter: 590, standard: 1890, pro: 4990 } } as const
type Key = keyof typeof PRICE.month
type Per = keyof typeof PRICE

export const S = {
  navPricing: { en: 'Pricing', ms: 'Harga', zh: '价格' },
  h1: { en: 'One price per business, not per quote', ms: 'Satu harga setiap perniagaan, bukan setiap sebut harga', zh: '按企业收费，不按报价次数' },
  lead: { en: 'Every plan has all the features. You pay for the number of people, higher monthly limits and, on Pro, priority support.', ms: 'Setiap pelan mempunyai semua ciri. Anda membayar untuk bilangan orang, had bulanan yang lebih tinggi dan, pada Pro, sokongan keutamaan.', zh: '每个套餐都包含全部功能。价格差别在于人数、更高的每月额度，以及 Pro 的优先支持。', ta: 'ஒவ்வொரு திட்டத்திலும் எல்லா அம்சங்களும் உள்ளன. ஆட்களின் எண்ணிக்கை, கூடுதல் மாத வரம்புகள், Pro-வில் முன்னுரிமை ஆதரவு ஆகியவற்றுக்கே கட்டணம்.' },
  forever: { en: 'no time limit', ms: 'tiada had masa', zh: '长期免费' }, oneSeat: { en: '1 seat', ms: '1 tempat', zh: '1 个席位' },
  freeCta: { en: 'Start free', ms: 'Mula percuma', zh: '免费开始', ta: 'இலவசமாகத் தொடங்கு' }, freeHow: { en: 'Every new account starts on this plan.', ms: 'Setiap akaun baharu bermula dengan pelan ini.', zh: '每个新账户都从此套餐开始。', ta: 'ஒவ்வொரு புதிய கணக்கும் இந்தத் திட்டத்தில் தொடங்கும்.' },
  customH: { en: 'Need a custom plan?', ms: 'Perlukan pelan khas?', zh: '需要定制套餐？' },
  indicative: { en: 'Prices in MYR, per business, before SST.', ms: 'Harga dalam MYR, setiap perniagaan, sebelum SST.', zh: '价格为每家企业的马币价格，未含 SST。' },
  month: { en: '/ month', ms: '/ bulan', zh: '/ 月' }, year: { en: '/ year', ms: '/ tahun', zh: '/ 年' },
  billing: { en: 'Billing period', ms: 'Tempoh bil', zh: '计费周期' }, monthly: { en: 'Monthly', ms: 'Bulanan', zh: '按月' }, yearly: { en: 'Yearly', ms: 'Tahunan', zh: '按年' },
  free2: { en: '2 months free', ms: '2 bulan percuma', zh: '送 2 个月' }, yearNote: { en: 'Yearly is ten months’ price for twelve.', ms: 'Tahunan ialah harga sepuluh bulan untuk dua belas bulan.', zh: '按年付款：付 10 个月的钱，用 12 个月。' },
  seats: (n: number): Text => ({ en: `${n} seats`, ms: `${n} tempat`, zh: `${n} 个席位` }),
  current: { en: 'Your current plan', ms: 'Pelan semasa anda', zh: '您当前的套餐' },
  upgrade: { en: 'Upgrade to this plan', ms: 'Naik taraf ke pelan ini', zh: '升级到此套餐' },
  downgrade: { en: 'Switch to this plan', ms: 'Tukar ke pelan ini', zh: '改用此套餐' },
  choose: { en: 'Choose this plan', ms: 'Pilih pelan ini', zh: '选择此套餐' },
  start: { en: 'Create an account', ms: 'Cipta akaun', zh: '创建账户' },
  popular: { en: 'Most teams', ms: 'Kebanyakan pasukan', zh: '多数团队之选' },
  none: { en: 'Your business is not on a paid plan yet.', ms: 'Perniagaan anda belum mempunyai pelan berbayar.', zh: '您的企业尚未订阅付费套餐。' },
  more: { en: 'Need more than 25 seats, or several branches? Contact us for a custom plan.', ms: 'Perlukan lebih 25 tempat, atau beberapa cawangan? Hubungi kami untuk pelan khas.', zh: '需要超过 25 个席位或多家分店？联系我们定制套餐。' },
  every: { en: 'In every plan, Free too', ms: 'Dalam setiap pelan, termasuk Percuma', zh: '每个套餐都有，包括免费套餐', ta: 'இலவசம் உட்பட ஒவ்வொரு திட்டத்திலும்' },
  statusH: { en: 'Service status', ms: 'Status perkhidmatan', zh: '服务状态' },
  up: { en: 'Service is up', ms: 'Perkhidmatan aktif', zh: '服务正常' },
  down: { en: 'Service not reachable right now', ms: 'Perkhidmatan tidak dapat dicapai sekarang', zh: '服务暂时无法连接' },
  wait: { en: 'Checking service…', ms: 'Menyemak perkhidmatan…', zh: '正在检查服务…' },
  again: { en: 'Check again', ms: 'Semak semula', zh: '再检查一次' },
  checked: { en: 'Last checked', ms: 'Disemak pada', zh: '上次检查' },
  reply: { en: 'Response time', ms: 'Masa respons', zh: '响应时间' },
  statusNote: { en: 'This page asks the server whether it is running. It does not show details about any business.', ms: 'Halaman ini bertanya kepada pelayan sama ada ia berjalan. Ia tidak menunjukkan butiran mana-mana perniagaan.', zh: '本页只询问服务器是否在运行，不显示任何企业的信息。' },
}

// Monthly AI allowance per plan. Keep in step with PLANS in src/license.py (ai_month, photos_month).
const AI_MONTH = { starter: [800, 300], standard: [3000, 1500], pro: [10000, 5000] } as const
const aiLine = (k: Key): Text => { const [m, p] = AI_MONTH[k]; return { en: `${m.toLocaleString()} AI messages and ${p.toLocaleString()} photo reads a month`, ms: `${m.toLocaleString()} mesej AI dan ${p.toLocaleString()} bacaan foto sebulan`, zh: `每月 ${m.toLocaleString()} 次 AI 消息和 ${p.toLocaleString()} 次照片识别` } }

// TOOLS_TIMES in src/ai_quota.py: twice the AI messages.
const tools = (ai: number): Text => { const n = (ai * 2).toLocaleString(); return { en: `${n} lookups a month by your own AI tools (Claude, ChatGPT)`, ms: `${n} carian sebulan oleh alat AI anda sendiri (Claude, ChatGPT)`, zh: `您自己的 AI 工具（Claude、ChatGPT）每月可查询 ${n} 次`, ta: `உங்கள் சொந்த AI கருவிகளால் (Claude, ChatGPT) மாதம் ${n} தேடல்கள்` } }

// Half of the monthly number, as close_month in src/ai_quota.py.
const kept = (photos: number): Text => { const n = Math.floor(photos / 2).toLocaleString(); return { en: `Unused photo reads are saved, up to ${n}`, ms: `Bacaan foto yang tidak digunakan disimpan, sehingga ${n}`, zh: `未用完的照片识别次数可保留，最多 ${n} 次`, ta: `பயன்படுத்தாத படம் வாசிப்புகள் சேமிக்கப்படும், ${n} வரை` } }
// Keep in step with PLANS['free'] in src/license.py.
const room = (n: string): Text => ({ en: `${n} of storage for your records and photos`, ms: `${n} storan untuk rekod dan foto anda`, zh: `${n} 存储空间，用于记录和照片`, ta: `பதிவுகளுக்கும் படங்களுக்கும் ${n} சேமிப்பகம்` })  // storage_mb in src/license.py
export const FREE_PTS: Text[] = [
  { en: '20 quotes sent a month', ms: '20 sebut harga dihantar sebulan', zh: '每月可发送 20 份报价' },
  { en: '100 AI messages and 10 photo reads a month', ms: '100 mesej AI dan 10 bacaan foto sebulan', zh: '每月 100 次 AI 消息和 10 次照片识别' },
  tools(100),
  kept(10),
  room('100 MB'),
  { en: 'No card needed', ms: 'Tiada kad diperlukan', zh: '无需银行卡' },
]

const NO_LIMIT: Text = { en: 'No limit on quotes sent', ms: 'Tiada had sebut harga dihantar', zh: '发送报价数量不限', ta: 'அனுப்பும் மேற்கோள்களுக்கு வரம்பு இல்லை' }
const pts = (k: Key, gb: string): Text[] => [aiLine(k), tools(AI_MONTH[k][0]), kept(AI_MONTH[k][1]), room(gb), NO_LIMIT]
// Only what really differs. No feature is held back by plan; the desk lists Pro first (src/api/tickets.py).
export const PLANS: { key: Key; name: string; seats: number; pop?: boolean; pts: Text[] }[] = [
  { key: 'starter', name: 'LARIS Lite', seats: 3, pts: pts('starter', '1 GB') },
  { key: 'standard', name: 'LARIS Standard', seats: 10, pop: true, pts: pts('standard', '3 GB') },
  { key: 'pro', name: 'LARIS Pro', seats: 25, pts: [...pts('pro', '5 GB'),
    { en: 'Priority support: we answer you first', ms: 'Sokongan keutamaan: kami menjawab anda dahulu', zh: '优先支持：我们先答复您', ta: 'முன்னுரிமை ஆதரவு: உங்களுக்கு முதலில் பதிலளிப்போம்' }] },
]
const EVERY: Text[] = [
  { en: 'Quote from Telegram text and voice notes', ms: 'Sebut harga dari teks dan nota suara Telegram', zh: '用 Telegram 文字和语音报价' },
  { en: 'Rules pricing with your margin floor', ms: 'Harga ikut peraturan dengan lantai margin anda', zh: '规则定价，守住您的最低利润率' },
  { en: 'Quote tracker and follow-ups', ms: 'Penjejak sebut harga dan tindakan susulan', zh: '报价追踪与跟进' },
  { en: 'PDF, XLSX and CSV export', ms: 'Eksport PDF, XLSX dan CSV', zh: '导出 PDF、XLSX、CSV' },
  { en: 'Roles and permissions per staff member', ms: 'Peranan dan kebenaran bagi setiap staf', zh: '按员工设定角色与权限' },
  { en: 'Activity log with CSV and PDF download', ms: 'Log aktiviti dengan muat turun CSV dan PDF', zh: '活动记录，可下载 CSV 与 PDF' },
  { en: 'Job board from accepted quotes', ms: 'Papan kerja daripada sebut harga diterima', zh: '由已接受报价生成工作看板' },
  { en: 'Catalog photos and price list import', ms: 'Foto katalog dan import senarai harga', zh: '目录照片与价目表导入' },
  { en: 'Suppliers: directory, price comparison, contracts', ms: 'Pembekal: direktori, perbandingan harga, kontrak', zh: '供应商：名录、比价、合同' },
  { en: 'API access for your own systems', ms: 'Akses API untuk sistem anda sendiri', zh: '为您自己的系统开放 API' },
  { en: 'Ask LARIS assistant', ms: 'Pembantu Tanya LARIS', zh: '问 LARIS 助手' },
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
    { en: 'Your own encrypted backups, in a bucket you own', ms: 'Sandaran disulitkan anda sendiri, dalam baldi milik anda', zh: '加密备份保存在您自己的存储桶', ta: 'உங்கள் சொந்தக் கூடையில் மறையாக்கப்பட்ட காப்புப்பிரதி' },
    { en: 'Install, update, roll back and remove with one tool', ms: 'Pasang, kemas kini, undur dan buang dengan satu alat', zh: '一个工具完成安装、更新、回滚和卸载', ta: 'ஒரே கருவியில் நிறுவல், புதுப்பிப்பு, பின்னோக்கு, நீக்கம்' },
    { en: 'A built-in check that says what is wrong and how to fix it', ms: 'Semakan terbina dalam yang memberitahu apa yang salah dan cara membetulkannya', zh: '内置检查，告诉您问题所在及修复方法', ta: 'என்ன தவறு, எப்படிச் சரிசெய்வது என்று சொல்லும் உள்ளமைந்த சோதனை' },
    { en: 'Keeps working for 14 days if our licence service cannot be reached; a fully offline key is possible', ms: 'Terus berfungsi 14 hari jika perkhidmatan lesen kami tidak dapat dihubungi; kunci luar talian sepenuhnya boleh diatur', zh: '若无法连接我们的许可证服务，仍可继续使用 14 天；也可使用完全离线的密钥', ta: 'எங்கள் உரிமச் சேவையை அடைய முடியாவிட்டால் 14 நாட்கள் தொடர்ந்து இயங்கும்; முழுமையாக இணையமற்ற விசையும் சாத்தியம்' },
    { en: 'All the features of the hosted LARIS', ms: 'Semua ciri LARIS yang dihos', zh: '具备托管版 LARIS 的全部功能', ta: 'ஹோஸ்ட் செய்யப்பட்ட LARIS இன் அனைத்து அம்சங்களும்' },
  ] as Text[],
  cta: { en: 'See LARIS Enterprise', ms: 'Lihat LARIS Enterprise', zh: '了解 LARIS Enterprise', ta: 'LARIS Enterprise ஐப் பாருங்கள்' },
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
  const cur = lic?.plan ?? null
  const curIdx = PLANS.findIndex(p => p.key === cur)
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="pricing" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl px-4 py-12 outline-none md:py-16">
        <h1 className="text-3xl font-bold md:text-4xl">{t(S.h1)}</h1>
        <p className="mt-4 max-w-2xl text-md text-muted">{t(S.lead)}</p>
        <div role="radiogroup" aria-label={t(S.billing)} className="relative mt-6 inline-grid grid-cols-2 rounded-full border border-hairline bg-surface p-1">
          <span aria-hidden className="absolute inset-y-1 left-1 w-[calc(50%-0.25rem)] rounded-full bg-accent shadow-1 transition-transform duration-300 ease-out" style={{ transform: per === 'year' ? 'translateX(100%)' : 'none' }} />
          {(['month', 'year'] as const).map(k => (
            <button key={k} type="button" role="radio" aria-checked={per === k} onClick={() => setPer(k)}
              className={`relative z-10 min-h-11 cursor-pointer whitespace-nowrap rounded-full px-5 text-sm font-semibold transition-colors duration-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${per === k ? 'text-on-accent' : 'text-muted hover:text-ink'}`}>
              {t(k === 'month' ? S.monthly : S.yearly)}{k === 'year' && <span className={`ml-2 text-xs ${per === k ? 'opacity-90' : 'text-accent'}`}>{t(S.free2)}</span>}
            </button>
          ))}
        </div>
        {signedIn && lic && curIdx < 0 && <p role="status" className="card mt-6 text-sm">{cur && cur !== 'free' ? <>{t(S.current)}: <b>{planName(cur, lic.custom)}</b></> : t(S.none)}</p>}
        <ul className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <li className={`card relative flex flex-col ${cur === 'free' ? 'picked' : ''}`}>
            {cur === 'free' && <span className="badge absolute -top-3 right-4 bg-surface">{t(S.current)}</span>}
            <h2 className="text-lg font-semibold">LARIS Free</h2>
            <p className="mt-2"><span className="inline-block text-3xl font-bold tabular-nums">RM 0</span> <span className="text-muted">{t(S.forever)}</span></p>
            <p className="mt-1 text-sm font-semibold text-accent">{t(S.oneSeat)}</p>
            <ul className="mt-4 grid gap-2 text-sm">
              {FREE_PTS.map(x => <li key={x.en} className="flex items-start gap-2"><Icon name="check" className="mt-0.5 size-4 text-accent" />{t(x)}</li>)}
            </ul>
            <div className="mt-auto pt-6">
              <p className="mb-2 text-xs text-muted">{t(S.freeHow)}</p>
              {cur === 'free'
                ? <a className="btn w-full" aria-disabled="true" href="#/licence">{t(S.current)}</a>
                : <a className="btn btn-primary min-h-11 w-full" href={signedIn ? '#/purchase' : '#/register'}>{t(S.freeCta)}</a>}
            </div>
          </li>
          {PLANS.map((p, i) => {
            const mine = i === curIdx
            const label = mine ? S.current : !signedIn ? S.start : curIdx < 0 ? S.choose : i > curIdx ? S.upgrade : S.downgrade
            return (
              <li key={p.key} className={`card relative flex flex-col ${mine || (p.pop && curIdx < 0) ? 'picked' : ''}`}>
                {(mine || (p.pop && curIdx < 0)) && <span className="badge absolute -top-3 right-4 bg-surface">{t(mine ? S.current : S.popular)}</span>}
                <h2 className="text-lg font-semibold">{p.name}</h2>
                <p className="mt-2"><span key={per} className="price-swap inline-block text-3xl font-bold tabular-nums">RM {PRICE[per][p.key].toLocaleString('en-MY')}</span> <span className="text-muted">{t(per === 'month' ? S.month : S.year)}</span></p>
                {per === 'year' && <p className="mt-1 text-xs text-accent">{t(S.yearNote)}</p>}
                <p className="mt-1 text-sm font-semibold text-accent">{t(S.seats(p.seats))}</p>
                <ul className="mt-4 grid gap-2 text-sm">
                  {p.pts.map(x => <li key={x.en} className="flex items-start gap-2"><Icon name="check" className="mt-0.5 size-4 text-accent" />{t(x)}</li>)}
                </ul>
                <div className="mt-auto pt-6">
                  {mine
                    ? <a className="btn w-full" aria-disabled="true" href="#/licence">{t(S.current)}</a>
                    : <a className={`btn w-full min-h-11 ${i > curIdx ? 'btn-primary' : ''}`} href={signedIn ? '#/purchase' : '#/register'}>{t(label)}</a>}
                </div>
              </li>
            )
          })}
        </ul>
        <EveryPlan />
        <p className="mt-6 text-sm text-muted">{t(S.indicative)}</p>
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
