import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiError, publicApi } from './api'
import { t, useLang } from './i18n'
import type { Lang, Text } from './i18n'
import { ContactUs, Promised, useDesk } from './ContactUs'
import { ConfirmDialog } from './kit'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { useToast } from './Toast'
import { Skeleton, msg, useLookAgain } from './ui'
import { APPS, Choice, KINDS, Problem, Thread, nameOf } from './ticketKit'
import type { App, Kind, Ticket } from './ticketKit'

// #/report?app=desktop&v=2026.3.1&ref=<request id>: tell the LARIS team about a problem, from any app, with no account. #/ticket/<id>: the private page of one report.
// Reading this as: a form for someone who is stuck and annoyed, in the Support centre's own look, dial ENERGY 1 / RHYTHM 1 / MOTION 1.
// The form is the page: no hero, no cards around it. What happens next sits beside it, because that is what people ask before they press Send.
const S = {
  h1: { en: 'Report a problem', ms: 'Lapor masalah', zh: '报告问题', ta: 'சிக்கலைத் தெரிவிக்கவும்' },
  lead: { en: 'It goes straight to the LARIS team. You do not need an account.', ms: 'Ia terus sampai kepada pasukan LARIS. Anda tidak memerlukan akaun.', zh: '内容会直接发给 LARIS 团队，无需账户。', ta: 'இது நேரடியாக LARIS குழுவுக்குச் செல்லும். கணக்கு தேவையில்லை.' },
  app: { en: 'Which one is it about?', ms: 'Mengenai yang mana?', zh: '是关于哪一个？', ta: 'இது எதைப் பற்றியது?' },
  kind: { en: 'What would you like to send?', ms: 'Apa yang anda ingin hantar?', zh: '您想发送什么？', ta: 'எதை அனுப்ப விரும்புகிறீர்கள்?' },
  title: { en: 'In a few words', ms: 'Secara ringkas', zh: '简短描述', ta: 'சில வார்த்தைகளில்' },
  titlePh: { en: 'The quote will not open', ms: 'Sebut harga tidak boleh dibuka', zh: '报价单打不开', ta: 'விலைப்புள்ளி திறக்கவில்லை' },
  text: { en: 'What happened?', ms: 'Apa yang berlaku?', zh: '发生了什么？', ta: 'என்ன நடந்தது?' },
  textHint: { en: 'What you did, what you expected, what you saw, and the time.', ms: 'Apa yang anda buat, apa yang dijangka, apa yang dilihat, dan masanya.', zh: '您做了什么、预期结果、看到了什么，以及时间。', ta: 'நீங்கள் செய்தது, எதிர்பார்த்தது, பார்த்தது, நேரம்.' },
  ver: { en: 'Version, if you know it', ms: 'Versi, jika tahu', zh: '版本号（如知道）', ta: 'பதிப்பு, தெரிந்தால்' },
  browser: { en: 'Browser, if you know it', ms: 'Pelayar, jika tahu', zh: '浏览器（如知道）', ta: 'உலாவி, தெரிந்தால்' },
  ref: { en: 'Reference shown with the error', ms: 'Rujukan yang dipaparkan dengan ralat', zh: '错误旁显示的编号', ta: 'பிழையுடன் காட்டப்பட்ட குறிப்பு எண்' },
  files: { en: 'Pictures or support files', ms: 'Gambar atau fail sokongan', zh: '图片或支持文件', ta: 'படங்கள் அல்லது உதவிக் கோப்புகள்' },
  filesHint: { en: 'Up to 6. PNG, JPEG or WebP pictures, or the .zip and .txt files from the Health check of LARIS Enterprise. Cover customer names first.', ms: 'Sehingga 6. Gambar PNG, JPEG atau WebP, atau fail .zip dan .txt daripada Health check LARIS Enterprise. Tutup nama pelanggan dahulu.', zh: '最多 6 个：PNG、JPEG 或 WebP 图片，或 LARIS Enterprise 的 Health check 生成的 .zip 和 .txt 文件。请先遮盖客户姓名。', ta: 'அதிகபட்சம் 6. PNG, JPEG அல்லது WebP படங்கள், அல்லது LARIS Enterprise Health check தரும் .zip, .txt கோப்புகள். முதலில் வாடிக்கையாளர் பெயர்களை மறைக்கவும்.' },
  email: { en: 'Your email, if you want to hear from us there', ms: 'E-mel anda, jika mahu dimaklumkan di situ', zh: '您的邮箱（如希望收到通知）', ta: 'உங்கள் மின்னஞ்சல், அங்கு அறிவிப்பு வேண்டுமெனில்' },
  emailHint: { en: 'Used for this report only.', ms: 'Digunakan untuk laporan ini sahaja.', zh: '仅用于本次报告。', ta: 'இந்த அறிக்கைக்கு மட்டுமே பயன்படும்.' },
  never: { en: 'Never send a password, a sign-in code, an API key or a backup key. We never ask for them.', ms: 'Jangan sekali-kali hantar kata laluan, kod log masuk, kunci API atau kunci sandaran. Kami tidak pernah memintanya.', zh: '切勿发送密码、登录代码、API 密钥或备份密钥，我们绝不会索取。', ta: 'கடவுச்சொல், உள்நுழைவுக் குறியீடு, API விசை அல்லது காப்பு விசையை ஒருபோதும் அனுப்ப வேண்டாம். நாங்கள் கேட்கமாட்டோம்.' },
  send: { en: 'Send the report', ms: 'Hantar laporan', zh: '发送报告', ta: 'அறிக்கையை அனுப்பு' },
  sending: { en: 'Sending…', ms: 'Menghantar…', zh: '正在发送…', ta: 'அனுப்புகிறது…' },
  next: { en: 'What happens next', ms: 'Apa yang berlaku seterusnya', zh: '接下来会怎样', ta: 'அடுத்து என்ன நடக்கும்' },
  n1: { en: 'You get a number and a private page for this report. Our answer appears there.', ms: 'Anda mendapat nombor dan halaman peribadi untuk laporan ini. Jawapan kami dipaparkan di situ.', zh: '您会得到一个编号和一个专属页面，我们的答复会显示在那里。', ta: 'இந்த அறிக்கைக்கு ஒரு எண்ணும் தனிப் பக்கமும் கிடைக்கும். எங்கள் பதில் அங்கே தோன்றும்.' },
  n2: { en: 'Only the LARIS team, and people you give the link to, can read it.', ms: 'Hanya pasukan LARIS, dan orang yang anda beri pautan, boleh membacanya.', zh: '只有 LARIS 团队和您分享链接的人可以查看。', ta: 'LARIS குழுவும் நீங்கள் இணைப்பைத் தருபவர்களும் மட்டுமே படிக்க முடியும்.' },
  n3: { en: 'You can delete it at any time. Otherwise it is deleted 12 months after it is closed.', ms: 'Anda boleh memadamnya pada bila-bila masa. Jika tidak, ia dipadam 12 bulan selepas ditutup.', zh: '您可以随时删除；否则将在关闭 12 个月后删除。', ta: 'எப்போது வேண்டுமானாலும் நீக்கலாம். இல்லையெனில் மூடிய 12 மாதங்களுக்குப் பின் நீக்கப்படும்.' },
  try: { en: 'Try a guide first', ms: 'Cuba panduan dahulu', zh: '先看看指南', ta: 'முதலில் வழிகாட்டியைப் பாருங்கள்' },
  mail: { en: 'Rather write an email?', ms: 'Lebih suka e-mel?', zh: '想用邮件？', ta: 'மின்னஞ்சல் எழுத விரும்புகிறீர்களா?' },
  mine: { en: 'Sent from this browser', ms: 'Dihantar dari pelayar ini', zh: '从此浏览器发送的报告', ta: 'இந்த உலாவியிலிருந்து அனுப்பியவை' },
  forget: { en: 'Clear this list', ms: 'Kosongkan senarai ini', zh: '清除此列表', ta: 'இந்தப் பட்டியலை அழி' },
  own: { en: 'This is your own LARIS server', ms: 'Ini pelayan LARIS anda sendiri', zh: '这是您自己的 LARIS 服务器', ta: 'இது உங்கள் சொந்த LARIS சேவையகம்' },
  ownP: { en: 'Reports to the LARIS team are written on our website. The button opens it in a new tab. Your server sends us nothing by itself.', ms: 'Laporan kepada pasukan LARIS ditulis di laman web kami. Butang ini membukanya dalam tab baharu. Pelayan anda tidak menghantar apa-apa sendiri.', zh: '给 LARIS 团队的报告在我们的网站上填写，按钮会在新标签页中打开。您的服务器不会自行发送任何内容。', ta: 'LARIS குழுவுக்கான அறிக்கைகள் எங்கள் வலைத்தளத்தில் எழுதப்படும். பொத்தான் அதைப் புதிய தாவலில் திறக்கும். உங்கள் சேவையகம் தானாக எதையும் அனுப்பாது.' },
  ownGo: { en: 'Open the report page', ms: 'Buka halaman laporan', zh: '打开报告页面', ta: 'அறிக்கைப் பக்கத்தைத் திற' },
  no: { en: 'Report {0}', ms: 'Laporan {0}', zh: '报告 {0}', ta: 'அறிக்கை {0}' },
  sent: { en: 'Sent. Keep the link to this page: it is the only way back to it.', ms: 'Dihantar. Simpan pautan halaman ini: ia satu-satunya cara untuk kembali.', zh: '已发送。请保存本页链接，这是返回此处的唯一方式。', ta: 'அனுப்பப்பட்டது. இந்தப் பக்கத்தின் இணைப்பை வைத்திருங்கள்: திரும்பி வர அதுவே ஒரே வழி.' },
  lost: { en: 'These files did not arrive. Add them again below: {0}', ms: 'Fail ini tidak sampai. Tambah semula di bawah: {0}', zh: '以下文件未送达，请在下方重新添加：{0}', ta: 'இந்தக் கோப்புகள் வந்து சேரவில்லை. கீழே மீண்டும் சேர்க்கவும்: {0}' },
  tg: { en: 'Follow it on Telegram', ms: 'Ikuti di Telegram', zh: '在 Telegram 上跟进', ta: 'Telegram இல் பின்தொடரவும்' },
  tgOn: { en: 'Our answers also come to your Telegram.', ms: 'Jawapan kami juga tiba di Telegram anda.', zh: '我们的答复也会发送到您的 Telegram。', ta: 'எங்கள் பதில்கள் உங்கள் Telegram க்கும் வரும்.' },
  copy: { en: 'Copy the link', ms: 'Salin pautan', zh: '复制链接', ta: 'இணைப்பை நகலெடு' },
  copied: { en: 'Link copied', ms: 'Pautan disalin', zh: '链接已复制', ta: 'இணைப்பு நகலெடுக்கப்பட்டது' },
  open: { en: 'With us. Our answer will appear on this page.', ms: 'Dengan kami. Jawapan akan dipaparkan di halaman ini.', zh: '正在处理，我们的答复会显示在本页。', ta: 'எங்களிடம் உள்ளது. பதில் இந்தப் பக்கத்தில் தோன்றும்.' },
  waiting: { en: 'We answered. Write back if it is not solved.', ms: 'Kami sudah menjawab. Balas jika belum selesai.', zh: '我们已答复。如未解决请回复。', ta: 'பதிலளித்துவிட்டோம். தீரவில்லையெனில் எழுதவும்.' },
  closed: { en: 'Closed. Writing below opens it again.', ms: 'Ditutup. Menulis di bawah akan membukanya semula.', zh: '已关闭。在下方回复即可重新打开。', ta: 'மூடப்பட்டது. கீழே எழுதினால் மீண்டும் திறக்கும்.' },
  you: { en: 'You', ms: 'Anda', zh: '您', ta: 'நீங்கள்' },
  team: { en: 'LARIS team', ms: 'Pasukan LARIS', zh: 'LARIS 团队', ta: 'LARIS குழு' },
  add: { en: 'Add to this report', ms: 'Tambah pada laporan ini', zh: '补充内容', ta: 'இந்த அறிக்கையில் சேர்க்கவும்' },
  addGo: { en: 'Send', ms: 'Hantar', zh: '发送', ta: 'அனுப்பு' },
  solved: { en: 'It is solved: close it', ms: 'Sudah selesai: tutup', zh: '已解决，关闭报告', ta: 'தீர்ந்தது: மூடு' },
  del: { en: 'Delete this report', ms: 'Padam laporan ini', zh: '删除此报告', ta: 'இந்த அறிக்கையை நீக்கு' },
  delP: { en: 'Your words, the files and your email address are deleted for you and for us. This cannot be undone.', ms: 'Tulisan, fail dan alamat e-mel anda dipadam untuk anda dan kami. Ini tidak boleh dibatalkan.', zh: '您的文字、文件和邮箱地址将从双方删除，且无法恢复。', ta: 'உங்கள் எழுத்து, கோப்புகள், மின்னஞ்சல் முகவரி அனைத்தும் இருபுறமும் நீக்கப்படும். இதை மீட்க முடியாது.' },
  gone: { en: 'Report deleted', ms: 'Laporan dipadam', zh: '报告已删除', ta: 'அறிக்கை நீக்கப்பட்டது' },
  another: { en: 'Send another report', ms: 'Hantar laporan lain', zh: '发送另一份报告', ta: 'மற்றொரு அறிக்கை அனுப்பு' },
  help: { en: 'Did our answer help?', ms: 'Adakah jawapan kami membantu?', zh: '我们的答复有帮助吗？', ta: 'எங்கள் பதில் உதவியதா?' },
  yes: { en: 'Yes', ms: 'Ya', zh: '有', ta: 'ஆம்' }, nope: { en: 'No, I still need help', ms: 'Tidak, saya masih perlukan bantuan', zh: '没有，我仍需要帮助', ta: 'இல்லை, இன்னும் உதவி தேவை' },
  glad: { en: 'Thank you. You said our answer helped.', ms: 'Terima kasih. Anda kata jawapan kami membantu.', zh: '谢谢。您表示我们的答复有帮助。', ta: 'நன்றி. எங்கள் பதில் உதவியதாகக் கூறினீர்கள்.' },
  sorry: { en: 'Your report is open again and we have been told. What is still wrong? Write it below.', ms: 'Laporan anda dibuka semula dan kami telah dimaklumkan. Apa yang masih bermasalah? Tulis di bawah.', zh: '您的报告已重新打开，我们已收到通知。还有什么问题？请在下方说明。', ta: 'உங்கள் அறிக்கை மீண்டும் திறக்கப்பட்டது, எங்களுக்குத் தெரிவிக்கப்பட்டது. இன்னும் என்ன பிரச்சினை? கீழே எழுதவும்.' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
} satisfies Record<string, Text>

const OK = '.png,.jpg,.jpeg,.webp,.zip,.txt,.log'
const UUID = /^[0-9a-f-]{36}$/
const upload = (id: string, f: File) => { const d = new FormData(); d.append('file', f); return publicApi<Ticket>('POST', `/tickets/${id}/files`, d) }

// The links of reports sent from this browser, so a closed tab is not a lost report. Only number, title and link; Clear removes them.
type Mine = { id: string; no: number; title: string }
const mine = (): Mine[] => { try { return (JSON.parse(localStorage.getItem('reports') ?? '[]') as Mine[]).filter(x => UUID.test(x.id)) } catch { return [] } }
const keep = (l: Mine[]) => { try { if (l.length) localStorage.setItem('reports', JSON.stringify(l.slice(0, 20))); else localStorage.removeItem('reports') } catch { /* storage blocked */ } }
let fresh: { id: string; lost: string[] } | undefined  // just sent in this tab: the ticket page says so once

const Page = ({ title, dark, setDark, children }: { title: string; dark: boolean; setDark: (d: boolean) => void; children: ReactNode }) => {
  useEffect(() => { document.title = `LARIS · ${title}` }, [title])
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl px-4 py-8 outline-none md:py-12">{children}</main>
      <SiteFooter dark={dark} />
    </div>
  )
}
const H1 = 'text-balance text-3xl font-bold tracking-tight !outline-none md:text-4xl'
const lab = 'mb-1.5 block text-base font-semibold'

const DRAFT = 'report-draft'
type Draft = { app: App; kind: Kind; title: string; text: string; version: string; reference: string; email: string }
function start(): Draft {
  const q = new URLSearchParams(location.hash.split('?')[1] ?? '')
  let d: Partial<Draft> = {}
  try { d = JSON.parse(sessionStorage.getItem(DRAFT) ?? '{}') as Partial<Draft> } catch { /* start empty */ }
  const app = q.get('app'), pick = APPS.find(x => x[0] === app)?.[0]
  const kind = KINDS.find(x => x[0] === q.get('kind'))?.[0]
  return { kind: 'problem', title: '', text: '', email: '', app: 'web', version: '', reference: '', ...d,
    ...(kind && { kind }), ...(pick && { app: pick, version: '' }), ...(q.get('v') && { version: q.get('v')!.slice(0, 60) }), ...(q.get('title') && { title: q.get('title')!.slice(0, 140) }), ...(q.get('ref') && { reference: q.get('ref')!.slice(0, 80) }) }
}

function Form({ lang }: { lang: Lang }) {
  const [d, setD] = useState(start), [files, setFiles] = useState<File[]>([]), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  const trap = useRef<HTMLInputElement>(null)
  const set = (x: Partial<Draft>) => setD(o => ({ ...o, ...x }))
  useEffect(() => { try { sessionStorage.setItem(DRAFT, JSON.stringify(d)) } catch { /* storage blocked */ } }, [d])
  const go = async (e: FormEvent) => {
    e.preventDefault()
    if (busy) return
    setBusy(true); setErr('')
    try {
      const r = await publicApi<{ id: string; no: number }>('POST', '/tickets', { ...d, version: d.version || null, reference: d.reference || null, email: d.email || null, lang, website: trap.current?.value ?? '' })
      const lost: string[] = []
      for (const f of files.slice(0, 6)) await upload(r.id, f).catch(() => lost.push(f.name))
      keep([{ id: r.id, no: r.no, title: d.title.trim() }, ...mine()])
      try { sessionStorage.removeItem(DRAFT) } catch { /* storage blocked */ }
      fresh = { id: r.id, lost }
      location.hash = `#/ticket/${r.id}`
    } catch (x) { setErr(msg(x)); setBusy(false) }
  }
  return (
    <form onSubmit={e => void go(e)} className="tk-form grid min-w-0 gap-7">
      <Choice legend={t(S.app, lang)} name="app" list={APPS} value={d.app} onChange={app => set({ app })} />
      <Choice legend={t(S.kind, lang)} name="kind" list={KINDS} value={d.kind} onChange={kind => set({ kind })} />
      <div><label htmlFor="r-title" className={lab}>{t(S.title, lang)}</label>
        <input id="r-title" className="input min-h-11 w-full text-base" required minLength={3} maxLength={140} placeholder={t(S.titlePh, lang)} value={d.title} onChange={e => set({ title: e.target.value })} /></div>
      <div><label htmlFor="r-text" className={lab}>{t(S.text, lang)}</label>
        <p id="r-text-h" className="mb-2 text-base text-muted">{t(S.textHint, lang)}</p>
        <textarea id="r-text" aria-describedby="r-text-h r-never" className="input w-full py-2 text-base" rows={7} required minLength={3} maxLength={5000} value={d.text} onChange={e => set({ text: e.target.value })} />
        <p id="r-never" className="mt-2 text-base font-semibold">{t(S.never, lang)}</p></div>
      <div><label htmlFor="r-files" className={lab}>{t(S.files, lang)}</label>
        <p id="r-files-h" className="mb-2 text-base text-muted">{t(S.filesHint, lang)}</p>
        <input id="r-files" aria-describedby="r-files-h" type="file" multiple accept={OK} className="tk-pick" onChange={e => setFiles([...(e.target.files ?? [])].slice(0, 6))} /></div>
      <div className="grid gap-7 sm:grid-cols-2">
        <div><label htmlFor="r-v" className={lab}>{t(d.app === 'web' ? S.browser : S.ver, lang)}</label>
          <input id="r-v" className="input min-h-11 w-full text-base" maxLength={60} value={d.version} onChange={e => set({ version: e.target.value })} /></div>
        <div><label htmlFor="r-ref" className={lab}>{t(S.ref, lang)}</label>
          <input id="r-ref" className="input min-h-11 w-full text-base" maxLength={80} value={d.reference} onChange={e => set({ reference: e.target.value })} /></div>
      </div>
      <div><label htmlFor="r-email" className={lab}>{t(S.email, lang)}</label>
        <p id="r-email-h" className="mb-2 text-base text-muted">{t(S.emailHint, lang)}</p>
        <input id="r-email" aria-describedby="r-email-h" type="email" autoComplete="email" className="input min-h-11 w-full max-w-md text-base" maxLength={254} value={d.email} onChange={e => set({ email: e.target.value })} /></div>
      <div hidden><label>Website<input ref={trap} name="website" tabIndex={-1} autoComplete="off" /></label></div>
      {err && <Problem>{err}</Problem>}
      <div><button className="btn btn-primary min-h-12 px-6 !text-base" disabled={busy}>{t(busy ? S.sending : S.send, lang)}</button></div>
    </form>
  )
}

export function ReportPage({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const desk = useDesk(), [list, setList] = useState(mine)
  return (
    <Page title={t(S.h1, lang)} dark={dark} setDark={setDark}>
      <h1 tabIndex={-1} className={H1}>{t(S.h1, lang)}</h1>
      <p className="mt-3 max-w-2xl text-md text-muted">{t(S.lead, lang)}</p>
      {!desk ? <div className="mt-10"><Skeleton rows={6} shape="text" /></div> : !desk.here ? (
        <section className="mt-10 max-w-2xl border-t border-hairline pt-6">
          <h2 className="text-xl font-bold">{t(S.own, lang)}</h2><p className="mt-2 text-base">{t(S.ownP, lang)}</p>
          <p className="mt-5"><a className="btn btn-primary min-h-11" target="_blank" rel="noreferrer" href={`${desk.url}?${location.hash.split('?')[1] ?? 'app=enterprise'}`}>{t(S.ownGo, lang)}</a></p>
        </section>
      ) : (
        <div className="mt-10 grid gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,1fr)_19rem]">
          <Form lang={lang} />
          <aside className="grid content-start gap-8 border-t border-hairline pt-8 lg:border-l lg:border-t-0 lg:pl-8 lg:pt-0">
            <section><h2 className="text-md font-semibold">{t(S.next, lang)}</h2><Promised className="mt-2 text-base" />
              <ul className="mt-3 grid list-disc gap-2.5 pl-5 text-base marker:text-muted">{[S.n1, S.n2, S.n3].map(x => <li key={x.en}>{t(x, lang)}</li>)}</ul></section>
            {list.length > 0 && <section><h2 className="text-md font-semibold">{t(S.mine, lang)}</h2>
              <ul className="mt-2">{list.map(x => <li key={x.id}><a className="link inline-flex min-h-11 items-center gap-2 text-base" href={`#/ticket/${x.id}`}><span className="tabular-nums">{x.no}</span><span className="line-clamp-1">{x.title}</span></a></li>)}</ul>
              <button type="button" className="min-h-11 cursor-pointer text-base underline" onClick={() => { keep([]); setList([]) }}>{t(S.forget, lang)}</button></section>}
            <section><a className="link inline-flex min-h-11 items-center text-base" href="#/support">{t(S.try, lang)}</a>
              <h2 className="mb-3 mt-4 text-md font-semibold">{t(S.mail, lang)}</h2><ContactUs subject="LARIS support" className="btn min-h-11" /></section>
          </aside>
        </div>
      )}
    </Page>
  )
}

export function TicketPage({ id = '', dark, setDark }: { id?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang(), toast = useToast()
  const [x, setX] = useState<Ticket>(), [err, setErr] = useState(''), [bad, setBad] = useState(''), [text, setText] = useState(''), [busy, setBusy] = useState(false), [ask, setAsk] = useState(false), [n, setN] = useState(0)
  const [news] = useState(() => { const f = fresh?.id === id ? fresh : undefined; fresh = undefined; return f })
  const pick = useRef<HTMLInputElement>(null), desk = useDesk()
  useLookAgain(() => { if (x && !busy) void publicApi<Ticket>('GET', `/tickets/${encodeURIComponent(id)}`).then(v => setX(o => o && o.updated_at > v.updated_at ? o : v), () => undefined) }, 10_000)  // our answer appears by itself; what is being written stays
  useEffect(() => { setErr(''); publicApi<Ticket>('GET', `/tickets/${encodeURIComponent(id)}`).then(setX, e => setErr(e instanceof ApiError && e.status === 422 ? t({ en: 'There is no report at this link. It may have been deleted.', ms: 'Tiada laporan di pautan ini. Mungkin sudah dipadam.', zh: '此链接没有报告，可能已被删除。', ta: 'இந்த இணைப்பில் அறிக்கை இல்லை. நீக்கப்பட்டிருக்கலாம்.' }) : msg(e))) }, [id, n])
  const act = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); setBad(''); try { await fn() } catch (e) { setBad(msg(e)) } finally { setBusy(false) } }
  const send = (e: FormEvent) => {
    e.preventDefault()
    void act(async () => {
      if (text.trim()) { setX(await publicApi<Ticket>('POST', `/tickets/${id}/messages`, { text })); setText('') }
      for (const f of [...(pick.current?.files ?? [])]) setX(await upload(id, f))
      if (pick.current) pick.current.value = ''
    })
  }
  const name = t(S.no, lang).replace('{0}', String(x?.no ?? ''))
  if (!x) return (
    <Page title={t(S.h1, lang)} dark={dark} setDark={setDark}>
      {err ? <div className="grid max-w-xl justify-items-start gap-5"><h1 tabIndex={-1} className={H1}>{name}</h1><Problem>{err}</Problem>
        <div className="flex flex-wrap gap-3"><button className="btn min-h-11" onClick={() => setN(n + 1)}>{t(S.again, lang)}</button><a className="btn min-h-11" href="#/report">{t(S.another, lang)}</a></div></div> : <Skeleton rows={5} shape="text" />}
    </Page>
  )
  return (
    <Page title={name} dark={dark} setDark={setDark}>
      <div className="max-w-3xl">
        {news && <div role="status" className="mb-8 rounded-ui bg-tint p-4 text-base"><p className="font-semibold">{t(S.sent, lang)}</p>
          {news.lost.length > 0 && <p className="mt-1 [overflow-wrap:anywhere]">{t(S.lost, lang).replace('{0}', news.lost.join(', '))}</p>}</div>}
        <p className="text-base text-muted">{name} · {nameOf(APPS, x.app)}{x.version && ` · ${x.version}`}{x.reference && ` · ${x.reference}`}</p>
        <h1 tabIndex={-1} className={`${H1} mt-1 [overflow-wrap:anywhere]`}>{x.title}</h1>
        <p className="mt-3 text-md">{t(S[x.status], lang)}</p>
        {x.answers_by_telegram && <p className="mt-1 text-base text-muted">{t(S.tgOn, lang)}</p>}
        <p className="mb-8 mt-3 flex flex-wrap gap-3"><button type="button" className="btn min-h-11" onClick={() => void navigator.clipboard?.writeText(location.href).then(() => toast(t(S.copied, lang)))}>{t(S.copy, lang)}</button>
          {desk?.telegram && !x.answers_by_telegram && <a className="btn min-h-11" target="_blank" rel="noreferrer" href={`https://t.me/${desk.telegram}?start=t_${id.replaceAll('-', '')}`}>{t(S.tg, lang)}</a>}</p>
        <Thread x={x} id={id} who={a => t(a === 'team' ? S.team : S.you, lang)} />
        {x.messages.some(m => m.author === 'team') && (x.helped !== null || x.status !== 'open') && (
          <section aria-labelledby="t-help" className="mt-6 rounded-ui bg-tint p-4">
            <h2 id="t-help" className="text-md font-semibold">{t(S.help, lang)}</h2>
            {x.helped == null ? <div className="mt-3 flex flex-wrap gap-3">{([[true, S.yes], [false, S.nope]] as const).map(([helped, l]) => (
              <button key={l.en} type="button" className="btn min-h-11" disabled={busy} onClick={() => void act(async () => setX(await publicApi<Ticket>('POST', `/tickets/${id}/helped`, { helped })))}>{t(l, lang)}</button>))}</div>
              : <p role="status" className="mt-1 text-base">{t(x.helped ? S.glad : S.sorry, lang)}</p>}
          </section>)}
        <form onSubmit={send} className="tk-form mt-10 grid gap-3 border-t border-hairline pt-6">
          <label htmlFor="t-add" className="text-md font-semibold">{t(S.add, lang)}</label>
          <textarea id="t-add" className="input w-full py-2 text-base" rows={4} maxLength={5000} value={text} onChange={e => setText(e.target.value)} />
          <input ref={pick} type="file" multiple accept={OK} aria-label={t(S.files, lang)} className="tk-pick" />
          <p className="text-base text-muted">{t(S.never, lang)}</p>
          {bad && <Problem>{bad}</Problem>}
          <div className="flex flex-wrap gap-3">
            <button className="btn btn-primary min-h-11" disabled={busy}>{t(busy ? S.sending : S.addGo, lang)}</button>
            {x.status !== 'closed' && <button type="button" className="btn min-h-11" disabled={busy} onClick={() => void act(async () => setX(await publicApi<Ticket>('POST', `/tickets/${id}/close`, {})))}>{t(S.solved, lang)}</button>}
            <button type="button" className="btn btn-danger min-h-11" disabled={busy} onClick={() => setAsk(true)}>{t(S.del, lang)}</button>
          </div>
        </form>
      </div>
      <ConfirmDialog open={ask} danger title={t(S.del, lang)} body={t(S.delP, lang)} confirmLabel={t(S.del, lang)} onCancel={() => setAsk(false)}
        onConfirm={() => { setAsk(false); void act(async () => { await publicApi('POST', `/tickets/${id}/delete`, {}); keep(mine().filter(m => m.id !== id)); toast(t(S.gone, lang)); location.hash = '#/report' }) }} />
    </Page>
  )
}
