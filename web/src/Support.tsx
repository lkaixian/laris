import { useEffect, useRef, useState } from 'react'
import { t, useLang } from './i18n'
import type { Lang, Text } from './i18n'
import type { ReactNode } from 'react'
import { ArticleBody } from './Help'
import { ContactUs, Promised, useDesk } from './ContactUs'
import { Icon } from './icons'
import { SiteFooter, SiteHeader, SITE_NAV, kept } from './SiteChrome'
import { EVERY, TOPICS, findAny, topicOf } from './help/support'
import type { Topic } from './help/support'
import type { Article } from './help/articles'
import { searchGuides } from './help/search'
import { OWN } from './own'
import { cover } from './help/Figures'

// Public Support centre: #/support, #/support?q=<words>, #/support/<topic>, #/support/<article>. Works signed out, and on a customer's own Enterprise server.
// Reading this as: a reference page for a busy shop owner with a problem, in the LARIS ocean and white glass look, dial ENERGY 1 / RHYTHM 2 / MOTION 1.
// Search is the focal point, so it alone sits in the dark band; then the problems, then an index by topic. The index stays an index: no cards.
const S = {
  onPage: { en: 'On this page', ms: 'Di halaman ini', zh: '本页内容', ta: 'இந்தப் பக்கத்தில்' },
  dev: { en: 'For developers', ms: 'Untuk pembangun', zh: '开发者', ta: 'உருவாக்குநர்களுக்கு' },
  legal: { en: 'Privacy and terms', ms: 'Privasi dan terma', zh: '隐私与条款', ta: 'தனியுரிமையும் விதிமுறைகளும்' },
  legalP: { en: 'What we keep, what you agree to, and how to have your data deleted.', ms: 'Apa yang kami simpan, apa yang anda persetujui, dan cara meminta data anda dipadam.', zh: '我们保存什么、您同意什么，以及如何删除您的数据。', ta: 'நாங்கள் எதை வைத்திருக்கிறோம், நீங்கள் எதை ஏற்கிறீர்கள், உங்கள் தரவை நீக்கக் கேட்பது எப்படி.' },
  fixGo: { en: 'Look up a message in Problems and fixes', ms: 'Cari mesej dalam Masalah dan penyelesaian', zh: '在"问题与解决方法"中查找提示', ta: 'சிக்கல்களும் தீர்வுகளும் பக்கத்தில் செய்தியைத் தேடுங்கள்' },
  fixP: { en: 'LARIS showed you a message? See why it comes and what to do.', ms: 'LARIS memaparkan mesej? Lihat sebabnya dan apa yang perlu dibuat.', zh: 'LARIS 显示了提示？查看原因和处理方法。', ta: 'LARIS ஒரு செய்தியைக் காட்டியதா? காரணத்தையும் செய்ய வேண்டியதையும் பாருங்கள்.' },
  devGo: { en: 'See the developer page', ms: 'Lihat halaman pembangun', zh: '查看开发者页面', ta: 'உருவாக்குநர் பக்கத்தைப் பார்க்கவும்' },
  devP: { en: 'Connect your own program or an AI tool, with code to copy.', ms: 'Sambungkan program anda sendiri atau alat AI, dengan kod untuk disalin.', zh: '连接您自己的程序或 AI 工具，附可复制的代码。', ta: 'உங்கள் நிரலை அல்லது AI கருவியை இணைக்கவும்; நகலெடுக்கக் குறியீட்டுடன்.' },
  title: { en: 'Support', ms: 'Sokongan', zh: '支持', ta: 'ஆதரவு' },
  h1: { en: 'What do you need help with?', ms: 'Apa yang anda perlukan bantuan?', zh: '您需要什么帮助？', ta: 'உங்களுக்கு என்ன உதவி தேவை?' },
  search: { en: 'Search all guides', ms: 'Cari semua panduan', zh: '搜索所有指南', ta: 'அனைத்து வழிகாட்டிகளையும் தேடு' },
  ph: { en: 'How do I invite my staff?', ms: 'Bagaimana saya jemput staf?', zh: '如何邀请员工？', ta: 'என் ஊழியர்களை எப்படி அழைப்பது?' },
  found: { en: 'Guides found: {0}', ms: 'Panduan ditemui: {0}', zh: '找到 {0} 篇指南', ta: 'கிடைத்த வழிகாட்டிகள்: {0}' },
  none: { en: 'No guide has these words. Try other words, or write to us: the email is at the bottom of this page.', ms: 'Tiada panduan dengan perkataan ini. Cuba perkataan lain, atau tulis kepada kami: e-mel ada di bawah halaman ini.', zh: '没有包含这些词的指南。请换个说法，或给我们写信，邮箱在本页底部。', ta: 'இந்தச் சொற்களுடன் வழிகாட்டி இல்லை. வேறு சொற்களை முயலுங்கள், அல்லது எங்களுக்கு எழுதுங்கள்: மின்னஞ்சல் இந்தப் பக்கத்தின் கீழே உள்ளது.' },
  now: { en: 'Something is not working', ms: 'Ada yang tidak berfungsi', zh: '出现问题了', ta: 'ஏதோ வேலை செய்யவில்லை' },
  crumbs: { en: 'You are here', ms: 'Anda di sini', zh: '当前位置', ta: 'நீங்கள் இருக்கும் இடம்' },
  inTopic: { en: 'More in this topic', ms: 'Lagi dalam topik ini', zh: '本主题的其他指南', ta: 'இந்தத் தலைப்பில் மேலும்' },
  missing: { en: 'There is no guide at this address.', ms: 'Tiada panduan di alamat ini.', zh: '此地址没有指南。', ta: 'இந்த முகவரியில் வழிகாட்டி இல்லை.' },
  back: { en: 'See all guides', ms: 'Lihat semua panduan', zh: '查看所有指南', ta: 'அனைத்து வழிகாட்டிகளையும் காண்க' },
  stuck: { en: 'Still stuck?', ms: 'Masih buntu?', zh: '仍未解决？', ta: 'இன்னும் தீரவில்லையா?' },
  stuckP: { en: 'Tell us what the screen shows. You get a private page where our answer appears. Never send a password or a code.', ms: 'Beritahu kami apa yang dipaparkan. Anda mendapat halaman peribadi tempat jawapan kami dipaparkan. Jangan hantar kata laluan atau kod.', zh: '告诉我们屏幕上显示的内容，您会得到一个专属页面查看答复。切勿发送密码或代码。', ta: 'திரையில் தெரிவதைச் சொல்லுங்கள். எங்கள் பதில் தோன்றும் தனிப் பக்கம் கிடைக்கும். கடவுச்சொல் அல்லது குறியீட்டை அனுப்ப வேண்டாம்.' },
  what: { en: 'What helps us most', ms: 'Apa yang paling membantu kami', zh: '哪些信息最有帮助', ta: 'எங்களுக்கு மிகவும் உதவுவது' },
  report: { en: 'Report a problem', ms: 'Lapor masalah', zh: '报告问题', ta: 'சிக்கலைத் தெரிவிக்கவும்' },
  clear: { en: 'Show all topics', ms: 'Tunjuk semua topik', zh: '显示所有主题', ta: 'அனைத்துத் தலைப்புகளையும் காட்டு' },
  go: { en: 'Search', ms: 'Cari', zh: '搜索', ta: 'தேடு' },
  nowP: { en: 'Start here when something stops you. Each guide says what to try.', ms: 'Mula di sini apabila ada yang menghalang anda. Setiap panduan menyatakan apa yang perlu dicuba.', zh: '遇到问题时从这里开始，每篇指南都会说明该怎么做。', ta: 'ஏதாவது தடையாக இருந்தால் இங்கிருந்து தொடங்குங்கள். என்ன செய்யலாம் என்பதை ஒவ்வொரு வழிகாட்டியும் சொல்லும்.' },
  first: { en: 'Your first order, in pictures', ms: 'Pesanan pertama anda, dalam gambar', zh: '图解您的第一笔订单', ta: 'உங்கள் முதல் ஆர்டர், படங்களில்' },
  using: { en: 'Using LARIS', ms: 'Menggunakan LARIS', zh: '使用 LARIS', ta: 'LARIS ஐப் பயன்படுத்துதல்' },
  apps: { en: 'Apps and your own server', ms: 'Aplikasi dan pelayan anda sendiri', zh: '应用与自己的服务器', ta: 'செயலிகளும் உங்கள் சொந்த சேவையகமும்' },
  count: { en: 'Guides in this topic: {0}', ms: 'Panduan dalam topik ini: {0}', zh: '本主题共 {0} 篇指南', ta: 'இந்தத் தலைப்பில் வழிகாட்டிகள்: {0}' },
  other: { en: 'Other topics', ms: 'Topik lain', zh: '其他主题', ta: 'மற்ற தலைப்புகள்' },
  next: { en: 'Next guide', ms: 'Panduan seterusnya', zh: '下一篇指南', ta: 'அடுத்த வழிகாட்டி' },
  up: { en: 'LARIS is running', ms: 'LARIS sedang berjalan', zh: 'LARIS 正在运行', ta: 'LARIS இயங்குகிறது' },
  down: { en: 'LARIS is not answering properly now', ms: 'LARIS tidak menjawab dengan betul sekarang', zh: 'LARIS 目前无法正常响应', ta: 'LARIS இப்போது சரியாகப் பதிலளிக்கவில்லை' },
  wait: { en: 'Checking LARIS', ms: 'Menyemak LARIS', zh: '正在检查 LARIS', ta: 'சரிபார்க்கிறது' },  // no longer than `up`: a line that shrinks moves the page
  tell: { en: 'Email me when something breaks', ms: 'E-mel saya apabila ada gangguan', zh: '出现故障时发邮件通知我', ta: 'ஏதாவது பழுதானால் எனக்கு மின்னஞ்சல் அனுப்பு' },
  see: { en: 'Service status', ms: 'Status perkhidmatan', zh: '服务状态', ta: 'சேவை நிலை' },
  ent: { en: 'What LARIS Enterprise is and how to ask for it', ms: 'Apa itu LARIS Enterprise dan cara memintanya', zh: '了解并申请 LARIS Enterprise', ta: 'LARIS Enterprise என்றால் என்ன, எப்படிக் கேட்பது' },
} satisfies Record<string, Text>
const PROBLEMS = ['cannot-reach-laris', 'sign-in-problems', 'lost-phone', 'email-code-missing', 'changes-not-saved', 'windows-warning']
type Go = [href: string, name: Text, what: Text]
const DEV: Go[] = [  // the same words as developers/text.ts, which is too big to load here
  ['#/developers/start', { en: 'Get started', ms: 'Mulakan', zh: '开始使用', ta: 'தொடங்குங்கள்' }, { en: 'Get a key, make the first call, and keep the key safe.', ms: 'Dapatkan kunci, buat panggilan pertama dan simpan kunci dengan selamat.', zh: '获取密钥、完成第一次调用，并妥善保管密钥。', ta: 'விசையைப் பெற்று, முதல் அழைப்பைச் செய்து, விசையைப் பாதுகாக்கவும்.' }],
  ['#/developers/prices', { en: 'Ask for prices', ms: 'Bertanya harga', zh: '查询价格', ta: 'விலை கேட்க' }, { en: 'From your website or order form.', ms: 'Dari laman web atau borang pesanan anda.', zh: '从您的网站或订单表单查询。', ta: 'உங்கள் இணையதளம் அல்லது ஆர்டர் படிவத்திலிருந்து.' }],
  ['#/developers/read', { en: 'Read your records', ms: 'Baca rekod anda', zh: '读取您的记录', ta: 'உங்கள் பதிவுகளைப் படிக்க' }, { en: 'Copy orders, invoices or customers into your own system.', ms: 'Salin pesanan, invois atau pelanggan ke sistem anda sendiri.', zh: '把订单、发票或客户复制到您自己的系统。', ta: 'ஆர்டர்கள், இன்வாய்ஸ்கள் அல்லது வாடிக்கையாளர்களை உங்கள் சொந்த அமைப்பில் நகலெடுக்க.' }],
  ['#/developers/events', { en: 'Hear about events', ms: 'Terima makluman peristiwa', zh: '接收事件通知', ta: 'நிகழ்வுகளை அறிய' }, { en: 'Be told when an order, invoice or payment happens.', ms: 'Dimaklumkan apabila ada pesanan, invois atau bayaran.', zh: '有订单、发票或付款时收到通知。', ta: 'ஆர்டர், இன்வாய்ஸ் அல்லது கட்டணம் நடக்கும்போது அறிய.' }],
  ['#/developers/ai', { en: 'Connect an AI tool', ms: 'Sambung alat AI', zh: '连接 AI 工具', ta: 'AI கருவியை இணைக்க' }, { en: 'Let Claude, Codex, OpenClaw or another AI tool look things up.', ms: 'Benarkan Claude, Codex, OpenClaw atau alat AI lain mencari maklumat.', zh: '让 Claude、Codex、OpenClaw 或其他 AI 工具查询信息。', ta: 'Claude, Codex, OpenClaw அல்லது வேறு AI கருவி தகவல் தேட அனுமதிக்க.' }]]
const LEGAL: Go[] = ([
  ['/privacy', { en: 'Privacy policy', ms: 'Dasar privasi', zh: '隐私政策', ta: 'தனியுரிமைக் கொள்கை' }, { en: 'What personal data is kept, why, and your rights.', ms: 'Data peribadi yang disimpan, sebabnya, dan hak anda.', zh: '保存哪些个人数据、原因以及您的权利。', ta: 'எந்தத் தனிப்பட்ட தரவு வைக்கப்படுகிறது, ஏன், உங்கள் உரிமைகள்.' }],
  ['/terms', { en: 'Terms of service', ms: 'Terma perkhidmatan', zh: '服务条款', ta: 'சேவை விதிமுறைகள்' }, { en: 'What you agree to when you use LARIS.', ms: 'Apa yang anda persetujui apabila menggunakan LARIS.', zh: '使用 LARIS 时您同意的内容。', ta: 'LARIS ஐப் பயன்படுத்தும்போது நீங்கள் ஏற்பவை.' }],
  ['/data-deletion', { en: 'Delete my data', ms: 'Padam data saya', zh: '删除我的数据', ta: 'என் தரவை நீக்கு' }, { en: 'How to ask, and what happens after.', ms: 'Cara memintanya, dan apa yang berlaku selepas itu.', zh: '如何提出请求，以及之后会怎样。', ta: 'எப்படிக் கேட்பது, அதன் பிறகு என்ன நடக்கும்.' }],
] as Go[]).filter(([h]) => kept(h))
const DEV_WORDS = /\b(api|webhook|mcp|developer|plugin|integrat|oauth|token|claude|antigravity|codex|openclaw|pembangun)|开发|接口|集成|插件|உருவாக்கு/i
const LEGAL_WORDS = /privacy|pdpa|terms|personal data|delet|erase|privasi|terma|padam|隐私|条款|删除|个人数据|தனியுரிமை|விதிமுறை|நீக்கு/i
const FIRST = ['create-an-account', 'first-things-to-set-up', 'approve-send-export-quote', 'get-paid-by-qr']  // the order a new shop does them in
const APPS = ['desktop', 'android', 'enterprise']
const guides = (ids: string[]) => ids.map(findAny).filter((a): a is Article => !!a)
const param = (k: string) => new URLSearchParams(location.hash.split('?')[1] ?? '').get(k) ?? ''
const asked = () => param('q')
// #/support?at=developers opens the page at that part. Moving the focus too: the next Tab is then inside it.
const jump = (id = param('at')) => { const h = id && document.getElementById(id); if (h) { h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true }) } }

// The guide's first picture. Empty alt: the title beside it already names the guide.
const Cover = ({ id }: { id: string }) => { const c = cover(id); return c ? <img className="sup-cover" src={c.src} width={c.w} height={c.h} loading="lazy" decoding="async" alt="" /> : null }

// Guides one under another, with what each is about.
const Rows = ({ list, lang, level: H = 'h3', topic, pics }: { list: Article[]; lang: Lang; level?: 'h2' | 'h3'; topic?: boolean; pics?: boolean }) => (
  <ul className="grid">
    {list.map(a => (
      <li key={a.id} className="border-t border-hairline first:border-t-0">
        <a href={`#/support/${a.id}`} className={`sup-row ${pics && cover(a.id) ? 'sup-pic' : ''}`}>
          {pics && <Cover id={a.id} />}
          <H className="text-md font-semibold">{t(a.title, lang)}</H>
          <span className="mt-0.5 block text-base text-muted">{t(a.summary, lang)}{topic && topicOf(a.id) && <span className="block text-sm">{t(topicOf(a.id)!.title, lang)}</span>}</span>
        </a>
      </li>
    ))}
  </ul>
)

// Links to pages outside the guides. The papers on our server are in English and Malay.
const Links = ({ list, lang }: { list: Go[]; lang: Lang }) => (
  <ul className="grid content-start gap-x-8 sm:grid-cols-2">
    {list.map(([href, name, what]) => (
      <li key={href} className="border-t border-hairline">
        <a className="sup-row" href={href[0] === '/' && lang === 'ms' ? href + '?lang=ms' : href}><h3 className="text-md font-semibold">{t(name, lang)}</h3><span className="mt-0.5 block text-base text-muted">{t(what, lang)}</span></a>
      </li>
    ))}
  </ul>
)

// One part of the first page: what it is on the left, where it leads on the right.
const Part = ({ id, h, p, more, lang, children }: { id: string; h: Text; p: Text; more?: ReactNode; lang: Lang; children: ReactNode }) => (
  <section aria-labelledby={id} className="mt-14 grid gap-x-10 gap-y-3 md:mt-16 lg:grid-cols-[15rem_minmax(0,1fr)]">
    <div>
      <h2 id={id} tabIndex={-1} className="sup-h text-balance text-2xl font-bold">{t(h, lang)}</h2>
      <p className="mt-2 max-w-md text-base text-muted">{t(p, lang)}</p>
      {more}
    </div>
    {children}
  </section>
)

// Asks the server itself, so a person can tell at once whether the problem is LARIS or their own connection.
function Running({ lang }: { lang: Lang }) {
  const [up, setUp] = useState<boolean | null>(null), mail = useDesk()?.email
  useEffect(() => {
    let on = true
    const stop = new AbortController(), late = setTimeout(() => stop.abort(), 8000)
    fetch('/ready', { cache: 'no-store', signal: stop.signal }).then(r => r.ok, () => false).then(ok => { clearTimeout(late); if (on) setUp(ok) })
    return () => { on = false; clearTimeout(late) }
  }, [])
  return (
    <p className="flex flex-wrap items-center gap-x-5 text-base">
      <span role="status" className="inline-flex min-h-11 items-center gap-2.5">
        {up !== null && <Icon name={up ? 'check' : 'warn'} className={`size-5 ${up ? 'text-[#5fe0a5]' : 'text-[#ffd36e]'}`} />}{t(up === null ? S.wait : up ? S.up : S.down, lang)}</span>
      <a className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4 hover:text-[#7fe3ff]" href="/status">{t(S.see, lang)}</a>
      {mail && <a className="inline-flex min-h-11 items-center underline underline-offset-4 hover:text-[#7fe3ff]" href="/status/notify">{t(S.tell, lang)}</a>}
    </p>
  )
}

function Stuck({ subject, lang }: { subject: string; lang: Lang }) {
  const send = findAny('report-a-problem')?.body.find(b => 'steps' in b)
  return (
    <section aria-labelledby="stuck" className="card mt-14 grid gap-x-12 gap-y-6 p-6 md:mt-20 md:p-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div>
        <h2 id="stuck" className="text-2xl font-bold">{t(S.stuck, lang)}</h2>
        <p className="mt-2 max-w-md text-base text-muted">{t(S.stuckP, lang)}</p>
        <Promised className="mt-3 max-w-md text-base font-semibold" />
        <div className="mt-5 flex flex-wrap items-start gap-3"><ContactUs subject={subject} /><a className="btn min-h-11" href="#/report">{t(S.report, lang)}</a></div>
      </div>
      {send && 'steps' in send && (
        <div>
          <h3 className="text-md font-semibold"><a className="underline underline-offset-4" href="#/support/report-a-problem">{t(S.what, lang)}</a></h3>
          <ul className="mt-3 grid list-disc gap-2 pl-5 text-base marker:text-muted">{send.steps.map(x => <li key={x.en}>{t(x, lang)}</li>)}</ul>
        </div>
      )}
    </section>
  )
}

function TopicIndex({ id, title, topics, lang }: { id: string; title: Text; topics: Topic[]; lang: Lang }) {
  return (
    <section className="mt-14 md:mt-16">
      <h2 id={id} tabIndex={-1} className="sup-h mb-4 text-2xl font-bold">{t(title, lang)}</h2>
      {topics.map(x => (
        <section key={x.id} aria-labelledby={`t-${x.id}`} className="grid gap-x-10 border-t border-hairline py-2 sm:py-6 md:grid-cols-[15rem_minmax(0,1fr)]">
          <a href={`#/support/${x.id}`} className="sup-row flex items-start gap-3 self-start sm:!py-1">
            <Icon name={x.icon} className="mt-0.5 size-5 shrink-0" />
            <span className="grow"><h3 id={`t-${x.id}`} className="text-md font-semibold">{t(x.title, lang)}</h3><span className="mt-0.5 block text-base text-muted">{t(x.desc, lang)}</span></span>
            <Icon name="right" className="mt-0.5 size-5 shrink-0 opacity-60 sm:hidden" />
          </a>
          {/* on a phone the topic page holds these: one long page of links is what this replaces */}
          <ul className="-ml-3 hidden gap-x-8 sm:mt-3 sm:block sm:columns-2 md:mt-0 xl:columns-3">
            {guides(x.ids).map(a => <li key={a.id} className="break-inside-avoid"><a className="sup-link" href={`#/support/${a.id}`}>{t(a.title, lang)}</a></li>)}
          </ul>
        </section>
      ))}
    </section>
  )
}

const PARTS: [string, Text][] = [['now', S.now], ['first', S.first], ['using', S.using], ['apps', S.apps], ['developers', S.dev], ['legal', S.legal]]
function Index({ lang }: { lang: Lang }) {
  const [q, setQ] = useState(asked)
  useEffect(() => { const h = () => { setQ(asked()); jump() }; addEventListener('hashchange', h); return () => removeEventListener('hashchange', h) }, [])
  const type = (v: string) => { setQ(v); history.replaceState(history.state, '', v.trim() ? `#/support?q=${encodeURIComponent(v)}` : '#/support') }  // Back from a guide returns to these results
  const hits = q.trim() ? searchGuides(EVERY, q).slice(0, 12) : null
  useEffect(() => { const id = setTimeout(jump); return () => clearTimeout(id) }, [!hits])  // on arrival, and when the results give way to the page again
  const problems = guides(PROBLEMS)
  return (
    <>
      <div className="pub-band p-6 md:p-12 lg:grid lg:grid-cols-[minmax(0,1fr)_19rem] lg:gap-12">
        <div>
        <h1 tabIndex={-1} className="text-balance text-3xl font-bold leading-tight tracking-tight !outline-none md:text-5xl">{t(S.h1, lang)}</h1>
        <form role="search" className="mt-7 max-w-3xl" onSubmit={e => { e.preventDefault(); document.querySelector<HTMLElement>('#hits a')?.focus() }}>
          <label htmlFor="sup-q" className="mb-2 block text-base font-semibold">{t(S.search, lang)}</label>
          <span className="relative block"><Icon name="search" className="pointer-events-none absolute left-4 top-1/2 size-6 -translate-y-1/2 text-[#3c4a56]" />
            <input id="sup-q" type="search" className="sup-search" placeholder={t(S.ph, lang)} value={q} autoComplete="off" onChange={e => type(e.target.value)} /></span>
        </form>
        <div className="mt-4"><Running lang={lang} /></div>
        </div>
        {!hits && <nav aria-labelledby="parts" className="sup-dev mt-8 lg:mt-0 lg:self-center">
          <h2 id="parts" className="text-md font-semibold">{t(S.onPage, lang)}</h2>
          <ul className="mt-2">{PARTS.map(([id, l]) => <li key={id}><a href={`#/support?at=${id}`} onClick={() => jump(id)}>{t(l, lang)}<Icon name="down" className="size-5 shrink-0" /></a></li>)}</ul>
        </nav>}
      </div>
      <p role="status" className={hits ? 'mt-8 text-md font-semibold' : 'sr-only'}>{hits && (hits.length ? t(S.found, lang).replace('{0}', String(hits.length)) : t(S.none, lang))}</p>
      {hits ? (
        <div id="hits" className="mt-2 max-w-3xl">
          {DEV_WORDS.test(q) && <a className="sup-row border-b border-hairline" href="#/developers"><span className="text-md font-semibold">{t(S.devGo, lang)}</span><span className="mt-0.5 block text-base text-muted">{t(S.devP, lang)}</span></a>}
          {LEGAL_WORDS.test(q) && <a className="sup-row border-b border-hairline" href="#/support?at=legal"><span className="text-md font-semibold">{t(S.legal, lang)}</span><span className="mt-0.5 block text-base text-muted">{t(S.legalP, lang)}</span></a>}
          <Rows list={hits} lang={lang} level="h2" topic />
          <a className="sup-row border-b border-hairline" href={`#/problems?s=${encodeURIComponent(q.trim())}`}><span className="text-md font-semibold">{t(S.fixGo, lang)}</span><span className="mt-0.5 block text-base text-muted">{t(S.fixP, lang)}</span></a>
          <button type="button" className="btn mt-5 min-h-11" onClick={() => { type(''); document.getElementById('sup-q')?.focus() }}>{t(S.clear, lang)}</button>
        </div>
      ) : (
        <>
          <Part id="now" h={S.now} p={S.nowP} lang={lang} more={<p className="mt-4"><a className="btn min-h-11" href="#/problems">{t(S.fixGo, lang)}</a></p>}>
            <div className="grid content-start gap-x-8 sm:grid-cols-2"><Rows list={problems.slice(0, 3)} lang={lang} /><div className="border-t border-hairline sm:border-0"><Rows list={problems.slice(3)} lang={lang} /></div></div>
          </Part>
          <section aria-labelledby="first" className="mt-14 md:mt-16">
            <h2 id="first" tabIndex={-1} className="sup-h mb-5 text-balance text-2xl font-bold">{t(S.first, lang)}</h2>
            <ol className="grid gap-x-6 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
              {guides(FIRST).map((a, i) => <li key={a.id}><a className="sup-first" href={`#/support/${a.id}`}><Cover id={a.id} /><h3 className="mt-3 text-md font-semibold">{i + 1}. {t(a.title, lang)}</h3><span className="mt-1 block text-base text-muted">{t(a.summary, lang)}</span></a></li>)}
            </ol>
          </section>
          <TopicIndex id="using" title={S.using} topics={TOPICS.filter(x => x.id !== 'fix' && !APPS.includes(x.id))} lang={lang} />
          <TopicIndex id="apps" title={S.apps} topics={TOPICS.filter(x => APPS.includes(x.id))} lang={lang} />
          <Part id="developers" h={S.dev} p={S.devP} lang={lang} more={<p className="mt-4"><a className="btn min-h-11" href="#/developers">{t(S.devGo, lang)}</a></p>}><Links list={DEV} lang={lang} /></Part>
          <Part id="legal" h={S.legal} p={S.legalP} lang={lang}><Links list={[...LEGAL, ...guides(['privacy-basics']).map((a): Go => [`#/support/${a.id}`, a.title, a.summary])]} lang={lang} /></Part>
        </>
      )}
      <Stuck subject="LARIS support" lang={lang} />
    </>
  )
}

// The way back, and a search that opens the results on the first page.
const Top = ({ topic, lang }: { topic?: Topic; lang: Lang }) => (
  <div className="mb-6 flex flex-wrap items-center justify-between gap-x-8 gap-y-3">
    <nav aria-label={t(S.crumbs, lang)} className="flex flex-wrap items-center gap-x-2 text-base">
      <a className="link inline-flex min-h-11 items-center" href="#/support">{t(S.title, lang)}</a>
      {topic && <><span aria-hidden>/</span><a className="link inline-flex min-h-11 items-center" href={`#/support/${topic.id}`}>{t(topic.title, lang)}</a></>}
    </nav>
    <form role="search" className="flex w-full gap-2 sm:w-auto" onSubmit={e => { e.preventDefault(); const v = String(new FormData(e.currentTarget).get('q') ?? '').trim(); location.hash = v ? `#/support?q=${encodeURIComponent(v)}` : '#/support' }}>
      <input name="q" type="search" aria-label={t(S.search, lang)} placeholder={t(S.search, lang)} className="input min-h-11 w-full min-w-0 text-base placeholder:text-muted sm:w-64" />
      <button className="btn min-h-11">{t(S.go, lang)}</button>
    </form>
  </div>
)

const Aside = ({ id, title, items, current, lang }: { id: string; title: Text; items: { id: string; title: Text }[]; current?: string; lang: Lang }) => (
  <nav aria-labelledby={id} className="mt-12 border-t border-hairline pt-6 lg:sticky lg:top-24 lg:mt-0 lg:self-start lg:border-0 lg:pt-1">
    <h2 id={id} className="mb-2 px-3 text-base font-semibold">{t(title, lang)}</h2>
    <ul>{items.map(x => <li key={x.id}><a className="sup-link sup-side" aria-current={x.id === current ? 'page' : undefined} href={`#/support/${x.id}`}>{t(x.title, lang)}</a></li>)}</ul>
  </nav>
)

function TopicPage({ x, lang }: { x: Topic; lang: Lang }) {
  return (
    <>
      <Top lang={lang} />
      <div className="gap-14 lg:grid lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div>
          <h1 tabIndex={-1} className="text-balance text-3xl font-bold tracking-tight !outline-none md:text-4xl">{t(x.title, lang)}</h1>
          <p className="mt-3 text-md text-muted">{t(x.desc, lang)} {t(S.count, lang).replace('{0}', String(x.ids.length))}</p>
          {x.id === 'enterprise' && !OWN && <p className="mt-4"><a className="btn min-h-11" href="#/enterprise">{t(S.ent, lang)}</a></p>}
          <div className="mt-6 border-t border-hairline"><Rows list={guides(x.ids)} lang={lang} level="h2" pics /></div>
        </div>
        <Aside id="other" title={S.other} items={TOPICS.filter(y => y.id !== x.id)} lang={lang} />
      </div>
      <Stuck subject={`LARIS support: ${x.title.en}`} lang={lang} />
    </>
  )
}

function ArticlePage({ a, lang }: { a: Article; lang: Lang }) {
  const x = topicOf(a.id), next = x && findAny(x.ids[x.ids.indexOf(a.id) + 1])
  return (
    <>
      <Top topic={x} lang={lang} />
      <div className="gap-14 lg:grid lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div>
          <h1 tabIndex={-1} className="max-w-2xl text-balance text-3xl font-bold tracking-tight !outline-none md:text-4xl">{t(a.title, lang)}</h1>
          <p className="mt-3 max-w-2xl text-md text-muted md:text-lg">{t(a.summary, lang)}</p>
          <div className="sup-art mt-8"><ArticleBody a={a} lang={lang} /></div>
          {next && <p className="mt-8 max-w-2xl border-t border-hairline pt-3"><a className="sup-row" href={`#/support/${next.id}`}><span className="block text-sm text-muted">{t(S.next, lang)}</span><span className="text-md font-semibold">{t(next.title, lang)}</span></a></p>}
        </div>
        {x && <Aside id="more" title={S.inTopic} items={guides(x.ids)} current={a.id} lang={lang} />}
      </div>
      <Stuck subject={`LARIS support: ${a.title.en}`} lang={lang} />
    </>
  )
}

export function Support({ arg, dark, setDark, inApp }: { arg?: string; dark: boolean; setDark: (d: boolean) => void; inApp?: boolean }) {
  const [lang] = useLang()
  const topic = TOPICS.find(x => x.id === arg), a = topic ? undefined : findAny(arg)
  const name = topic ? t(topic.title, lang) : a ? t(a.title, lang) : ''
  const first = useRef(true)
  useEffect(() => { document.title = 'LARIS · ' + (name || t(S.title, lang)) }, [name, lang])
  useEffect(() => {  // a new page: start at the top, and tell a screen reader by moving to its heading
    if (first.current) { first.current = false; return }
    scrollTo(0, 0)
    document.querySelector<HTMLElement>('#main h1')?.focus({ preventScroll: true })
  }, [arg])
  const body = (
      <>
        {topic ? <TopicPage x={topic} lang={lang} /> : a ? <ArticlePage key={a.id} a={a} lang={lang} /> : arg ? (
          <>
            <h1 tabIndex={-1} className="text-2xl font-bold outline-none">{t(S.missing, lang)}</h1>
            <p className="mt-4"><a className="btn btn-primary min-h-11" href="#/support">{t(S.back, lang)}</a></p>
          </>
        ) : <Index lang={lang} />}
      </>
  )
  if (inApp) return body
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl px-4 py-8 outline-none md:py-12">{body}</main>
      <SiteFooter />
    </div>
  )
}
