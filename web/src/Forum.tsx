import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { api, getToken, publicApi } from './api'
import { keepAfter } from './after'
import { Icon } from './icons'
import { t, useLang } from './i18n'
import type { Lang, Text } from './i18n'
import { ConfirmDialog } from './kit'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { Choice, Problem, when } from './ticketKit'
import { useToast } from './Toast'
import { msg, Skeleton } from './ui'

// #/forum: everybody reads, a signed-in person writes under a name they choose (src/api/forum.py). #/forum/<number>: one topic. #/forum/new. #/forum/check: what waits for our team.
// Words are shown as they were typed: no link is made clickable, so there is nothing in it for spam.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h1: x('Forum', 'Forum', '论坛', 'மன்றம்'),
  lead: x('Ask other shops and the LARIS team, or show what you made. Everybody can read it; you need a LARIS account to write.', 'Tanya kedai lain dan pasukan LARIS, atau tunjukkan hasil anda. Semua orang boleh membacanya; anda perlu akaun LARIS untuk menulis.', '向其他商家和 LARIS 团队提问，或展示您的作品。人人可读，发帖需要 LARIS 账户。', 'மற்ற கடைகளிடமும் LARIS குழுவிடமும் கேளுங்கள், அல்லது நீங்கள் செய்ததைக் காட்டுங்கள். அனைவரும் படிக்கலாம்; எழுத LARIS கணக்கு தேவை.'),
  write: x('Write a topic', 'Tulis topik', '发起主题', 'தலைப்பு எழுதுங்கள்'), signIn: x('Sign in to write', 'Log masuk untuk menulis', '登录后发帖', 'எழுத உள்நுழையவும்'),
  find: x('Search the Forum', 'Cari dalam Forum', '搜索论坛', 'மன்றத்தில் தேடுங்கள்'), show: x('Show', 'Tunjuk', '显示', 'காட்டு'), all: x('All', 'Semua', '全部', 'அனைத்தும்'),
  question: x('Questions', 'Soalan', '提问', 'கேள்விகள்'), idea: x('Ideas', 'Cadangan', '建议', 'யோசனைகள்'), made: x('Show your work', 'Tunjuk hasil anda', '作品展示', 'உங்கள் படைப்புகள்'), news: x('News', 'Berita', '新闻', 'செய்திகள்'),
  empty: x('Nothing here yet. Be the first to write.', 'Belum ada apa-apa. Jadilah yang pertama menulis.', '这里还没有内容，来发第一帖吧。', 'இங்கே இன்னும் எதுவும் இல்லை. முதலில் எழுதுங்கள்.'), none: x('No topic has these words.', 'Tiada topik dengan perkataan ini.', '没有包含这些词的主题。', 'இந்தச் சொற்களுடன் தலைப்பு இல்லை.'),
  answers: x('Answers: {0}', 'Jawapan: {0}', '回复：{0}', 'பதில்கள்: {0}'), byTeam: x('Answered by LARIS', 'Dijawab oleh LARIS', 'LARIS 已回复', 'LARIS பதிலளித்தது'), closed: x('Closed', 'Ditutup', '已关闭', 'மூடப்பட்டது'),
  newer: x('Newer', 'Lebih baharu', '较新', 'புதியவை'), older: x('Older', 'Lebih lama', '较早', 'பழையவை'), back: x('All topics', 'Semua topik', '所有主题', 'அனைத்துத் தலைப்புகள்'),
  team: x('LARIS team', 'Pasukan LARIS', 'LARIS 团队', 'LARIS குழு'), former: x('Former member', 'Bekas ahli', '前成员', 'முன்னாள் உறுப்பினர்'),
  hidden: x('Our team has hidden this post, or is looking at it.', 'Pasukan kami telah menyembunyikan tulisan ini, atau sedang menyemaknya.', '此帖已被我们的团队隐藏，或正在审核。', 'எங்கள் குழு இந்தப் பதிவை மறைத்துள்ளது, அல்லது பார்த்துக்கொண்டிருக்கிறது.'), taken: x('The writer took this back.', 'Penulis telah menarik balik tulisan ini.', '作者已撤回此内容。', 'எழுதியவர் இதைத் திரும்பப் பெற்றார்.'),
  yours: x('Your answer', 'Jawapan anda', '您的回复', 'உங்கள் பதில்'), send: x('Send answer', 'Hantar jawapan', '发送回复', 'பதிலை அனுப்பு'), shut: x('This topic is closed, so nobody can answer any more.', 'Topik ini ditutup, jadi tiada sesiapa boleh menjawab lagi.', '此主题已关闭，无法再回复。', 'இந்தத் தலைப்பு மூடப்பட்டது, எனவே இனி யாரும் பதிலளிக்க முடியாது.'),
  kind: x('What is it?', 'Apakah ia?', '类型', 'இது என்ன?'), title: x('Title', 'Tajuk', '标题', 'தலைப்பு'), titlePh: x('How do I print a quote?', 'Bagaimana mencetak sebut harga?', '如何打印报价单？', 'விலைப்புள்ளியை எப்படி அச்சிடுவது?'), text: x('Your text', 'Teks anda', '内容', 'உங்கள் உரை'), post: x('Publish the topic', 'Terbitkan topik', '发布主题', 'தலைப்பை வெளியிடு'),
  open: x('Everybody can read this, without an account. Leave out names, phone numbers and prices of your customers.', 'Semua orang boleh membacanya tanpa akaun. Jangan tulis nama, nombor telefon dan harga pelanggan anda.', '任何人无需账户即可阅读。请勿写入顾客的姓名、电话和价格。', 'கணக்கு இல்லாமலும் அனைவரும் இதைப் படிக்கலாம். உங்கள் வாடிக்கையாளர்களின் பெயர், தொலைபேசி எண், விலைகளை எழுத வேண்டாம்.'),
  name: x('Your name in the Forum', 'Nama anda dalam Forum', '您在论坛中的名称', 'மன்றத்தில் உங்கள் பெயர்'), nameP: x('Others see this name only, not your account or your business. A nickname is fine.', 'Orang lain hanya melihat nama ini, bukan akaun atau perniagaan anda. Nama samaran pun boleh.', '他人只会看到此名称，看不到您的账户或商家。可以使用昵称。', 'மற்றவர்கள் இந்தப் பெயரை மட்டுமே காண்பார்கள்; உங்கள் கணக்கையோ வணிகத்தையோ அல்ல. புனைபெயரும் சரி.'),
  as: x('You write as {0}.', 'Anda menulis sebagai {0}.', '您以 {0} 的名义发帖。', 'நீங்கள் {0} ஆக எழுதுகிறீர்கள்.'), change: x('Change name', 'Tukar nama', '更改名称', 'பெயரை மாற்று'),
  del: x('Delete', 'Padam', '删除', 'நீக்கு'), delH: x('Delete your post?', 'Padam tulisan anda?', '删除您的帖子？', 'உங்கள் பதிவை நீக்கவா?'), delP: x('It cannot be brought back. Answers of others stay.', 'Ia tidak boleh dikembalikan. Jawapan orang lain kekal.', '删除后无法恢复。他人的回复会保留。', 'அதை மீட்க முடியாது. மற்றவர்களின் பதில்கள் இருக்கும்.'),
  rep: x('Report', 'Lapor', '举报', 'புகாரளி'), repH: x('What is wrong with this post?', 'Apa masalah dengan tulisan ini?', '此帖有什么问题？', 'இந்தப் பதிவில் என்ன தவறு?'), spam: x('Spam or advertising', 'Spam atau iklan', '垃圾信息或广告', 'ஸ்பேம் அல்லது விளம்பரம்'), rude: x('Rude or hateful', 'Kasar atau berbaur kebencian', '粗鲁或仇恨言论', 'அவமரியாதை அல்லது வெறுப்பு'), priv: x('Shows private details', 'Mendedahkan maklumat peribadi', '泄露私人信息', 'தனிப்பட்ட விவரங்களைக் காட்டுகிறது'), other: x('Something else', 'Lain-lain', '其他', 'வேறு'),
  thanks: x('Thank you. Our team will look at it.', 'Terima kasih. Pasukan kami akan menyemaknya.', '谢谢，我们的团队会处理。', 'நன்றி. எங்கள் குழு அதைப் பார்க்கும்.'), cancel: x('Cancel', 'Batal', '取消', 'ரத்து செய்'),
  check: x('Posts to check', 'Tulisan untuk disemak', '待审核帖子', 'சரிபார்க்க வேண்டிய பதிவுகள்'), clean: x('Nothing waits. No post is reported or hidden.', 'Tiada yang menunggu. Tiada tulisan dilaporkan atau disembunyikan.', '没有待处理内容。', 'எதுவும் காத்திருக்கவில்லை.'), isHidden: x('Hidden now', 'Kini tersembunyi', '现已隐藏', 'இப்போது மறைக்கப்பட்டுள்ளது'), see: x('Open the topic', 'Buka topik', '打开主题', 'தலைப்பைத் திற'),
  hide: x('Hide', 'Sembunyi', '隐藏', 'மறை'), fine: x('It is fine, show it', 'Ia tidak mengapa, tunjukkan', '没问题，显示', 'சரிதான், காட்டு'), close: x('Close topic', 'Tutup topik', '关闭主题', 'தலைப்பை மூடு'), reopen: x('Open again', 'Buka semula', '重新打开', 'மீண்டும் திற'), block: x('Block the writer', 'Sekat penulis', '禁止作者发帖', 'எழுதியவரைத் தடு'), unblock: x('Let them write again', 'Benarkan menulis semula', '恢复发帖', 'மீண்டும் எழுத அனுமதி'),
  sure: x('Are you sure?', 'Adakah anda pasti?', '确定吗？', 'உறுதியா?'), blockP: x('They cannot write any more, and everything they wrote is hidden.', 'Mereka tidak boleh menulis lagi, dan semua tulisan mereka disembunyikan.', '对方将无法再发帖，且其所有内容都会被隐藏。', 'அவர்கள் இனி எழுத முடியாது; எழுதிய அனைத்தும் மறைக்கப்படும்.'), goneP: x('This removes it for good. The first post takes the whole topic with it.', 'Ini membuangnya selamanya. Tulisan pertama membawa seluruh topik bersamanya.', '将永久删除。删除首帖会删除整个主题。', 'இது நிரந்தரமாக நீக்கும். முதல் பதிவு முழுத் தலைப்பையும் நீக்கும்.'),
}
type Cat = 'question' | 'idea' | 'show' | 'news'
const CATS: [Cat, Text][] = [['question', S.question], ['idea', S.idea], ['show', S.made], ['news', S.news]]
const ONE: [Cat, Text][] = [['question', x('A question', 'Soalan', '提问', 'கேள்வி')], ['idea', x('An idea', 'Cadangan', '建议', 'யோசனை')], ['show', x('Something I made', 'Hasil saya', '我的作品', 'நான் செய்தது')], ['news', S.news]]
const WHY: [Why, Text][] = [['spam', S.spam], ['rude', S.rude], ['private', S.priv], ['other', S.other]]
type Why = 'spam' | 'rude' | 'private' | 'other'
type Row = { id: number; cat: Cat; title: string; closed: boolean; last_at: string; name: string | null; team: boolean; answers: number; team_answered: boolean }
type Post = { id: number; first: boolean; by: number | null; name: string | null; team: boolean; hidden: boolean; body: string | null; created_at: string }
type Topic = { id: number; cat: Cat; title: string; closed: boolean; created_at: string; posts: Post[] }
type Mine = { me: { id: number; name: string; blocked: boolean } | null; team: boolean }
type Held = { id: number; topic_id: number; title: string; body: string | null; hidden: boolean; created_at: string; name: string | null; blocked: boolean; reports: Partial<Record<Why, number>> }
const catName = (c: Cat, lang: Lang) => t(CATS.find(k => k[0] === c)![1], lang)
const area = 'input min-h-40 w-full py-2 text-base', lab = 'mb-1.5 block text-base font-semibold'

const SignIn = ({ lang, to = location.hash }: { lang: Lang; to?: string }) => <a className="lp-btn sec-go" href="#/login" onClick={() => keepAfter(to)}>{t(S.signIn, lang)}</a>

/** The name others see: asked once, before the first post. */
function Name({ mine, onMine, lang }: { mine: Mine; onMine: (m: Mine) => void; lang: Lang }) {
  const [edit, setEdit] = useState(!mine.me), [name, setName] = useState(mine.me?.name ?? ''), [bad, setBad] = useState(''), [busy, setBusy] = useState(false)
  const save = () => { if (busy || name.trim().length < 2) return; setBusy(true); setBad(''); api<Mine>('PUT', '/forum/me', { name }).then(m => { onMine(m); setEdit(false) }, e => setBad(msg(e))).finally(() => setBusy(false)) }
  if (!edit) return <p className="text-base">{t(S.as, lang).replace('{0}', mine.me!.name)} <button type="button" className="link min-h-11" onClick={() => setEdit(true)}>{t(S.change, lang)}</button></p>
  return (
    <div className="fo-name"><label className={lab} htmlFor="fo-name">{t(S.name, lang)}</label><p id="fo-name-p" className="mb-2 text-base text-muted">{t(S.nameP, lang)}</p>
      <div className="flex flex-wrap gap-3"><input id="fo-name" className="input min-h-11 w-64 max-w-full text-base" aria-describedby="fo-name-p" maxLength={40} autoComplete="nickname" value={name} onChange={e => setName(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); save() } }} />
        <button type="button" className="btn min-h-11" aria-disabled={busy || name.trim().length < 2 || undefined} onClick={save}>{t({ en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, lang)}</button></div>
      {bad && <div className="mt-3"><Problem>{bad}</Problem></div>}</div>
  )
}

function List({ lang }: { lang: Lang }) {
  const q = new URLSearchParams(location.hash.split('?')[1] ?? '')
  const [find, setFind] = useState(q.get('q') ?? ''), [cat, setCat] = useState<Cat | 'all'>('all'), [page, setPage] = useState(0), [d, setD] = useState<{ rows: Row[]; more: boolean }>(), [bad, setBad] = useState('')
  useEffect(() => {
    const stop = new AbortController()
    const id = setTimeout(() => publicApi<{ rows: Row[]; more: boolean }>('GET', `/forum?page=${page}&q=${encodeURIComponent(find.trim())}${cat === 'all' ? '' : `&cat=${cat}`}`, undefined, { signal: stop.signal }).then(v => { setD(v); setBad('') }, e => { if (!stop.signal.aborted) setBad(msg(e)) }), find ? 250 : 0)
    return () => { clearTimeout(id); stop.abort() }
  }, [find, cat, page])
  const go = (n: number) => { setPage(n); scrollTo(0, 0) }
  return (
    <>
      <section className="pb-top"><h1 tabIndex={-1} className="outline-none">{t(S.h1, lang)}</h1><p className="ent-lead">{t(S.lead, lang)}</p>
        <div className="mt-6">{getToken() ? <a className="lp-btn sec-go" href="#/forum/new">{t(S.write, lang)}</a> : <SignIn lang={lang} to="#/forum/new" />}</div>
      </section>
      <section className="grid gap-5">
        <div className="pb-find !mt-0"><Icon name="search" className="size-5" /><input type="search" className="sup-search" aria-label={t(S.find, lang)} placeholder={t(S.find, lang)} maxLength={80} value={find} onChange={e => { setFind(e.target.value); setPage(0) }} /></div>
        <div className="ent-seg pb-sort" role="radiogroup" aria-label={t(S.show, lang)}>{([['all', S.all], ...CATS] as [Cat | 'all', Text][]).map(([k, l]) => <label key={k}><input type="radio" name="fo-cat" checked={cat === k} onChange={() => { setCat(k); setPage(0) }} /><span>{t(l, lang)}</span></label>)}</div>
        {bad ? <Problem>{bad}</Problem> : !d ? <Skeleton rows={5} /> : !d.rows.length ? <p role="status" className="pb-of">{t(find || page ? S.none : S.empty, lang)}</p> : (
          <ul className="fo-list">{d.rows.map(r => (
            <li key={r.id}><a href={`#/forum/${r.id}`}><strong>{r.title}</strong>
              <span>{[catName(r.cat, lang), r.team ? t(S.team, lang) : r.name ?? t(S.former, lang), t(S.answers, lang).replace('{0}', String(r.answers)), when(r.last_at)].join(' · ')}</span>
              {(r.team_answered || r.closed) && <span className="fo-marks">{r.team_answered && <em><Icon name="check" className="size-3.5" />{t(S.byTeam, lang)}</em>}{r.closed && <em><Icon name="lock" className="size-3.5" />{t(S.closed, lang)}</em>}</span>}</a></li>))}</ul>)}
        {d && (page > 0 || d.more) && <div className="flex gap-3">{page > 0 && <button type="button" className="btn min-h-11" onClick={() => go(page - 1)}>{t(S.newer, lang)}</button>}{d.more && <button type="button" className="btn min-h-11" onClick={() => go(page + 1)}>{t(S.older, lang)}</button>}</div>}
      </section>
    </>
  )
}

function Write({ mine, onMine, lang }: { mine: Mine; onMine: (m: Mine) => void; lang: Lang }) {
  const [cat, setCat] = useState<Cat>('question'), [title, setTitle] = useState(''), [text, setText] = useState(''), [bad, setBad] = useState(''), [busy, setBusy] = useState(false)
  const send = (e: FormEvent) => { e.preventDefault(); if (busy) return; setBusy(true); setBad(''); api<Topic>('POST', '/forum', { cat, title, text }).then(v => { location.replace(`#/forum/${v.id}`) }, err => { setBad(msg(err)); setBusy(false) }) }
  return (
    <form className="fo-form" onSubmit={send}>
      <h1 tabIndex={-1} className="outline-none">{t(S.write, lang)}</h1>
      <Name mine={mine} onMine={onMine} lang={lang} />
      <Choice legend={t(S.kind, lang)} name="fo-kind" list={mine.team ? ONE : ONE.slice(0, 3)} value={cat} onChange={setCat} />
      <div><label className={lab} htmlFor="fo-title">{t(S.title, lang)}</label><input id="fo-title" className="input min-h-11 w-full text-base" required minLength={3} maxLength={140} placeholder={t(S.titlePh, lang)} value={title} onChange={e => setTitle(e.target.value)} /></div>
      <div><label className={lab} htmlFor="fo-text">{t(S.text, lang)}</label><p id="fo-open" className="mb-2 text-base text-muted">{t(S.open, lang)}</p><textarea id="fo-text" className={area} aria-describedby="fo-open" required minLength={3} maxLength={5000} value={text} onChange={e => setText(e.target.value)} /></div>
      {bad && <Problem>{bad}</Problem>}
      <div><button className="lp-btn sec-go" disabled={busy || !mine.me}>{t(S.post, lang)}</button></div>
    </form>
  )
}

function Read({ id, mine, onMine, lang }: { id: string; mine?: Mine; onMine: (m: Mine) => void; lang: Lang }) {
  const toast = useToast()
  const [d, setD] = useState<Topic>(), [bad, setBad] = useState(''), [text, setText] = useState(''), [wrong, setWrong] = useState(''), [busy, setBusy] = useState(false)
  const [ask, setAsk] = useState<{ h: Text; p: Text; label: Text; go: () => void }>(), [about, setAbout] = useState<number>()
  const load = () => publicApi<Topic>('GET', `/forum/${encodeURIComponent(id)}`).then(setD, e => { setD(undefined); setBad(msg(e)) })
  useEffect(() => { void load() }, [id])
  useEffect(() => { if (d) document.title = `${d.title} · LARIS` }, [d])
  const act = (go: () => Promise<unknown>) => { if (busy) return; setBusy(true); setWrong(''); setAsk(undefined); go().catch(e => setWrong(msg(e))).finally(() => setBusy(false)) }
  const team = (p: Post, what: string) => act(async () => { await api('POST', `/admin/forum/posts/${p.id}/${what}`); if (p.first && ['hide', 'delete', 'block'].includes(what)) location.hash = '#/forum/check'; else await load() })
  const report = (p: Post, why: Why) => act(async () => { await api('POST', `/forum/posts/${p.id}/report`, { why }); setAbout(undefined); toast(t(S.thanks, lang)); await load() })
  const takeBack = (p: Post) => act(async () => { const r = await api<{ topic: number | null }>('POST', `/forum/posts/${p.id}/delete`); if (r.topic) await load(); else location.hash = '#/forum' })
  const send = (e: FormEvent) => { e.preventDefault(); act(async () => { setD(await api<Topic>('POST', `/forum/${id}/posts`, { text })); setText('') }) }
  if (!d) return bad ? <Problem>{bad}</Problem> : <Skeleton rows={5} shape="text" />
  const small = (l: Text, go: () => void) => <button type="button" className="fo-do" onClick={go}>{t(l, lang)}</button>
  return (
    <>
      <div><p className="pb-of">{catName(d.cat, lang)}{d.closed && ` · ${t(S.closed, lang)}`}</p><h1 tabIndex={-1} className="mt-1 outline-none">{d.title}</h1></div>
      <ol className="fo-posts">{d.posts.map(p => { const own = !!mine?.me && p.by === mine.me.id; return (
        <li key={p.id} className={p.team ? 'fo-team' : undefined}>
          <p className="fo-who"><strong>{p.name ?? t(S.former, lang)}</strong>{p.team && <em>{t(S.team, lang)}</em>}<time dateTime={p.created_at}>{when(p.created_at)}</time></p>
          {p.body ? <p className="fo-body">{p.body}</p> : <p className="fo-body text-muted">{t(p.hidden ? S.hidden : S.taken, lang)}</p>}
          {mine && p.body && <div className="fo-acts">
            {own ? small(S.del, () => setAsk({ h: S.delH, p: S.delP, label: S.del, go: () => takeBack(p) })) : !mine.team && small(S.rep, () => setAbout(about === p.id ? undefined : p.id))}
            {mine.team && <>{small(S.hide, () => team(p, 'hide'))}{p.first && small(d.closed ? S.reopen : S.close, () => team(p, d.closed ? 'open' : 'close'))}{!own && p.by && !p.team && small(S.block, () => setAsk({ h: S.sure, p: S.blockP, label: S.block, go: () => team(p, 'block') }))}</>}
          </div>}
          {about === p.id && <fieldset className="fo-why"><legend className={lab}>{t(S.repH, lang)}</legend>{WHY.map(([k, l]) => <button key={k} type="button" className="btn min-h-11" onClick={() => report(p, k)}>{t(l, lang)}</button>)}<button type="button" className="btn btn-quiet min-h-11" onClick={() => setAbout(undefined)}>{t(S.cancel, lang)}</button></fieldset>}
        </li>) })}</ol>
      {wrong && <div className="max-w-3xl"><Problem>{wrong}</Problem></div>}
      {d.closed && !mine?.team ? <p className="pb-of">{t(S.shut, lang)}</p> : !getToken() ? <div><SignIn lang={lang} /></div> : mine && (
        <form className="fo-form" onSubmit={send}><Name mine={mine} onMine={onMine} lang={lang} />
          <div><label className={lab} htmlFor="fo-say">{t(S.yours, lang)}</label><p id="fo-open" className="mb-2 text-base text-muted">{t(S.open, lang)}</p><textarea id="fo-say" className={area} aria-describedby="fo-open" required minLength={3} maxLength={5000} value={text} onChange={e => setText(e.target.value)} /></div>
          <div><button className="lp-btn sec-go" disabled={busy || !mine.me}>{t(S.send, lang)}</button></div></form>)}
      {ask && <ConfirmDialog open danger title={t(ask.h, lang)} body={t(ask.p, lang)} confirmLabel={t(ask.label, lang)} onConfirm={ask.go} onCancel={() => setAsk(undefined)} />}
    </>
  )
}

function Check({ lang }: { lang: Lang }) {
  const [rows, setRows] = useState<Held[]>(), [bad, setBad] = useState(''), [ask, setAsk] = useState<{ p: Text; label: Text; go: () => void }>()
  const load = () => api<{ rows: Held[] }>('GET', '/admin/forum').then(r => setRows(r.rows), e => setBad(msg(e)))
  useEffect(() => { void load() }, [])
  const act = (k: Held, what: string) => { setAsk(undefined); setBad(''); void api('POST', `/admin/forum/posts/${k.id}/${what}`).then(load, e => setBad(msg(e))) }
  return (
    <>
      <h1 tabIndex={-1} className="outline-none">{t(S.check, lang)}</h1>
      {bad && <Problem>{bad}</Problem>}
      {!rows ? !bad && <Skeleton rows={4} /> : !rows.length ? <p className="pb-of">{t(S.clean, lang)}</p> : (
        <ol className="fo-posts">{rows.map(k => (
          <li key={k.id}><p className="fo-who"><strong>{k.name ?? t(S.former, lang)}</strong>{k.hidden && <em>{t(S.isHidden, lang)}</em>}<time dateTime={k.created_at}>{when(k.created_at)}</time></p>
            <p className="pb-of">{k.title}{WHY.filter(([w]) => k.reports[w]).map(([w, l]) => ` · ${t(l, lang)}: ${k.reports[w]}`)}</p>
            <p className="fo-body">{k.body ?? t(S.taken, lang)}</p>
            <div className="fo-why">
              <button type="button" className="btn min-h-11" onClick={() => act(k, 'show')}>{t(S.fine, lang)}</button>{!k.hidden && <button type="button" className="btn min-h-11" onClick={() => act(k, 'hide')}>{t(S.hide, lang)}</button>}
              <button type="button" className="btn min-h-11" onClick={() => setAsk({ p: S.goneP, label: S.del, go: () => act(k, 'delete') })}>{t(S.del, lang)}</button>
              {k.name && (k.blocked ? <button type="button" className="btn min-h-11" onClick={() => act(k, 'unblock')}>{t(S.unblock, lang)}</button> : <button type="button" className="btn min-h-11" onClick={() => setAsk({ p: S.blockP, label: S.block, go: () => act(k, 'block') })}>{t(S.block, lang)}</button>)}
              {!k.hidden && <a className="link self-center" href={`#/forum/${k.topic_id}`}>{t(S.see, lang)}</a>}</div></li>))}</ol>)}
      {ask && <ConfirmDialog open danger title={t(S.sure, lang)} body={t(ask.p, lang)} confirmLabel={t(ask.label, lang)} onConfirm={ask.go} onCancel={() => setAsk(undefined)} />}
    </>
  )
}

export function Forum({ arg, dark, setDark }: { arg?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang(), id = (arg ?? '').split('?')[0]
  const [mine, setMine] = useState<Mine>(), [bad, setBad] = useState('')
  useEffect(() => { if (getToken()) api<Mine>('GET', '/forum/me').then(setMine, e => setBad(msg(e))) }, [])
  useEffect(() => { scrollTo(0, 0); if (!/^\d/.test(id)) document.title = `${t(id === 'check' ? S.check : id === 'new' ? S.write : S.h1, lang)} · LARIS` }, [id, lang])
  let body: ReactNode
  if (!id) body = <List lang={lang} />
  else if (id === 'new') body = !getToken() ? <><h1 tabIndex={-1} className="outline-none">{t(S.write, lang)}</h1><div><SignIn lang={lang} /></div></> : mine ? <Write mine={mine} onMine={setMine} lang={lang} /> : !bad && <Skeleton rows={5} shape="text" />
  else if (id === 'check') body = <Check lang={lang} />
  else body = <Read key={id} id={id} mine={mine} onMine={setMine} lang={lang} />
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="ent mx-auto outline-none"><div className="ent-sheet pb fo">
        {id && <a className="pb-back" href="#/forum"><Icon name="back" className="size-4" />{t(S.back, lang)}</a>}
        {bad && id && <Problem>{bad}</Problem>}
        {body}
        {!id && mine?.team && <p><a className="link" href="#/forum/check">{t(S.check, lang)}</a></p>}
      </div></main>
      <SiteFooter dark={dark} />
    </div>
  )
}
