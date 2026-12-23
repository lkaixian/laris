import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, api } from './api'
import { LANGS, t, useLang } from './i18n'
import type { Text } from './i18n'
import { ConfirmDialog } from './kit'
import { useToast } from './Toast'
import { ActionError, Async, EmptyState, PageHeader, useAction, useFetch } from './ui'
import { APPS, KINDS, Thread, nameOf, when } from './ticketKit'
import type { App, Status, Ticket } from './ticketKit'

// #/tickets and #/tickets/<number>: the LARIS team's side of the help desk (src/api/tickets.py). Same person as Issue licences; anyone else gets 404.
const S = {
  title: { en: 'Help desk', ms: 'Meja bantuan', zh: '服务台', ta: 'உதவி மேசை' },
  desc: { en: 'What people sent us from the website, the apps and LARIS Enterprise.', ms: 'Apa yang dihantar kepada kami dari laman web, aplikasi dan LARIS Enterprise.', zh: '来自网站、应用和 LARIS Enterprise 的反馈。', ta: 'வலைத்தளம், செயலிகள், LARIS Enterprise இலிருந்து வந்தவை.' },
  open: { en: 'To answer', ms: 'Perlu dijawab', zh: '待答复', ta: 'பதிலளிக்க வேண்டியவை' },
  waiting: { en: 'Answered', ms: 'Sudah dijawab', zh: '已答复', ta: 'பதிலளித்தவை' },
  closed: { en: 'Closed', ms: 'Ditutup', zh: '已关闭', ta: 'மூடியவை' },
  about: { en: 'About', ms: 'Mengenai', zh: '关于', ta: 'எதைப் பற்றி' },
  all: { en: 'All apps', ms: 'Semua aplikasi', zh: '所有应用', ta: 'அனைத்துச் செயலிகள்' },
  none: { en: 'Nothing here', ms: 'Tiada apa-apa di sini', zh: '这里没有内容', ta: 'இங்கே எதுவும் இல்லை' },
  older: { en: 'Older ones', ms: 'Yang lebih lama', zh: '更早的', ta: 'பழையவை' }, newest: { en: 'Newest', ms: 'Terbaharu', zh: '最新', ta: 'புதியவை' },
  no404: { en: 'There is nothing at this address.', ms: 'Tiada apa-apa di alamat ini.', zh: '此地址没有内容。', ta: 'இந்த முகவரியில் எதுவும் இல்லை.' },
  sender: { en: 'Sender', ms: 'Penghantar', zh: '发送人', ta: 'அனுப்பியவர்' }, team: { en: 'LARIS team', ms: 'Pasukan LARIS', zh: 'LARIS 团队', ta: 'LARIS குழு' },
  note: { en: 'Private note', ms: 'Nota dalaman', zh: '内部备注', ta: 'உள் குறிப்பு' },
  answer: { en: 'Answer', ms: 'Jawapan', zh: '答复', ta: 'பதில்' },
  asNote: { en: 'Private note: the sender never sees it', ms: 'Nota dalaman: penghantar tidak melihatnya', zh: '内部备注：发送人看不到', ta: 'உள் குறிப்பு: அனுப்பியவர் பார்க்க முடியாது' },
  andClose: { en: 'Close it with this answer', ms: 'Tutup bersama jawapan ini', zh: '答复后关闭', ta: 'இந்தப் பதிலுடன் மூடு' },
  mail: { en: 'The sender gets an email that there is an answer.', ms: 'Penghantar menerima e-mel bahawa ada jawapan.', zh: '发送人会收到有新答复的邮件。', ta: 'பதில் உள்ளதென அனுப்பியவருக்கு மின்னஞ்சல் செல்லும்.' },
  noMail: { en: 'No email address: the sender sees the answer when they open their link.', ms: 'Tiada e-mel: penghantar melihat jawapan apabila membuka pautan.', zh: '没有邮箱：发送人打开链接时才能看到答复。', ta: 'மின்னஞ்சல் இல்லை: இணைப்பைத் திறக்கும்போது பதிலைப் பார்ப்பார்.' },
  send: { en: 'Send the answer', ms: 'Hantar jawapan', zh: '发送答复', ta: 'பதிலை அனுப்பு' }, save: { en: 'Save the note', ms: 'Simpan nota', zh: '保存备注', ta: 'குறிப்பைச் சேமி' },
  close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' }, reopen: { en: 'Open again', ms: 'Buka semula', zh: '重新打开', ta: 'மீண்டும் திற' },
  del: { en: 'Delete', ms: 'Padam', zh: '删除', ta: 'நீக்கு' },
  delP: { en: 'For a report with a password or a customer\'s details in it. The words and files are deleted for the sender too, and cannot be brought back.', ms: 'Untuk laporan yang mengandungi kata laluan atau butiran pelanggan. Tulisan dan fail turut dipadam untuk penghantar dan tidak boleh dikembalikan.', zh: '用于含有密码或客户资料的报告。文字和文件对发送人也会删除，且无法恢复。', ta: 'கடவுச்சொல் அல்லது வாடிக்கையாளர் விவரங்கள் உள்ள அறிக்கைக்கு. அனுப்பியவருக்கும் நீக்கப்படும், மீட்க முடியாது.' },
  retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
  done: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
} satisfies Record<string, Text>
const hidden = (e: unknown) => e instanceof ApiError && e.status === 404
const Nothing = ({ back }: { back?: boolean }) => <><PageHeader title={t(S.title)} /><EmptyState title={t(S.no404)} action={back ? { label: t(S.title), href: '#/tickets' } : undefined} /></>

function List() {
  const [status, setStatus] = useState<Status>('open'), [app, setApp] = useState<App | ''>(''), [before, setBefore] = useState(0)
  const s = useFetch<{ counts: Record<Status, number>; more: boolean; rows: Omit<Ticket, 'messages' | 'files'>[] }>(`/admin/tickets?status=${status}${app && `&app=${app}`}${before ? `&before=${before}` : ''}`)
  if (hidden(s.err)) return <Nothing />
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div role="group" aria-label={t(S.title)} className="flex flex-wrap gap-2">
          {(['open', 'waiting', 'closed'] as const).map(k => <button key={k} type="button" aria-pressed={status === k} className={`btn min-h-11 ${status === k ? 'btn-primary' : ''}`} onClick={() => { setStatus(k); setBefore(0) }}>{t(S[k])} <span className="tabular-nums">{s.data?.counts[k] ?? ''}</span></button>)}
        </div>
        <label className="flex items-center gap-2 text-sm font-semibold">{t(S.about)}
          <select className="input min-h-11 font-normal" value={app} onChange={e => { setApp(e.target.value as App | ''); setBefore(0) }}><option value="">{t(S.all)}</option>{APPS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
      </div>
      <Async s={s} rows={4} empty={!s.data?.rows.length} emptyText={t(S.none)}>
        <ul className="card grid p-0">
          {s.data?.rows.map(x => (
            <li key={x.no} className="border-t border-hairline first:border-t-0">
              <a href={`#/tickets/${x.no}`} className="block px-4 py-3 hover:bg-tint">
                <span className="block font-semibold [overflow-wrap:anywhere]">{x.title}</span>
                <span className="mt-0.5 block text-sm text-muted"><span className="tabular-nums">{x.no}</span> · {nameOf(KINDS, x.kind)} · {nameOf(APPS, x.app)}{x.version && ` ${x.version}`} · {when(x.updated_at)}</span></a>
            </li>
          ))}
        </ul>
        <p className="mt-4 flex gap-3">{before > 0 && <button type="button" className="btn min-h-11" onClick={() => setBefore(0)}>{t(S.newest)}</button>}
          {s.data?.more && <button type="button" className="btn min-h-11" onClick={() => setBefore(s.data!.rows.at(-1)!.no)}>{t(S.older)}</button>}</p>
      </Async>
    </>
  )
}

function One({ no }: { no: string }) {
  const path = `/admin/tickets/${encodeURIComponent(no)}`
  const s = useFetch<Ticket>(path), x = s.data, a = useAction(), toast = useToast()
  const [text, setText] = useState(''), [note, setNote] = useState(false), [shut, setShut] = useState(false), [ask, setAsk] = useState(false)
  if (hidden(s.err)) return <Nothing back />
  const post = (what: string, body: unknown) => a.run(async () => { await api('POST', `${path}/${what}`, body); toast(t(S.done)); setText(''); s.reload() })
  const send = () => void post('reply', { text, note, close: shut && !note })
  return (
    <>
      <PageHeader back={{ href: '#/tickets', label: t(S.title) }} title={x?.title ?? no}
        description={x && <span className="[overflow-wrap:anywhere]">{x.no} · {t(S[x.status])} · {nameOf(KINDS, x.kind)} · {nameOf(APPS, x.app)}{x.version && ` ${x.version}`}{x.reference && ` · ${x.reference}`}{x.email && ` · ${x.email}`} · {LANGS.find(l => l[0] === x.lang)?.[1]}</span>} />
      <Async s={s} rows={4}>
        {x && <div className="card max-w-3xl p-5">
          <Thread x={x} id={x.id!} who={k => t(k === 'team' ? S.team : k === 'note' ? S.note : S.sender)} />
          <form className="tk-form mt-8 grid gap-3 border-t border-hairline pt-5" onSubmit={(e: FormEvent) => { e.preventDefault(); send() }}>
            <label htmlFor="d-text" className="font-semibold">{t(note ? S.note : S.answer)}</label>
            <textarea id="d-text" className="input w-full py-2" rows={5} required maxLength={5000} value={text} onChange={e => setText(e.target.value)} />
            <label className="flex min-h-11 items-center gap-2"><input type="checkbox" className="size-5" checked={note} onChange={e => setNote(e.target.checked)} />{t(S.asNote)}</label>
            {!note && <><label className="flex min-h-11 items-center gap-2"><input type="checkbox" className="size-5" checked={shut} onChange={e => setShut(e.target.checked)} />{t(S.andClose)}</label>
              <p className="text-sm text-muted">{t(x.answers_by_email ? S.mail : S.noMail)}</p></>}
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
