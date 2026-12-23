import { useEffect, useRef, useState } from 'react'
import { t, useLang } from './i18n'
import type { Lang, Text } from './i18n'
import { ArticleBody, matches } from './Help'
import { ContactUs } from './ContactUs'
import { Icon } from './icons'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { EVERY, TOPICS, findAny, topicOf } from './help/support'
import type { Topic } from './help/support'
import type { Article } from './help/articles'

// Public Support centre: #/support, #/support/<topic>, #/support/<article>. Works signed out, and on a customer's own Enterprise server.
// Reading this as: a reference page for busy shop owners, plain and calm, dial ENERGY 1 / RHYTHM 2 / MOTION 1. Search is the focal point; problems come before topics.
const S = {
  title: { en: 'Support', ms: 'Sokongan', zh: '支持', ta: 'ஆதரவு' },
  h1: { en: 'What do you need help with?', ms: 'Apa yang anda perlukan bantuan?', zh: '您需要什么帮助？', ta: 'உங்களுக்கு என்ன உதவி தேவை?' },
  lead: { en: 'Guides for the website, the desktop app, the Android app and LARIS Enterprise.', ms: 'Panduan untuk laman web, aplikasi desktop, aplikasi Android dan LARIS Enterprise.', zh: '网站、桌面版、安卓应用和 LARIS Enterprise 的使用指南。', ta: 'இணையதளம், டெஸ்க்டாப் செயலி, Android செயலி, LARIS Enterprise ஆகியவற்றுக்கான வழிகாட்டிகள்.' },
  search: { en: 'Search all guides', ms: 'Cari semua panduan', zh: '搜索所有指南', ta: 'அனைத்து வழிகாட்டிகளையும் தேடு' },
  ph: { en: 'For example: lost phone, backup, import', ms: 'Contohnya: telefon hilang, sandaran, import', zh: '例如：手机丢失、备份、进口', ta: 'எ.கா.: lost phone, backup, import' },
  found: { en: 'Guides found: {0}', ms: 'Panduan ditemui: {0}', zh: '找到 {0} 篇指南', ta: 'கிடைத்த வழிகாட்டிகள்: {0}' },
  none: { en: 'No guide matches that. Try one shorter word, or write to us below.', ms: 'Tiada panduan sepadan. Cuba satu perkataan lebih pendek, atau tulis kepada kami di bawah.', zh: '没有符合的指南。请换一个更短的词，或在下方联系我们。', ta: 'பொருந்தும் வழிகாட்டி இல்லை. குறுகிய சொல்லை முயலவும், அல்லது கீழே எங்களுக்கு எழுதவும்.' },
  topics: { en: 'Topics', ms: 'Topik', zh: '主题', ta: 'தலைப்புகள்' },
  now: { en: 'Something is not working', ms: 'Ada yang tidak berfungsi', zh: '出现问题了', ta: 'ஏதோ வேலை செய்யவில்லை' },
  crumbs: { en: 'You are here', ms: 'Anda di sini', zh: '当前位置', ta: 'நீங்கள் இருக்கும் இடம்' },
  inTopic: { en: 'More in this topic', ms: 'Lagi dalam topik ini', zh: '本主题的其他指南', ta: 'இந்தத் தலைப்பில் மேலும்' },
  missing: { en: 'There is no guide at this address.', ms: 'Tiada panduan di alamat ini.', zh: '此地址没有指南。', ta: 'இந்த முகவரியில் வழிகாட்டி இல்லை.' },
  back: { en: 'See all guides', ms: 'Lihat semua panduan', zh: '查看所有指南', ta: 'அனைத்து வழிகாட்டிகளையும் காண்க' },
  stuck: { en: 'Still stuck?', ms: 'Masih buntu?', zh: '仍未解决？', ta: 'இன்னும் தீரவில்லையா?' },
  stuckP: { en: 'Write to us by email. Say which app you use and what the screen shows. Never send a password or a code.', ms: 'Tulis kepada kami melalui e-mel. Nyatakan aplikasi yang digunakan dan apa yang dipaparkan. Jangan hantar kata laluan atau kod.', zh: '请发邮件给我们，说明您使用的应用和屏幕显示的内容。切勿发送密码或验证码。', ta: 'எங்களுக்கு மின்னஞ்சல் அனுப்புங்கள். எந்தச் செயலி, திரையில் என்ன காட்டுகிறது என்று சொல்லுங்கள். கடவுச்சொல்லையோ குறியீட்டையோ அனுப்ப வேண்டாம்.' },
  what: { en: 'What to put in the email', ms: 'Apa yang perlu ditulis dalam e-mel', zh: '邮件中应写什么', ta: 'மின்னஞ்சலில் என்ன எழுத வேண்டும்' },
  status: { en: 'Is LARIS running? Service status', ms: 'Adakah LARIS berjalan? Status perkhidmatan', zh: 'LARIS 是否正常？服务状态', ta: 'LARIS இயங்குகிறதா? சேவை நிலை' },
} satisfies Record<string, Text>
const PROBLEMS = ['cannot-reach-laris', 'sign-in-problems', 'lost-phone', 'email-code-missing', 'changes-not-saved', 'windows-warning']

const Links = ({ ids, lang, current, about }: { ids: string[]; lang: Lang; current?: string; about?: boolean }) => (
  <ul className="grid gap-1">
    {ids.map(findAny).filter((a): a is Article => !!a).map(a => (
      <li key={a.id}>
        <a className="link flex min-h-11 items-center py-1 md:min-h-9" aria-current={a.id === current ? 'page' : undefined} href={`#/support/${a.id}`}>
          <span className={a.id === current ? 'font-semibold' : ''}>{t(a.title, lang)}</span>
        </a>
        {about && <p className="mb-2 text-sm text-muted">{t(a.summary, lang)}</p>}
      </li>
    ))}
  </ul>
)

function Stuck({ subject, lang }: { subject: string; lang: Lang }) {
  return (
    <section aria-labelledby="stuck" className="mt-10 border-t border-line pt-6">
      <h2 id="stuck" className="text-lg font-semibold">{t(S.stuck, lang)}</h2>
      <p className="mb-4 mt-1 max-w-2xl">{t(S.stuckP, lang)}</p>
      <ContactUs subject={subject} />
      <p className="mt-4 flex flex-wrap gap-x-6 text-sm">
        <a className="link inline-flex min-h-11 items-center" href="#/support/report-a-problem">{t(S.what, lang)}</a>
        <a className="link inline-flex min-h-11 items-center" href="/status">{t(S.status, lang)}</a>
      </p>
    </section>
  )
}

function Index({ lang }: { lang: Lang }) {
  const [q, setQ] = useState('')
  const hits = q.trim() ? EVERY.filter(a => matches(a, q)) : null
  return (
    <>
      <h1 tabIndex={-1} className="text-3xl font-bold outline-none md:text-4xl">{t(S.h1, lang)}</h1>
      <p className="mt-3 max-w-2xl text-md text-muted">{t(S.lead, lang)}</p>
      <label className="mt-6 flex max-w-2xl flex-col gap-1 text-sm font-semibold">{t(S.search, lang)}
        <input type="search" className="input min-h-12 text-base font-normal" placeholder={t(S.ph, lang)} value={q} onChange={e => setQ(e.target.value)} />
      </label>
      <p role="status" className="mt-2 min-h-6 text-sm text-muted">{hits && (hits.length ? t(S.found, lang).replace('{0}', String(hits.length)) : t(S.none, lang))}</p>
      {hits ? <Links ids={hits.map(a => a.id)} lang={lang} about /> : (
        <>
          <section aria-labelledby="now" className="mt-4 rounded-ui border border-line bg-tint p-5">
            <h2 id="now" className="mb-1 text-lg font-semibold">{t(S.now, lang)}</h2>
            <div className="[&>ul]:gap-x-8 [&>ul]:sm:grid-cols-2 [&>ul]:lg:grid-cols-3"><Links ids={PROBLEMS} lang={lang} /></div>
          </section>
          <h2 className="sr-only">{t(S.topics, lang)}</h2>
          <div className="mt-8 gap-x-12 md:columns-2">
            {TOPICS.filter(x => x.id !== 'fix').map(x => (
              <section key={x.id} aria-labelledby={`t-${x.id}`} className="mb-8 break-inside-avoid">
                <h3 id={`t-${x.id}`} className="text-lg font-semibold"><a className="inline-flex min-h-11 items-center gap-2 hover:underline" href={`#/support/${x.id}`}><Icon name={x.icon} className="size-5 text-accent" />{t(x.title, lang)}</a></h3>
                <p className="mb-1 text-sm text-muted">{t(x.desc, lang)}</p>
                <Links ids={x.ids} lang={lang} />
              </section>
            ))}
          </div>
        </>
      )}
      <Stuck subject="LARIS support" lang={lang} />
    </>
  )
}

const Crumbs = ({ topic, lang }: { topic?: Topic; lang: Lang }) => (
  <nav aria-label={t(S.crumbs, lang)} className="mb-3 flex flex-wrap items-center gap-x-2 text-sm">
    <a className="link inline-flex min-h-11 items-center" href="#/support">{t(S.title, lang)}</a>
    {topic && <><span aria-hidden>/</span><a className="link inline-flex min-h-11 items-center" href={`#/support/${topic.id}`}>{t(topic.title, lang)}</a></>}
  </nav>
)

function TopicPage({ x, lang }: { x: Topic; lang: Lang }) {
  return (
    <>
      <Crumbs lang={lang} />
      <h1 tabIndex={-1} className="text-3xl font-bold outline-none">{t(x.title, lang)}</h1>
      <p className="mb-6 mt-2 text-md text-muted">{t(x.desc, lang)}</p>
      <Links ids={x.ids} lang={lang} about />
      <Stuck subject={`LARIS support: ${x.title.en}`} lang={lang} />
    </>
  )
}

function ArticlePage({ a, lang }: { a: Article; lang: Lang }) {
  const x = topicOf(a.id)
  return (
    <>
      <Crumbs topic={x} lang={lang} />
      <div className="gap-12 lg:grid lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div>
          <h1 tabIndex={-1} className="max-w-2xl text-3xl font-bold outline-none">{t(a.title, lang)}</h1>
          <p className="mb-6 mt-2 max-w-2xl text-md text-muted">{t(a.summary, lang)}</p>
          <ArticleBody a={a} lang={lang} base="#/support" find={findAny} />
          <Stuck subject={`LARIS support: ${a.title.en}`} lang={lang} />
        </div>
        {x && (
          <nav aria-labelledby="more" className="mt-10 border-t border-line pt-6 text-sm lg:mt-0 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
            <h2 id="more" className="mb-1 font-semibold">{t(S.inTopic, lang)}</h2>
            <Links ids={x.ids} lang={lang} current={a.id} />
          </nav>
        )}
      </div>
    </>
  )
}

export function Support({ arg, dark, setDark }: { arg?: string; dark: boolean; setDark: (d: boolean) => void }) {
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
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl px-4 py-8 outline-none md:py-12">
        {topic ? <TopicPage x={topic} lang={lang} /> : a ? <ArticlePage key={a.id} a={a} lang={lang} /> : arg ? (
          <>
            <h1 tabIndex={-1} className="text-2xl font-bold outline-none">{t(S.missing, lang)}</h1>
            <p className="mt-4"><a className="btn btn-primary min-h-11" href="#/support">{t(S.back, lang)}</a></p>
          </>
        ) : <Index lang={lang} />}
      </main>
      <SiteFooter />
    </div>
  )
}
