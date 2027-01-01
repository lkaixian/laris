import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, api } from './api'
import { LANGS, t, useLang } from './i18n'
import type { Text } from './i18n'
import { ConfirmDialog } from './kit'
import { useToast } from './Toast'
import { ActionError, Async, EmptyState, PageHeader, msg, useAction, useFetch, useLookAgain } from './ui'
import { APPS, KINDS, Tag, Thread, hue, nameOf, when } from './ticketKit'
import type { App, Status, Ticket } from './ticketKit'

// #/tickets and #/tickets/<number>: the LARIS team's side of the help desk (src/api/tickets.py). Same person as Issue licences; anyone else gets 404.
const S = {
  title: { en: 'Help desk', ms: 'Meja bantuan', zh: '服务台', ta: 'உதவி மேசை' },
  desc: { en: 'What people sent us from the website, the apps and LARIS Enterprise.', ms: 'Apa yang dihantar kepada kami dari laman web, aplikasi dan LARIS Enterprise.', zh: '来自网站、应用和 LARIS Enterprise 的反馈。', ta: 'வலைத்தளம், செயலிகள், LARIS Enterprise இலிருந்து வந்தவை.' },
  open: { en: 'To answer', ms: 'Perlu dijawab', zh: '待答复', ta: 'பதிலளிக்க வேண்டியவை' },
  waiting: { en: 'Answered', ms: 'Sudah dijawab', zh: '已答复', ta: 'பதிலளித்தவை' },
  closed: { en: 'Closed', ms: 'Ditutup', zh: '已关闭', ta: 'மூடியவை' },
  about: { en: 'About', ms: 'Mengenai', zh: '关于', ta: 'எதைப் பற்றி' },
  first: { en: 'Priority support', ms: 'Sokongan keutamaan', zh: '优先支持', ta: 'முன்னுரிமை ஆதரவு' },
  late: { en: 'Answer now: {0} working hours', ms: 'Jawab sekarang: {0} jam bekerja', zh: '请立即答复：已等 {0} 个工作小时', ta: 'உடனே பதிலளிக்கவும்: {0} வேலை நேரம்' },
  help: { en: 'Did our answers help? Last 90 days: {0} yes, {1} no.', ms: 'Adakah jawapan kami membantu? 90 hari lepas: {0} ya, {1} tidak.', zh: '答复是否有帮助？近 90 天：{0} 个有，{1} 个没有。', ta: 'பதில்கள் உதவினவா? கடந்த 90 நாட்கள்: {0} ஆம், {1} இல்லை.' },
  helped: { en: 'Our answer helped', ms: 'Jawapan kami membantu', zh: '答复有帮助', ta: 'பதில் உதவியது' }, not: { en: 'Our answer did not help', ms: 'Jawapan kami tidak membantu', zh: '答复没有帮助', ta: 'பதில் உதவவில்லை' },
  all: { en: 'All apps', ms: 'Semua aplikasi', zh: '所有应用', ta: 'அனைத்துச் செயலிகள்' },
  none: { en: 'Nothing here', ms: 'Tiada apa-apa di sini', zh: '这里没有内容', ta: 'இங்கே எதுவும் இல்லை' },
  older: { en: 'Older ones', ms: 'Yang lebih lama', zh: '更早的', ta: 'பழையவை' }, newest: { en: 'Newest', ms: 'Terbaharu', zh: '最新', ta: 'புதியவை' },
  no404: { en: 'There is nothing at this address.', ms: 'Tiada apa-apa di alamat ini.', zh: '此地址没有内容。', ta: 'இந்த முகவரியில் எதுவும் இல்லை.' },
  sender: { en: 'Sender', ms: 'Penghantar', zh: '发送人', ta: 'அனுப்பியவர்' }, team: { en: 'LARIS team', ms: 'Pasukan LARIS', zh: 'LARIS 团队', ta: 'LARIS குழு' },
  note: { en: 'Private note', ms: 'Nota dalaman', zh: '内部备注', ta: 'உள் குறிப்பு' },
  answer: { en: 'Answer', ms: 'Jawapan', zh: '答复', ta: 'பதில்' },
  asNote: { en: 'Private note: the sender never sees it', ms: 'Nota dalaman: penghantar tidak melihatnya', zh: '内部备注：发送人看不到', ta: 'உள் குறிப்பு: அனுப்பியவர் பார்க்க முடியாது' },
  andClose: { en: 'Close it with this answer', ms: 'Tutup bersama jawapan ini', zh: '答复后关闭', ta: 'இந்தப் பதிலுடன் மூடு' },
  mail: { en: 'The sender gets this answer by email, in the language of their report.', ms: 'Penghantar menerima jawapan ini melalui e-mel, dalam bahasa laporan mereka.', zh: '发送人会收到包含此答复的邮件，邮件其余文字使用反馈的语言。', ta: 'அனுப்பியவர் இந்தப் பதிலை மின்னஞ்சலில், அவர்களின் அறிக்கையின் மொழியில் பெறுவார்.' },
  find: { en: 'Find by number, title or email', ms: 'Cari nombor, tajuk atau e-mel', zh: '按编号、标题或邮箱查找', ta: 'எண், தலைப்பு அல்லது மின்னஞ்சல் மூலம் தேடு' },
  tags: { en: 'Tags', ms: 'Tag', zh: '标签', ta: 'குறிச்சொற்கள்' },
  tagsP: { en: 'Only your team sees them. Press one to take it off.', ms: 'Hanya pasukan anda melihatnya. Tekan satu untuk menanggalkannya.', zh: '仅团队可见。点按标签即可移除。', ta: 'உங்கள் குழு மட்டுமே பார்க்கும். நீக்க ஒன்றை அழுத்தவும்.' },
  tagNew: { en: 'New tag', ms: 'Tag baharu', zh: '新标签', ta: 'புதிய குறிச்சொல்' }, tagAdd: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' },
  tagOff: { en: 'Take off: {0}', ms: 'Tanggalkan: {0}', zh: '移除：{0}', ta: 'நீக்கு: {0}' },
  tagBy: { en: 'Show only these tags', ms: 'Tunjukkan tag ini sahaja', zh: '仅显示这些标签', ta: 'இந்தக் குறிச்சொற்களை மட்டும் காட்டு' }, tagAll: { en: 'Show all', ms: 'Tunjukkan semua', zh: '显示全部', ta: 'அனைத்தையும் காட்டு' },
  ready: { en: 'Ready answers', ms: 'Jawapan sedia', zh: '常用答复', ta: 'தயார் பதில்கள்' },
  readyP: { en: 'Press one to put it in the box, then change it for this person.', ms: 'Tekan satu untuk memasukkannya ke dalam kotak, kemudian ubah untuk orang ini.', zh: '点按一条放入文本框，再按此人的情况修改。', ta: 'ஒன்றை அழுத்தி பெட்டியில் இடவும், பின் இந்த நபருக்கு ஏற்ப மாற்றவும்.' },
  readyNone: { en: 'None yet. Write an answer in the box, name it below and keep it.', ms: 'Belum ada. Tulis jawapan dalam kotak, namakan di bawah dan simpan.', zh: '暂无。在文本框写好答复，在下方命名并保存。', ta: 'இன்னும் இல்லை. பெட்டியில் பதிலை எழுதி, கீழே பெயரிட்டுச் சேமிக்கவும்.' },
  readyName: { en: 'Name for the text in the box', ms: 'Nama untuk teks dalam kotak', zh: '为文本框内容命名', ta: 'பெட்டியில் உள்ள உரைக்குப் பெயர்' },
  keep: { en: 'Keep it', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  tg: { en: 'The sender wrote on Telegram and gets this answer in that chat.', ms: 'Penghantar menulis di Telegram dan menerima jawapan ini dalam sembang itu.', zh: '发送人来自 Telegram，会在该聊天中收到此答复。', ta: 'அனுப்பியவர் Telegram இல் எழுதினார்; இந்தப் பதில் அந்த அரட்டையில் கிடைக்கும்.' },
  noMail: { en: 'No email address: the sender sees the answer when they open their link.', ms: 'Tiada e-mel: penghantar melihat jawapan apabila membuka pautan.', zh: '没有邮箱：发送人打开链接时才能看到答复。', ta: 'மின்னஞ்சல் இல்லை: இணைப்பைத் திறக்கும்போது பதிலைப் பார்ப்பார்.' },
  send: { en: 'Send the answer', ms: 'Hantar jawapan', zh: '发送答复', ta: 'பதிலை அனுப்பு' }, save: { en: 'Save the note', ms: 'Simpan nota', zh: '保存备注', ta: 'குறிப்பைச் சேமி' },
  close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' }, reopen: { en: 'Open again', ms: 'Buka semula', zh: '重新打开', ta: 'மீண்டும் திற' },
  del: { en: 'Delete', ms: 'Padam', zh: '删除', ta: 'நீக்கு' },
  delP: { en: 'For a report with a password or a customer\'s details in it. The words and files are deleted for the sender too, and cannot be brought back.', ms: 'Untuk laporan yang mengandungi kata laluan atau butiran pelanggan. Tulisan dan fail turut dipadam untuk penghantar dan tidak boleh dikembalikan.', zh: '用于含有密码或客户资料的报告。文字和文件对发送人也会删除，且无法恢复。', ta: 'கடவுச்சொல் அல்லது வாடிக்கையாளர் விவரங்கள் உள்ள அறிக்கைக்கு. அனுப்பியவருக்கும் நீக்கப்படும், மீட்க முடியாது.' },
  retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
  lost: { en: 'Locked out of two-step sign-in', ms: 'Terkunci daripada log masuk dua langkah', zh: '无法通过两步登录', ta: 'இருபடி உள்நுழைவில் சிக்கியவர்' },
  lostP: { en: 'For an owner who lost the phone and the recovery codes. Staff ask their own owner. First make sure it is them: ask for the business name, when they signed up, and their plan or last payment to us. Never ask for a password or a code.', ms: 'Untuk pemilik yang kehilangan telefon dan kod pemulihan. Staf minta pemilik mereka sendiri. Pastikan dahulu itu benar-benar mereka: tanya nama perniagaan, bila mendaftar, dan pelan atau bayaran terakhir kepada kami. Jangan sekali-kali minta kata laluan atau kod.', zh: '适用于手机和恢复码都丢失的负责人。员工请找自己的负责人。请先确认身份：询问商家名称、注册时间、套餐或最近一次付款。切勿索要密码或验证码。', ta: 'தொலைபேசியையும் மீட்புக் குறியீடுகளையும் இழந்த உரிமையாளருக்கு. பணியாளர்கள் தங்கள் உரிமையாளரைக் கேட்க வேண்டும். முதலில் அவர்தானா என உறுதிசெய்யவும்: வணிகப் பெயர், பதிவு செய்த காலம், திட்டம் அல்லது கடைசிக் கட்டணம் ஆகியவற்றைக் கேட்கவும். கடவுச்சொல்லையோ குறியீட்டையோ ஒருபோதும் கேட்க வேண்டாம்.' },
  lostW: { en: 'We email them at once with a link that stops it. After {0} hours their password alone signs them in, and two-step sign-in is off.', ms: 'Kami menghantar e-mel serta-merta dengan pautan untuk menghentikannya. Selepas {0} jam, kata laluan sahaja membolehkan mereka masuk, dan log masuk dua langkah dimatikan.', zh: '我们会立即发送邮件，内含停止链接。{0} 小时后，仅凭密码即可登录，两步登录随之关闭。', ta: 'நிறுத்துவதற்கான இணைப்புடன் உடனே மின்னஞ்சல் அனுப்புவோம். {0} மணி நேரத்திற்குப் பிறகு கடவுச்சொல் மட்டும் போதும்; இருபடி உள்நுழைவு அணைக்கப்படும்.' },
  addr: { en: 'Their account email', ms: 'E-mel akaun mereka', zh: '对方的账户邮箱', ta: 'அவர்களின் கணக்கு மின்னஞ்சல்' },
  mine: { en: 'Your own password', ms: 'Kata laluan anda sendiri', zh: '您自己的密码', ta: 'உங்கள் சொந்தக் கடவுச்சொல்' },
  code: { en: 'Your recovery code', ms: 'Kod pemulihan anda', zh: '您的恢复码', ta: 'உங்கள் மீட்புக் குறியீடு' },
  begin: { en: 'Start the reset', ms: 'Mulakan tetapan semula', zh: '开始重置', ta: 'மீட்டமைப்பைத் தொடங்கு' },
  from: { en: 'Works from {0}', ms: 'Berkuat kuasa dari {0}', zh: '{0} 起生效', ta: '{0} முதல் செயல்படும்' }, until: { en: 'They can sign in now, until {0}', ms: 'Mereka boleh log masuk sekarang, hingga {0}', zh: '现在即可登录，截止 {0}', ta: 'இப்போது உள்நுழையலாம், {0} வரை' },
  halt: { en: 'Stop', ms: 'Hentikan', zh: '停止', ta: 'நிறுத்து' },
  done: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
} satisfies Record<string, Text>
const hidden = (e: unknown) => e instanceof ApiError && e.status === 404
const Nothing = ({ back }: { back?: boolean }) => <><PageHeader title={t(S.title)} /><EmptyState title={t(S.no404)} action={back ? { label: t(S.title), href: '#/tickets' } : undefined} /></>

type Reset = { id: string; email: string; ready_at: string; expires_at: string; ready: boolean }
function LostPhone() {
  const s = useFetch<{ rows: Reset[]; hours: number }>('/admin/two-step-resets'), a = useAction(), toast = useToast()
  const [email, setEmail] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState(''), [asked, setAsked] = useState(false)
  if (!s.data) return s.err ? <p role="alert" className="mt-8 text-sm text-warn">{msg(s.err)}</p> : null
  const start = () => void a.run(async () => {
    try { await api('POST', '/admin/two-step-resets', { email, password, ...(code.trim() ? { code: code.trim() } : {}) }) }
    catch (e) { if (e instanceof ApiError && e.code === 'sign_in_again') setAsked(true); throw e }
    toast(t(S.done)); setEmail(''); setPassword(''); setCode(''); setAsked(false); s.reload()
  })
  const field = (id: string, label: Text, type: string, value: string, set: (v: string) => void) => (
    <label className="grid gap-1 text-sm font-semibold" htmlFor={id}>{t(label)}<input id={id} className="input min-h-11 font-normal" type={type} required maxLength={type === 'text' ? 20 : 254} autoComplete={type === 'password' ? 'current-password' : 'off'} value={value} onChange={e => set(e.target.value)} /></label>)
  return (
    <details className="card mt-8 max-w-3xl p-5" open={s.data.rows.length > 0 || undefined}>
      <summary className="min-h-11 cursor-pointer content-center font-semibold">{t(S.lost)}{s.data.rows.length > 0 && <span className="tabular-nums"> ({s.data.rows.length})</span>}</summary>
      <p className="mt-2 max-w-[70ch] text-sm">{t(S.lostP)}</p><p className="mt-2 max-w-[70ch] text-sm">{t(S.lostW).replace('{0}', String(s.data.hours))}</p>
      {s.data.rows.length > 0 && <ul className="mt-4">{s.data.rows.map(x => (
        <li key={x.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-hairline py-2"><span className="min-w-0 [overflow-wrap:anywhere]"><span className="block font-semibold">{x.email}</span><span className="block text-sm text-muted">{x.ready ? t(S.until).replace('{0}', when(x.expires_at)) : t(S.from).replace('{0}', when(x.ready_at))}</span></span>
          <button type="button" className="btn min-h-11" disabled={a.busy} aria-label={`${t(S.halt)}: ${x.email}`} onClick={() => void a.run(async () => { await api('POST', `/admin/two-step-resets/${x.id}/stop`, {}); toast(t(S.done)); s.reload() })}>{t(S.halt)}</button></li>))}</ul>}
      <form className="mt-4 grid gap-3" onSubmit={(e: FormEvent) => { e.preventDefault(); start() }}>
        <div className="flex flex-wrap items-end gap-3">{field('r-email', S.addr, 'email', email, setEmail)}{field('r-pw', S.mine, 'password', password, setPassword)}{asked && field('r-code', S.code, 'text', code, setCode)}
          <button className="btn min-h-11" disabled={a.busy}>{t(S.begin)}</button></div>
        <ActionError err={a.err} onRetry={start} label={t(S.retry)} />
      </form>
    </details>)
}

function List() {
  const [status, setStatus] = useState<Status>('open'), [app, setApp] = useState<App | ''>(''), [before, setBefore] = useState(0), [q, setQ] = useState(''), [find, setFind] = useState(''), [tags, setTags] = useState<string[]>([])
  useEffect(() => { const i = setTimeout(() => setFind(q.trim()), 300); return () => clearTimeout(i) }, [q])
  const s = useFetch<{ counts: Record<Status, number>; more: boolean; helped?: { yes: number; no: number }; tags?: { tag: string; n: number }[]; rows: (Omit<Ticket, 'messages' | 'files'> & { priority: boolean; late?: boolean; waited?: number | null })[] }>(`/admin/tickets?status=${status}${app && `&app=${app}`}${before ? `&before=${before}` : ''}${find && `&q=${encodeURIComponent(find)}`}${tags.map(x => `&tag=${encodeURIComponent(x)}`).join('')}`)
  useLookAgain(s.look, 15_000)
  const shown = s.data?.tags?.filter(x => x.n > 0 || tags.includes(x.tag)) ?? []
  if (hidden(s.err)) return <Nothing />
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div role="group" aria-label={t(S.title)} className="flex flex-wrap gap-2">
          {(['open', 'waiting', 'closed'] as const).map(k => <button key={k} type="button" aria-pressed={status === k} className={`btn min-h-11 ${status === k ? 'btn-primary' : ''}`} onClick={() => { setStatus(k); setBefore(0) }}>{t(S[k])} <span className="ml-1.5 tabular-nums">{s.data?.counts[k] ?? ''}</span></button>)}
        </div>
        <label className="flex items-center gap-2 text-sm font-semibold">{t(S.about)}
          <select className="input min-h-11 font-normal" value={app} onChange={e => { setApp(e.target.value as App | ''); setBefore(0) }}><option value="">{t(S.all)}</option>{APPS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
      </div>
      <label className="mb-4 grid max-w-md gap-1 text-sm font-semibold">{t(S.find)}<input type="search" className="input min-h-11 font-normal" maxLength={140} value={q} onChange={e => { setQ(e.target.value); setBefore(0) }} /></label>
      {shown.length > 0 && <div role="group" aria-label={t(S.tagBy)} className="mb-4 flex flex-wrap items-center gap-2">
        {shown.map(x => <button key={x.tag} type="button" className="tk-tag" style={hue(x.tag)} aria-pressed={tags.includes(x.tag)} onClick={() => { setTags(v => v.includes(x.tag) ? v.filter(y => y !== x.tag) : [...v, x.tag].slice(-10)); setBefore(0) }}>{x.tag}<span className="ml-1.5 tabular-nums">{x.n}</span></button>)}
        {tags.length > 0 && <button type="button" className="min-h-11 cursor-pointer px-2 text-sm underline" onClick={() => { setTags([]); setBefore(0) }}>{t(S.tagAll)}</button>}
      </div>}
      <Async s={s} rows={4} empty={!s.data?.rows.length} emptyText={t(S.none)}>
        <ul className="card grid p-0">
          {s.data?.rows.map(x => (
            <li key={x.no} className="border-t border-hairline first:border-t-0">
              <a href={`#/tickets/${x.no}`} className="block px-4 py-3 hover:bg-tint">
                <span className="block font-semibold [overflow-wrap:anywhere]">{x.title}{x.priority && <span className="badge ml-2">{t(S.first)}</span>}{x.late && <span className="chip chip-warn ml-2">{t(S.late).replace('{0}', String(Math.floor((x.waited ?? 0) / 60)))}</span>}</span>
                <span className="mt-0.5 block text-sm text-muted"><span className="tabular-nums">{x.no}</span> · {nameOf(KINDS, x.kind)} · {nameOf(APPS, x.app)}{x.version && ` ${x.version}`} · {when(x.updated_at)}{find && ` · ${t(S[x.status])}`}{x.helped != null && ` · ${t(x.helped ? S.helped : S.not)}`}</span>
                {!!x.tags?.length && <span className="mt-1.5 flex flex-wrap gap-1.5">{x.tags.map(y => <Tag key={y} name={y} />)}</span>}</a>
            </li>
          ))}
        </ul>
        <p className="mt-4 flex gap-3">{before > 0 && <button type="button" className="btn min-h-11" onClick={() => setBefore(0)}>{t(S.newest)}</button>}
          {s.data?.more && <button type="button" className="btn min-h-11" onClick={() => setBefore(Math.min(...s.data!.rows.map(x => Number(x.no))))}>{t(S.older)}</button>}</p>
      </Async>
      {!!s.data?.helped && s.data.helped.yes + s.data.helped.no > 0 && <p className="mt-4 text-sm text-muted">{t(S.help).replace('{0}', String(s.data.helped.yes)).replace('{1}', String(s.data.helped.no))}</p>}
      <LostPhone />
    </>
  )
}

type Ready = { id: number; name: string; body: string }
function ReadyAnswers({ text, use }: { text: string; use: (s: string) => void }) {
  const s = useFetch<{ rows: Ready[] }>('/admin/ticket-answers'), a = useAction(), toast = useToast(), [name, setName] = useState('')
  const keep = () => void a.run(async () => { await api('PUT', '/admin/ticket-answers', { name, body: text }); toast(t(S.done)); setName(''); s.reload() })
  return (
    <details><summary className="min-h-11 cursor-pointer content-center font-semibold">{t(S.ready)}{!!s.data?.rows.length && <span className="tabular-nums"> ({s.data.rows.length})</span>}</summary>
      <div className="grid gap-3 pb-2">
        <p className="text-sm text-muted">{t(s.data?.rows.length ? S.readyP : S.readyNone)}</p>
        {!!s.data?.rows.length && <ul className="grid gap-2">{s.data.rows.map(x => <li key={x.id} className="flex items-center gap-2">
          <button type="button" className="btn min-h-11 min-w-0 flex-1 justify-start text-left" onClick={() => use(x.body)}><span className="truncate">{x.name}</span></button>
          <button type="button" className="btn min-h-11" disabled={a.busy} aria-label={`${t(S.del)}: ${x.name}`} onClick={() => void a.run(async () => { await api('DELETE', `/admin/ticket-answers/${x.id}`); s.reload() })}>{t(S.del)}</button></li>)}</ul>}
        <div className="flex flex-wrap items-end gap-2"><label className="grid min-w-0 flex-1 gap-1 text-sm font-semibold">{t(S.readyName)}<input className="input min-h-11 font-normal" maxLength={80} value={name} onChange={e => setName(e.target.value)} /></label>
          <button type="button" className="btn min-h-11" disabled={a.busy || !name.trim() || !text.trim()} onClick={keep}>{t(S.keep)}</button></div>
        <ActionError err={a.err} onRetry={keep} label={t(S.retry)} />
      </div></details>)
}

const STARTERS = ['bug', 'billing', 'feature', 'sign-in', 'telegram', 'urgent']  // offered while typing, next to the ones in use
function Tags({ x, path, done }: { x: Ticket; path: string; done: () => void }) {
  const a = useAction(), [name, setName] = useState(''), have = x.tags ?? []
  const put = (tags: string[]) => a.run(async () => { await api('PUT', `${path}/tags`, { tags }); setName(''); done() })
  const add = () => { if (name.trim()) void put([...have, name]) }
  return (
    <section aria-labelledby="d-tags" className="mb-6 grid gap-2 border-b border-hairline pb-5">
      <h2 id="d-tags" className="font-semibold">{t(S.tags)}</h2><p className="text-sm text-muted">{t(S.tagsP)}</p>
      <div className="flex flex-wrap items-center gap-2">
        {have.map(y => <button key={y} type="button" className="tk-tag" style={hue(y)} disabled={a.busy} aria-label={t(S.tagOff).replace('{0}', y)} onClick={() => void put(have.filter(z => z !== y))}>{y}<span aria-hidden className="ml-2">×</span></button>)}
        {have.length < 10 && <form className="flex gap-2" onSubmit={(e: FormEvent) => { e.preventDefault(); add() }}>
          <input className="input min-h-11 w-40" list="d-tag-list" maxLength={30} aria-label={t(S.tagNew)} placeholder={t(S.tagNew)} value={name} onChange={e => setName(e.target.value.replace(/,/g, ''))} />
          <datalist id="d-tag-list">{[...new Set([...(x.known_tags ?? []), ...STARTERS])].filter(y => !have.includes(y)).map(y => <option key={y} value={y} />)}</datalist>
          <button className="btn min-h-11" disabled={a.busy || !name.trim()}>{t(S.tagAdd)}</button></form>}
      </div>
      <ActionError err={a.err} onRetry={add} label={t(S.retry)} />
    </section>)
}

function One({ no }: { no: string }) {
  const path = `/admin/tickets/${encodeURIComponent(no)}`
  const s = useFetch<Ticket>(path), x = s.data, a = useAction(), toast = useToast()
  const [text, setText] = useState(''), [note, setNote] = useState(false), [shut, setShut] = useState(false), [ask, setAsk] = useState(false)
  useLookAgain(s.look, 10_000)  // the sender writes while this is open
  if (hidden(s.err)) return <Nothing back />
  const post = (what: string, body: unknown) => a.run(async () => { await api('POST', `${path}/${what}`, body); toast(t(S.done)); setText(''); s.reload() })
  const send = () => void post('reply', { text, note, close: shut && !note })
  return (
    <>
      <PageHeader back={{ href: '#/tickets', label: t(S.title) }} title={x?.title ?? no}
        description={x && <span className="[overflow-wrap:anywhere]">{x.no} · {t(S[x.status])} · {nameOf(KINDS, x.kind)} · {nameOf(APPS, x.app)}{x.version && ` ${x.version}`}{x.reference && ` · ${x.reference}`}{x.email && ` · ${x.email}`} · {LANGS.find(l => l[0] === x.lang)?.[1]}{x.helped != null && ` · ${t(x.helped ? S.helped : S.not)}`}</span>} />
      <Async s={s} rows={4}>
        {x && <div className="card max-w-3xl p-5">
          <Tags x={x} path={path} done={s.look} />
          <Thread x={x} id={x.id!} who={k => t(k === 'team' ? S.team : k === 'note' ? S.note : S.sender)} />
          <form className="tk-form mt-8 grid gap-3 border-t border-hairline pt-5" onSubmit={(e: FormEvent) => { e.preventDefault(); send() }}>
            {!note && <ReadyAnswers text={text} use={b => setText(v => (v.trim() ? v.trimEnd() + '\n\n' : '') + b)} />}
            <label htmlFor="d-text" className="font-semibold">{t(note ? S.note : S.answer)}</label>
            <textarea id="d-text" className="input w-full py-2" rows={5} required maxLength={5000} value={text} onChange={e => setText(e.target.value)} />
            <label className="flex min-h-11 items-center gap-2"><input type="checkbox" className="size-5" checked={note} onChange={e => setNote(e.target.checked)} />{t(S.asNote)}</label>
            {!note && <><label className="flex min-h-11 items-center gap-2"><input type="checkbox" className="size-5" checked={shut} onChange={e => setShut(e.target.checked)} />{t(S.andClose)}</label>
              <p className="text-sm text-muted">{t(x.answers_by_telegram ? S.tg : x.answers_by_email ? S.mail : S.noMail)}</p></>}
            <ActionError err={a.err} onRetry={send} label={t(S.retry)} />
            <div className="flex flex-wrap gap-3"><button className="btn btn-primary min-h-11" disabled={a.busy}>{t(note ? S.save : S.send)}</button>
              <button type="button" className="btn min-h-11" disabled={a.busy} onClick={() => void post('status', { status: x.status === 'closed' ? 'open' : 'closed' })}>{t(x.status === 'closed' ? S.reopen : S.close)}</button>
              <button type="button" className="btn btn-danger min-h-11" disabled={a.busy} onClick={() => setAsk(true)}>{t(S.del)}</button></div>
          </form>
        </div>}
      </Async>
      <ConfirmDialog open={ask} danger title={`${t(S.del)}: ${no}`} body={t(S.delP)} confirmLabel={t(S.del)} onCancel={() => setAsk(false)}
        onConfirm={() => { setAsk(false); void a.run(async () => { await api('POST', `${path}/delete`, {}); location.hash = '#/tickets' }) }} />
    </>
  )
}

export function DeskView({ arg }: { arg?: string }) { useLang(); return arg ? <One key={arg} no={arg} /> : <List /> }
