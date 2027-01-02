import { useEffect, useMemo, useState } from 'react'
import { findAny } from './help/support'
import { Icon } from './icons'
import { t, useLang } from './i18n'
import type { Lang, Text } from './i18n'
import { fits, REASONS, reasonOf, slug, TOPIC } from './fixes'
import type { Reason } from './fixes'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'

// #/problems: every message LARIS can show, sorted and searchable, and what to do about it. The causes are in fixes.ts.
// #/problems/<cause>: why and how to repair it. ?m=<message>: the same page under the words of one message. ?q=<words of an error>: from an error in LARIS straight to its page. ?s=<search>.
// Nothing typed here leaves the browser: the list comes down whole and is searched on this device.
const S = {
  h1: { en: 'Problems and fixes', ms: 'Masalah dan penyelesaian', zh: '问题与解决方法', ta: 'சிக்கல்களும் தீர்வுகளும்' },
  lead: { en: 'Every message LARIS can show you, why it comes, and what to do. Type the words you see.', ms: 'Setiap mesej yang boleh dipaparkan LARIS, sebabnya, dan apa yang perlu dibuat. Taip perkataan yang anda lihat.', zh: 'LARIS 可能显示的每条提示、原因和处理方法。输入您看到的文字即可。', ta: 'LARIS காட்டக்கூடிய ஒவ்வொரு செய்தியும், அதன் காரணமும், என்ன செய்ய வேண்டும் என்பதும். நீங்கள் காணும் சொற்களைத் தட்டச்சு செய்யுங்கள்.' },
  find: { en: 'Search problems and messages', ms: 'Cari masalah dan mesej', zh: '搜索问题和提示', ta: 'சிக்கல்களையும் செய்திகளையும் தேடுங்கள்' },
  ph: { en: 'For example: code is not right', ms: 'Contohnya: kod tidak betul', zh: '例如：验证码不正确', ta: 'எடுத்துக்காட்டு: குறியீடு சரியில்லை' },
  sort: { en: 'Sorted by', ms: 'Disusun mengikut', zh: '排序', ta: 'வரிசை' }, byTopic: { en: 'Topic', ms: 'Topik', zh: '主题', ta: 'தலைப்பு' }, byName: { en: 'A to Z', ms: 'A hingga Z', zh: '按字顺', ta: 'அகர வரிசை' },
  topics: { en: 'Topics', ms: 'Topik', zh: '主题', ta: 'தலைப்புகள்' },
  all: { en: 'All {0} messages', ms: 'Semua {0} mesej', zh: '全部 {0} 条提示', ta: 'அனைத்து {0} செய்திகளும்' },
  found: { en: '{0} found', ms: '{0} ditemui', zh: '找到 {0} 条', ta: '{0} கிடைத்தன' },
  more: { en: 'Type one more word to see fewer.', ms: 'Taip satu lagi perkataan untuk mengecilkan senarai.', zh: '再输入一个词可缩小范围。', ta: 'குறைக்க இன்னொரு சொல்லைத் தட்டச்சு செய்யுங்கள்.' },
  none: { en: 'Nothing fits these words. Try one word of the message, or tell us about it.', ms: 'Tiada yang sepadan. Cuba satu perkataan daripada mesej itu, atau beritahu kami.', zh: '没有符合的内容。请试试提示中的一个词，或告诉我们。', ta: 'எதுவும் பொருந்தவில்லை. செய்தியின் ஒரு சொல்லை முயற்சிக்கவும், அல்லது எங்களிடம் சொல்லுங்கள்.' },
  back: { en: 'All problems', ms: 'Semua masalah', zh: '所有问题', ta: 'அனைத்துச் சிக்கல்களும்' },
  part: { en: 'This message belongs to:', ms: 'Mesej ini tergolong dalam:', zh: '此提示属于：', ta: 'இந்தச் செய்தி சேர்ந்தது:' },
  why: { en: 'Why this happens', ms: 'Mengapa ini berlaku', zh: '为什么会这样', ta: 'இது ஏன் நிகழ்கிறது' }, fix: { en: 'What to do', ms: 'Apa yang perlu dibuat', zh: '怎么处理', ta: 'என்ன செய்ய வேண்டும்' },
  related: { en: 'Read more', ms: 'Baca lagi', zh: '延伸阅读', ta: 'மேலும் படிக்க' }, others: { en: 'Messages with the same cause', ms: 'Mesej dengan sebab yang sama', zh: '同一原因的提示', ta: 'அதே காரணமுள்ள செய்திகள்' },
  still: { en: 'Still not working?', ms: 'Masih tidak berfungsi?', zh: '仍未解决？', ta: 'இன்னும் சரியாகவில்லையா?' },
  stillP: { en: 'Tell us what you did and the time. Our team answers on a private page.', ms: 'Beritahu kami apa yang anda buat dan masanya. Pasukan kami menjawab di halaman peribadi.', zh: '告诉我们您做了什么以及时间，我们的团队会在专属页面答复。', ta: 'நீங்கள் செய்ததையும் நேரத்தையும் சொல்லுங்கள். எங்கள் குழு தனிப்பட்ட பக்கத்தில் பதிலளிக்கும்.' },
  tell: { en: 'Report this problem', ms: 'Laporkan masalah ini', zh: '报告此问题', ta: 'இந்தச் சிக்கலைத் தெரிவிக்கவும்' },
  inEn: { en: 'In English', ms: 'Dalam bahasa Inggeris', zh: '英文原文', ta: 'ஆங்கிலத்தில்' },
  off: { en: 'The list of messages did not load. The causes below still help.', ms: 'Senarai mesej tidak dapat dimuatkan. Sebab di bawah masih membantu.', zh: '提示列表未能加载，下面的原因说明仍可参考。', ta: 'செய்திகளின் பட்டியல் ஏற்றப்படவில்லை. கீழுள்ள காரணங்கள் இன்னும் உதவும்.' },
} satisfies Record<string, Text>

type Row = { key: string; text: Record<Lang, string>; why: Reason }
const shown = (s: string) => s.replace(/\{\}/g, '…')
const url = (m: Row) => `#/problems/${m.why.id}?m=${m.key}`
let kept: Promise<Row[]> | undefined  // one download for a visit
const load = () => kept ??= fetch('/problems.tsv').then(async a => {
  if (!a.ok || !a.headers.get('content-type')?.includes('tab-separated')) throw new Error(String(a.status))
  return (await a.text()).split(/\r?\n/).slice(1).flatMap(l => { const [en, ms, zh, ta] = l.split('\t'), why = en && reasonOf(en); return why ? [{ key: slug(en), text: { en, ms, zh, ta }, why }] : [] })
}).catch(e => { kept = undefined; throw e })

const Messages = ({ rows, lang }: { rows: Row[]; lang: Lang }) => <ul className="pb-list">{rows.map(m => <li key={m.text.en}><a href={url(m)}>{shown(m.text[lang])}</a></li>)}</ul>
const Causes = ({ list, lang }: { list: Reason[]; lang: Lang }) => <ul className="pb-causes">{list.map(x => <li key={x.id}><a href={`#/problems/${x.id}`}><Icon name="right" className="size-4" /><span>{t(x.h, lang)}</span></a></li>)}</ul>

function Article({ x, m, said, rows, lang }: { x: Reason; m?: Row; said?: string; rows: Row[]; lang: Lang }) {
  const title = said ?? (m ? shown(m.text[lang]) : t(x.h, lang)), guide = findAny(x.guide), same = rows.filter(k => k.why === x && k !== m)
  useEffect(() => { document.title = `${title} · LARIS` }, [title])
  return (
    <article className="pb-art">
      <a className="pb-back" href="#/problems"><Icon name="back" className="size-4" />{t(S.back, lang)}</a>
      <h1 tabIndex={-1} className="outline-none">{title}</h1>
      {m && <p className="pb-of">{t(S.part, lang)} <a className="link" href={`#/problems/${x.id}`}>{t(x.h, lang)}</a></p>}
      <section><h2>{t(S.why, lang)}</h2><p>{t(x.why, lang)}</p></section>
      <section><h2>{t(S.fix, lang)}</h2><ol>{x.steps.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ol></section>
      {guide && <section><h2>{t(S.related, lang)}</h2><a className="link" href={`#/support/${guide.id}`}>{t(guide.title, lang)}</a></section>}
      <section className="pb-still"><h2>{t(S.still, lang)}</h2><p>{t(S.stillP, lang)}</p><a className="lp-btn sec-go" href={`#/report?kind=problem&title=${encodeURIComponent(title.slice(0, 140))}`}>{t(S.tell, lang)}</a></section>
      {m && lang !== 'en' && <p className="pb-of">{t(S.inEn, lang)}: <span lang="en">{shown(m.text.en)}</span></p>}
      {!!same.length && <details className="pb-all" open={!m || undefined}><summary>{t(S.others, lang)} ({same.length})<Icon name="down" className="size-4" /></summary><Messages rows={same} lang={lang} /></details>}
    </article>
  )
}

export function Problems({ arg, dark, setDark }: { arg?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [rows, setRows] = useState<Row[]>(), [off, setOff] = useState(false)
  const [id, more] = (arg ?? '').split('?'), q = new URLSearchParams(more ?? location.hash.split('?')[1] ?? '')
  const [find, setFind] = useState(q.get('s') ?? ''), [az, setAz] = useState(false)
  useEffect(() => { let on = true; load().then(r => { if (on) setRows(r) }, () => { if (on) setOff(true) }); return () => { on = false } }, [])
  useEffect(() => { setFind(q.get('s') ?? '') }, [q.get('s')])  // a link to a search while the page is open
  const said = id ? null : q.get('q')
  const from = useMemo(() => said && rows ? rows.filter(m => Object.values(m.text).some(s => fits(s, said))).sort((a, b) => b.text.en.replace(/\{\}/g, '').length - a.text.en.replace(/\{\}/g, '').length)[0] : undefined, [said, rows])
  const words = (find || (said && !from ? said : '')).toLowerCase().split(/\s+/).filter(Boolean)
  const has = (...s: string[]) => { const all = s.join(' ').toLowerCase(); return words.every(w => all.includes(w)) }
  const list = rows ?? [], sorted = useMemo(() => [...(rows ?? [])].sort((a, b) => a.text[lang].localeCompare(b.text[lang], lang)), [rows, lang])
  const x = REASONS.find(k => k.id === id), m = from ?? (x && q.get('m') ? list.find(k => k.why === x && k.key === q.get('m')) : undefined), open = from?.why ?? x
  const hits = words.length ? sorted.filter(k => has(k.text[lang], k.text.en)) : [], causes = words.length ? REASONS.filter(k => has(t(k.h, lang), k.h.en, t(k.why, lang))) : []
  useEffect(() => { if (!open) document.title = `${t(S.h1, lang)} · LARIS` }, [open, lang])
  useEffect(() => { scrollTo(0, 0) }, [id, more])
  const type = (v: string) => { setFind(v); history.replaceState(history.state, '', v ? `#/problems?s=${encodeURIComponent(v)}` : './fixes') }
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="ent mx-auto outline-none"><div className="ent-sheet pb">
        {open ? <Article key={`${open.id}${m?.key}`} x={open} m={m} said={from ? said! : undefined} rows={list} lang={lang} /> : <>
          <section className="pb-top"><h1 tabIndex={-1} className="outline-none">{t(S.h1, lang)}</h1><p className="ent-lead">{t(S.lead, lang)}</p>
            <div className="pb-find"><Icon name="search" className="size-5" /><input type="search" className="sup-search" aria-label={t(S.find, lang)} placeholder={t(S.ph, lang)} value={find || (said && !from ? said : '')} onChange={e => type(e.target.value)} /></div>
            {off && <p role="status">{t(S.off, lang)}</p>}
          </section>
          {words.length ? <section aria-live="polite">
            <p className="pb-of">{hits.length + causes.length ? t(S.found, lang).replace('{0}', String(hits.length + causes.length)) : t(S.none, lang)}{hits.length > 60 && ` ${t(S.more, lang)}`}</p>
            {!!causes.length && <Causes list={causes} lang={lang} />}<Messages rows={hits.slice(0, 60)} lang={lang} />
            {!(hits.length + causes.length) && !!rows && <a className="link" href={`#/report?kind=problem&title=${encodeURIComponent((find || said || '').slice(0, 140))}`}>{t(S.tell, lang)}</a>}
          </section> : <>
            {!!rows && <div className="ent-seg pb-sort" role="radiogroup" aria-label={t(S.sort, lang)}>{([[false, S.byTopic], [true, S.byName]] as const).map(([v, l]) => <label key={l.en}><input type="radio" name="pb-sort" checked={az === v} onChange={() => setAz(v)} /><span>{t(l, lang)}</span></label>)}</div>}
            {az ? <Messages rows={sorted} lang={lang} /> : <div className="pb-body">
              <nav aria-label={t(S.topics, lang)}><ul>{TOPIC.map(([k, h]) => <li key={k}><a className="sup-link" href={`#pb-${k}`} onClick={e => { e.preventDefault(); const to = document.getElementById(`pb-${k}`); to?.scrollIntoView(); to?.focus({ preventScroll: true }) }}>{t(h, lang)}</a></li>)}</ul></nav>
              <div>{TOPIC.map(([k, h]) => { const mine = sorted.filter(m => m.why.topic === k); return (
                <section key={k} aria-labelledby={`pb-${k}`}><h2 id={`pb-${k}`} tabIndex={-1} className="outline-none">{t(h, lang)}</h2><Causes list={REASONS.filter(r => r.topic === k)} lang={lang} />
                  {!!mine.length && <details className="pb-all"><summary>{t(S.all, lang).replace('{0}', String(mine.length))}<Icon name="down" className="size-4" /></summary><Messages rows={mine} lang={lang} /></details>}</section>) })}</div>
            </div>}
          </>}
        </>}
      </div></main>
      <SiteFooter dark={dark} />
    </div>
  )
}
