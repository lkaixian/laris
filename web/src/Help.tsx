import { DocTable } from './DocTable'
import { Fragment, useState } from 'react'
import { Code, Segments } from './Code'
import { t } from './i18n'
import type { Lang, Text } from './i18n'
import { ALL, txOr } from './strings'
import { findAny } from './help/support'
import type { Article, Sample } from './help/articles'
import { Figure, PictureNote, hasPictures } from './help/Figures'

const S = {
  where: { en: 'Where to click', ms: 'Di mana untuk klik', zh: '在哪里点击', ta: 'எங்கே கிளிக் செய்வது' },
  related: { en: 'Related articles', ms: 'Artikel berkaitan', zh: '相关文章', ta: 'தொடர்புடைய கட்டுரைகள்' },
  inEnglish: { en: 'This guide is in English.', ms: 'Panduan ini dalam bahasa Inggeris.', zh: '本指南为英文。', ta: 'இந்த வழிகாட்டி தற்போது ஆங்கிலத்தில் மட்டுமே உள்ளது.' },
  computer: { en: 'Kind of computer', ms: 'Jenis komputer', zh: '电脑类型', ta: 'கணினி வகை' },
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

// Samples for several kinds of computer: the choice holds for the whole guide.
function Samples({ of, id, os, setOs, lang }: { of: Sample[]; id: string; os: string; setOs: (v: string) => void; lang: Lang }) {
  const at = of.find(c => c.name.en === os) ?? of[0]
  return (
    <div className="sup-code grid min-w-0 gap-2">
      {of.length > 1 && <Segments label={t(S.computer, lang)} name={id} of={of.map(c => [c.name.en, t(c.name, lang)] as const)} value={at.name.en} set={setOs} />}
      <Code name={t(at.name, lang)}>{at.text}</Code>
    </div>
  )
}

/** The text of one Support guide (Support.tsx). */
export function ArticleBody({ a, lang }: { a: Article; lang: Lang }) {
  const rel = a.related.map(findAny).filter((x): x is Article => !!x)
  const [os, setOs] = useState(/Linux(?!.*Android)/.test(navigator.userAgent) ? 'Linux' : 'Windows')
  const english = lang === 'ta' && !a.title.ta
  return (
    <div className="grid max-w-2xl gap-4" lang={english ? 'en' : undefined}>
      {english && <p lang="ta" className="text-sm text-muted">{S.inEnglish.ta}</p>}
      {a.path.length > 0 && <p className="text-sm"><span className="font-semibold">{t(S.where, lang)}: </span>{a.path.map(x => seg(x, lang)).join(' > ')}{' '}<span className="ml-1 inline-flex gap-2 align-middle"><Who a={a} lang={lang} /></span></p>}
      {a.body.map((b, i) => 'steps' in b
        ? <ol key={i} className="help-steps">{b.steps.map((s, j) => <li key={j}><p>{t(s, lang)}</p><Figure id={`${a.id}-${i}-${j}`} lang={lang} /></li>)}</ol>
        : 'h' in b ? <h2 key={i} className="mt-4 text-xl font-bold tracking-tight">{t(b.h, lang)}</h2>
        : 'code' in b ? <Samples key={i} of={b.code} id={`${a.id}-${i}`} os={os} setOs={setOs} lang={lang} />
        : 'table' in b ? <DocTable key={i} head={b.table.head.map(h => t(h, lang))} rows={b.table.rows.map(r => r.map(c => /^laris /.test(c.en) ? <code>{c.en}</code> : t(c, lang)))} />
        : <Fragment key={i}>{'note' in b
          ? <p className={`help-note rounded-ui border p-3 text-sm ${b.warn ? 'border-warn bg-warn-bg text-warn' : 'border-line bg-tint'}`}><strong>{t(b.warn ? S.warn : S.note, lang)}: </strong>{t(b.note, lang)}</p>
          : <p>{t(b.p, lang)}</p>}<Figure id={`${a.id}-${i}`} lang={lang} /></Fragment>)}
      {hasPictures(a.id) && <PictureNote lang={lang} />}
      {rel.length > 0 && (
        <section aria-labelledby="rel">
          <h2 id="rel" className="mb-1 text-base font-semibold">{t(S.related, lang)}</h2>
          <ul className="grid gap-1">{rel.map(r => <li key={r.id}><a className="link inline-flex min-h-11 items-center" href={`#/support/${r.id}`}>{t(r.title, lang)}</a></li>)}</ul>
        </section>
      )}
    </div>
  )
}
