import { Fragment, useState } from 'react'
import { EmptyState, PageHeader } from './ui'
import { t, useLang } from './i18n'
import type { Lang, Text } from './i18n'
import { ALL, txOr } from './strings'
import { ARTICLES, findArticle } from './help/articles'
import type { Article } from './help/articles'
import { searchGuides } from './help/search'
import { Figure, PictureNote, hasPictures } from './help/Figures'

const S = {
  title: { en: 'Help Center', ms: 'Pusat Bantuan', zh: '帮助中心', ta: 'உதவி மையம்' },
  desc: { en: 'Steps for every feature, in one place. Everyone sees the same articles.', ms: 'Langkah untuk setiap ciri, di satu tempat. Semua orang melihat artikel yang sama.', zh: '每项功能的步骤，集中在一处。每个人看到的文章都一样。', ta: 'ஒவ்வொரு அம்சத்துக்கும் படிகள், ஒரே இடத்தில். அனைவரும் ஒரே கட்டுரைகளைக் காண்பர்.' },
  search: { en: 'Search help', ms: 'Cari bantuan', zh: '搜索帮助', ta: 'உதவியைத் தேடு' },
  none: { en: 'No article matches that.', ms: 'Tiada artikel sepadan.', zh: '没有符合的文章。', ta: 'பொருந்தும் கட்டுரை இல்லை.' },
  noneHint: { en: 'Try a shorter word, or press Ctrl+K to search the whole app.', ms: 'Cuba perkataan lebih pendek, atau tekan Ctrl+K untuk mencari dalam seluruh aplikasi.', zh: '试试更短的词，或按 Ctrl+K 搜索整个应用。', ta: 'குறுகிய சொல்லை முயலவும், அல்லது முழுப் பயன்பாட்டிலும் தேட Ctrl+K ஐ அழுத்தவும்.' },
  missing: { en: 'No article with that name.', ms: 'Tiada artikel dengan nama itu.', zh: '没有该名称的文章。', ta: 'அந்தப் பெயரில் கட்டுரை இல்லை.' },
  all: { en: 'All help articles', ms: 'Semua artikel bantuan', zh: '所有帮助文章', ta: 'அனைத்து உதவிக் கட்டுரைகள்' },
  where: { en: 'Where to click', ms: 'Di mana untuk klik', zh: '在哪里点击', ta: 'எங்கே கிளிக் செய்வது' },
  related: { en: 'Related articles', ms: 'Artikel berkaitan', zh: '相关文章', ta: 'தொடர்புடைய கட்டுரைகள்' },
  ask: { en: 'Was something missing? Ask the owner or press Ctrl+K.', ms: 'Ada yang tertinggal? Tanya pemilik atau tekan Ctrl+K.', zh: '有遗漏吗？请询问负责人或按 Ctrl+K。', ta: 'ஏதேனும் விடுபட்டதா? உரிமையாளரிடம் கேளுங்கள் அல்லது Ctrl+K ஐ அழுத்தவும்.' },
  inEnglish: { en: 'This guide is in English.', ms: 'Panduan ini dalam bahasa Inggeris.', zh: '本指南为英文。', ta: 'இந்த வழிகாட்டி தற்போது ஆங்கிலத்தில் மட்டுமே உள்ளது.' },
  centre: { en: 'Desktop app, Android app, Enterprise and fixing problems: Support centre', ms: 'Aplikasi desktop, aplikasi Android, Enterprise dan membaiki masalah: Pusat sokongan', zh: '桌面版、安卓应用、Enterprise 与问题解决：支持中心', ta: 'டெஸ்க்டாப், Android, Enterprise, சிக்கல் தீர்வு: ஆதரவு மையம்' },
  warn: { en: 'Warning', ms: 'Amaran', zh: '警告', ta: 'எச்சரிக்கை' },
  note: { en: 'Note', ms: 'Nota', zh: '备注', ta: 'குறிப்பு' },
  owner: { en: 'Owner', ms: 'Pemilik', zh: '负责人', ta: 'உரிமையாளர்' }, staff: { en: 'Staff', ms: 'Staf', zh: '员工', ta: 'ஊழியர்' },
} satisfies Record<string, Text>

// Segments of an article's "Where to click" path that are not sidebar or account-menu labels.
const SEG: Record<string, Text> = {
  Channels: { en: '', ms: 'Saluran', zh: '渠道', ta: 'சேனல்கள்' },
  'Account menu': { en: '', ms: 'Menu akaun', zh: '账户菜单', ta: 'கணக்கு மெனு' },
  Header: { en: '', ms: 'Pengepala', zh: '页眉', ta: 'தலைப்பு' },
  'Search or jump to...': { en: '', ms: 'Cari atau lompat ke...', zh: '搜索或跳转到...', ta: 'தேடு அல்லது செல்...' },
  'Open a quote': { en: '', ms: 'Buka sebut harga', zh: '打开报价', ta: 'விலைப்புள்ளியைத் திற' },
  'Link Telegram': { en: '', ms: 'Pautkan Telegram', zh: '绑定 Telegram', ta: 'Telegram ஐ இணை' },
  'Your customer bot': { en: '', ms: 'Bot pelanggan anda', zh: '您的客户机器人', ta: 'உங்கள் வாடிக்கையாளர் பாட்' },
  'How your bot talks to customers': { en: '', ms: 'Cara bot anda bercakap dengan pelanggan', zh: '机器人如何与客户交谈', ta: 'உங்கள் பாட் வாடிக்கையாளர்களிடம் எப்படிப் பேசுகிறது' },
}
// One path segment as the user sees it: the sidebar group or item name, the account-menu entry, or the table above; the English text otherwise.
const seg = (x: string, l: Lang) => {
  const k = Object.keys(ALL).find(k => /^(nav|user)\.[a-z]+$/.test(k) && ALL[k].en === x)
  return (k && txOr(k, x)) || txOr(`nav.group.${x}`, '') || (SEG[x] && t(SEG[x], l)) || x
}

const Who = ({ a, lang }: { a: Article; lang: Lang }) => <>{a.who.map(w => <span key={w} className="badge">{t(S[w], lang)}</span>)}</>

function Index({ lang }: { lang: Lang }) {
  const [q, setQ] = useState('')
  const list = q.trim() ? searchGuides(ARTICLES, q) : ARTICLES
  return (
    <>
      <PageHeader title={t(S.title, lang)} description={t(S.desc, lang)} />
      <p className="mb-4"><a className="link inline-flex min-h-11 items-center" href="#/support">{t(S.centre, lang)}</a></p>
      <label className="mb-4 flex max-w-xl flex-col gap-1 text-sm font-semibold">{t(S.search, lang)}
        <input type="search" className="input font-normal" value={q} onChange={e => setQ(e.target.value)} />
      </label>
      <p role="status" className="sr-only">{q.trim() ? `${list.length}` : ''}</p>
      {list.length === 0 ? <EmptyState title={t(S.none, lang)} hint={t(S.noneHint, lang)} /> : (
        <ul className="grid max-w-3xl gap-2">
          {list.map(a => (
            <li key={a.id} className="card">
              <h2 className="text-base font-semibold"><a className="link" href={`#/help/${a.id}`}>{t(a.title, lang)}</a></h2>
              <p className="mt-1 text-sm text-muted">{t(a.summary, lang)}</p>
              <p className="mt-2 flex flex-wrap gap-2"><Who a={a} lang={lang} /></p>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

/** The text of an article. Also used by the public Support centre, which has more articles (`find`) and its own address (`base`). */
export function ArticleBody({ a, lang, base = '#/help', find = findArticle }: { a: Article; lang: Lang; base?: string; find?: (id: string) => Article | undefined }) {
  const rel = a.related.map(find).filter((x): x is Article => !!x)
  const english = lang === 'ta' && !a.title.ta
  return (
    <div className="grid max-w-2xl gap-4" lang={english ? 'en' : undefined}>
      {english && <p lang="ta" className="text-sm text-muted">{S.inEnglish.ta}</p>}
      {a.path.length > 0 && <p className="text-sm"><span className="font-semibold">{t(S.where, lang)}: </span>{a.path.map(x => seg(x, lang)).join(' > ')}</p>}
      {a.body.map((b, i) => 'steps' in b
        ? <ol key={i} className="help-steps">{b.steps.map((s, j) => <li key={j}><p>{t(s, lang)}</p><Figure id={`${a.id}-${i}-${j}`} lang={lang} /></li>)}</ol>
        : <Fragment key={i}>{'note' in b
          ? <p className={`help-note rounded-ui border p-3 text-sm ${b.warn ? 'border-warn bg-warn-bg text-warn' : 'border-line bg-tint'}`}><strong>{t(b.warn ? S.warn : S.note, lang)}: </strong>{t(b.note, lang)}</p>
          : <p>{t(b.p, lang)}</p>}<Figure id={`${a.id}-${i}`} lang={lang} /></Fragment>)}
      {hasPictures(a.id) && <PictureNote lang={lang} />}
      {rel.length > 0 && (
        <section aria-labelledby="rel">
          <h2 id="rel" className="mb-1 text-base font-semibold">{t(S.related, lang)}</h2>
          <ul className="grid gap-1">{rel.map(r => <li key={r.id}><a className="link inline-flex min-h-11 items-center" href={`${base}/${r.id}`}>{t(r.title, lang)}</a></li>)}</ul>
        </section>
      )}
    </div>
  )
}

function ArticleView({ a, lang }: { a: Article; lang: Lang }) {
  return (
    <>
      <PageHeader back={{ href: '#/help', label: t(S.all, lang) }} title={t(a.title, lang)} description={t(a.summary, lang)} meta={<Who a={a} lang={lang} />} />
      <article className="grid max-w-2xl gap-4">
        <ArticleBody a={a} lang={lang} />
        <p className="text-sm text-muted">{t(S.ask, lang)}</p>
      </article>
    </>
  )
}

export function HelpView({ arg }: { arg?: string }) {
  const [lang] = useLang()
  if (!arg) return <Index lang={lang} />
  const a = findArticle(arg)
  if (a) return <ArticleView a={a} lang={lang} />
  return (
    <>
      <PageHeader title={t(S.title, lang)} />
      <EmptyState title={t(S.missing, lang)} action={{ label: t(S.all, lang), href: '#/help' }} />
    </>
  )
}
