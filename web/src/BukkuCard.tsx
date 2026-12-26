import { useState } from 'react'
import { api } from './api'
import { ConfirmDialog } from './kit'
import { Async, PageSetup, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { methodName } from './PayMethod'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Bukku (src/api/bukku.py): invoices, payments, credit notes and refunds into the business's own Bukku company. Connect, choose accounts, send.
const S = {
  h: { en: 'Send to Bukku', ms: 'Hantar ke Bukku', zh: '发送到 Bukku', ta: 'Bukku க்கு அனுப்பு' },
  hint: { en: 'Your customers, invoices, payments and credit notes go into your own Bukku account, so nobody types them again. Your costs are never sent.', ms: 'Pelanggan, invois, bayaran dan nota kredit anda masuk ke akaun Bukku anda sendiri, jadi tiada siapa perlu menaipnya semula. Kos anda tidak pernah dihantar.', zh: '您的客户、发票、付款和贷项通知单会进入您自己的 Bukku 账户，无需再次录入。成本绝不会发送。', ta: 'வாடிக்கையாளர்கள், இன்வாய்ஸ்கள், கட்டணங்கள், கடன் குறிப்புகள் உங்கள் சொந்த Bukku கணக்கில் சேரும்; மீண்டும் தட்டச்சு செய்ய வேண்டாம். உங்கள் செலவுகள் அனுப்பப்படாது.' },
  where: { en: 'In Bukku, open Control Panel, then Integrations, and switch on API Access. It needs a paid Bukku plan. Copy the token here.', ms: 'Di Bukku, buka Control Panel, kemudian Integrations, dan hidupkan API Access. Ia memerlukan pelan Bukku berbayar. Salin token ke sini.', zh: '在 Bukku 打开 Control Panel，再打开 Integrations，开启 API Access（需要付费的 Bukku 套餐），然后把令牌复制到这里。', ta: 'Bukku இல் Control Panel, பிறகு Integrations ஐத் திறந்து API Access ஐ இயக்கவும். கட்டண Bukku திட்டம் தேவை. டோக்கனை இங்கே நகலெடுக்கவும்.' },
  not: { en: 'LARIS is not part of Bukku. It uses the connection Bukku offers to its customers.', ms: 'LARIS bukan sebahagian daripada Bukku. Ia menggunakan sambungan yang Bukku tawarkan kepada pelanggannya.', zh: 'LARIS 不隶属于 Bukku，只是使用 Bukku 提供给客户的连接方式。', ta: 'LARIS, Bukku இன் பகுதி அல்ல. Bukku தன் வாடிக்கையாளர்களுக்கு வழங்கும் இணைப்பைப் பயன்படுத்துகிறது.' },
  sub: { en: 'Your Bukku address', ms: 'Alamat Bukku anda', zh: '您的 Bukku 网址', ta: 'உங்கள் Bukku முகவரி' }, token: { en: 'Token', ms: 'Token', zh: '令牌', ta: 'டோக்கன்' },
  test: { en: 'This is a Bukku test account', ms: 'Ini akaun ujian Bukku', zh: '这是 Bukku 测试账户', ta: 'இது Bukku சோதனைக் கணக்கு' },
  connect: { en: 'Connect Bukku', ms: 'Sambung Bukku', zh: '连接 Bukku', ta: 'Bukku ஐ இணை' }, connected: { en: 'Bukku is connected. Now choose the accounts.', ms: 'Bukku telah disambung. Sekarang pilih akaun.', zh: 'Bukku 已连接，现在请选择科目。', ta: 'Bukku இணைக்கப்பட்டது. இப்போது கணக்குகளைத் தேர்ந்தெடுக்கவும்.' },
  ask: { en: 'Which Bukku accounts should LARIS use? Ask your bookkeeper if you are not sure.', ms: 'Akaun Bukku yang mana patut LARIS gunakan? Tanya penjaga akaun anda jika tidak pasti.', zh: 'LARIS 应使用哪些 Bukku 科目？如不确定，请询问您的记账员。', ta: 'LARIS எந்த Bukku கணக்குகளைப் பயன்படுத்த வேண்டும்? உறுதியாகத் தெரியாவிட்டால் கணக்காளரைக் கேளுங்கள்.' },
  income: { en: 'Sales go to', ms: 'Jualan masuk ke', zh: '销售记入', ta: 'விற்பனை சேரும் கணக்கு' }, tax: { en: 'Your SST code', ms: 'Kod SST anda', zh: '您的 SST 税码', ta: 'உங்கள் SST குறியீடு' },
  money: { en: 'Money paid by {0} goes to', ms: 'Wang melalui {0} masuk ke', zh: '以{0}收到的款项记入', ta: '{0} வழி வரும் பணம் சேரும் கணக்கு' }, pick: { en: 'Choose', ms: 'Pilih', zh: '请选择', ta: 'தேர்ந்தெடு' }, noneOf: { en: 'Not used', ms: 'Tidak digunakan', zh: '不使用', ta: 'பயன்படுத்தவில்லை' },
  start: { en: 'Send from this date on', ms: 'Hantar mulai tarikh ini', zh: '从此日期开始发送', ta: 'இந்தத் தேதி முதல் அனுப்பு' }, startHint: { en: 'Older invoices stay out, since they may be in Bukku already.', ms: 'Invois lama tidak dihantar kerana mungkin sudah ada dalam Bukku.', zh: '更早的发票不会发送，因为 Bukku 中可能已有。', ta: 'பழைய இன்வாய்ஸ்கள் Bukku இல் ஏற்கெனவே இருக்கலாம் என்பதால் அனுப்பப்படாது.' },
  save: { en: 'Save accounts', ms: 'Simpan akaun', zh: '保存科目', ta: 'கணக்குகளைச் சேமி' }, saved: { en: 'Accounts saved', ms: 'Akaun disimpan', zh: '科目已保存', ta: 'கணக்குகள் சேமிக்கப்பட்டன' }, change: { en: 'Change accounts', ms: 'Tukar akaun', zh: '更改科目', ta: 'கணக்குகளை மாற்று' },
  drop: { en: 'Disconnect Bukku', ms: 'Putuskan Bukku', zh: '断开 Bukku', ta: 'Bukku ஐத் துண்டி' }, dropAsk: { en: 'What was sent stays in Bukku. LARIS forgets the token.', ms: 'Apa yang sudah dihantar kekal dalam Bukku. LARIS melupakan token itu.', zh: '已发送的内容保留在 Bukku 中，LARIS 会删除令牌。', ta: 'அனுப்பியவை Bukku இல் இருக்கும். LARIS டோக்கனை மறந்துவிடும்.' },
  invoice: { en: 'Invoices', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்கள்' }, payment: { en: 'Payments', ms: 'Bayaran', zh: '付款', ta: 'கட்டணங்கள்' }, credit_note: { en: 'Credit notes', ms: 'Nota kredit', zh: '贷项通知单', ta: 'கடன் குறிப்புகள்' }, refund: { en: 'Money given back', ms: 'Wang dipulangkan', zh: '退款', ta: 'திருப்பிய பணம்' },
  go: { en: 'Send to Bukku now', ms: 'Hantar ke Bukku sekarang', zh: '立即发送到 Bukku', ta: 'இப்போது Bukku க்கு அனுப்பு' }, going: { en: 'Sending. {0} left.', ms: 'Menghantar. Tinggal {0}.', zh: '正在发送，还剩 {0} 份。', ta: 'அனுப்புகிறது. மீதம் {0}.' },
  sent: { en: '{0} sent to Bukku', ms: '{0} dihantar ke Bukku', zh: '已发送 {0} 份到 Bukku', ta: '{0} Bukku க்கு அனுப்பப்பட்டன' }, left: { en: 'Ready to send', ms: 'Sedia dihantar', zh: '待发送', ta: 'அனுப்பத் தயார்' },
  all: { en: 'Everything is in Bukku.', ms: 'Semuanya sudah ada dalam Bukku.', zh: '全部都已在 Bukku 中。', ta: 'எல்லாம் Bukku இல் உள்ளன.' }, last: { en: 'Last sent {0}', ms: 'Kali terakhir dihantar {0}', zh: '上次发送：{0}', ta: 'கடைசியாக அனுப்பியது {0}' },
  held: { en: '{0} wait until their order has an invoice in Bukku.', ms: '{0} menunggu sehingga pesanannya ada invois dalam Bukku.', zh: '{0} 份要等其订单在 Bukku 中有发票后才发送。', ta: '{0} ஆர்டருக்கான இன்வாய்ஸ் Bukku இல் வரும் வரை காத்திருக்கின்றன.' },
  problems: { en: 'Not taken by Bukku', ms: 'Tidak diterima oleh Bukku', zh: 'Bukku 未接收', ta: 'Bukku ஏற்காதவை' }, drafts: { en: 'Check these in Bukku', ms: 'Semak ini dalam Bukku', zh: '请在 Bukku 中核对', ta: 'இவற்றை Bukku இல் சரிபார்க்கவும்' },
} satisfies Record<string, Text>
const KINDS = ['invoice', 'payment', 'credit_note', 'refund'] as const, WAYS = ['cash', 'transfer', 'duitnow', 'cheque', 'card', 'other'] as const

interface Conf { configured: boolean; subdomain?: string; ready?: boolean; start_on?: string; choices?: Record<string, number> }
interface Acc { id: number; name: string; rate?: string }
interface State { waiting: Record<typeof KINDS[number], number>; left: number; held: number; sent: number; last_at: string | null; problems: { kind: typeof KINDS[number]; doc_no: string; note: string }[]; drafts: { doc_no: string; note: string }[] }

function Accounts({ conf, onSaved }: { conf: Conf; onSaved: () => void }) {
  const s = useFetch<{ income: Acc[]; money: Acc[]; tax: Acc[] }>('/settings/bukku/choices')
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const save = async (f: FormData) => {
    setBusy(true)
    try {
      const num = (k: string) => Number(f.get(k)) || null
      await api('PUT', '/settings/bukku/choices', { income: num('income'), tax: num('tax'), ...Object.fromEntries(WAYS.map(w => [w, num(w)])), start_on: f.get('start_on') })
      toast(t(S.saved)); onSaved()
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const pick = (name: string, label: string, list: Acc[], need = false) => <label key={name} className="grid min-w-0 gap-1 text-sm"><span>{label}</span>
    <select className="input w-full" name={name} required={need} defaultValue={conf.choices?.[name] ?? (need && list.length === 1 ? list[0].id : '')}>
      <option value="">{t(need ? S.pick : S.noneOf)}</option>{list.map(a => <option key={a.id} value={a.id}>{a.name}{a.rate ? ` (${Number(a.rate)}%)` : ''}</option>)}</select></label>
  return (
    <Async s={s}>{s.data && <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void save(new FormData(e.currentTarget)) }}>
      <p className="text-sm">{t(S.ask)}</p>
      <div className="grid gap-3 sm:grid-cols-2">
        {pick('income', t(S.income), s.data.income, true)}{pick('tax', t(S.tax), s.data.tax)}
        {WAYS.map(w => pick(w, t(S.money).replace('{0}', methodName(w)), s.data!.money))}
        <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.start)}</span><input className="input w-full" type="date" name="start_on" required defaultValue={conf.start_on} aria-describedby="bukku-start" /><span id="bukku-start" className="text-muted">{t(S.startHint)}</span></label>
      </div>
      <div><button className="btn btn-primary" disabled={busy}>{t(S.save)}</button></div>
    </form>}</Async>
  )
}

function Send() {
  const s = useFetch<State>('/bukku')
  const toast = useToast()
  const [left, setLeft] = useState<number>()
  const go = async () => {
    let n = 0
    setLeft(s.data?.left)
    try {
      for (;;) {
        const r = await api<{ sent: number; left: number; stopped: string | null }>('POST', '/bukku/send', {})
        n += r.sent; setLeft(r.left)
        if (r.stopped) { toast.error(r.stopped); break }
        if (!r.sent || !r.left) break
      }
    } catch (e) { toast.error(msg(e)) } finally { setLeft(undefined); s.reload(); if (n) toast(t(S.sent).replace('{0}', String(n))) }
  }
  const list = (head: Text, rows: { doc_no: string; note: string }[]) => rows.length > 0 && <section className="grid gap-1"><h3 className="font-semibold">{t(head)}</h3>
    <ul className="grid gap-2 text-sm">{rows.map(x => <li key={x.doc_no}><span className="font-semibold">{x.doc_no}</span>: {x.note}</li>)}</ul></section>
  return (
    <Async s={s}>{s.data && <div className="grid gap-3">
      {s.data.left > 0 ? <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm" aria-label={t(S.left)}>{KINDS.filter(k => s.data!.waiting[k]).map(k => <div key={k} className="flex gap-2"><dt>{t(S[k])}</dt><dd className="font-semibold tabular-nums">{s.data!.waiting[k]}</dd></div>)}</dl>
        : <p>{s.data.sent ? t(S.all) : ''}</p>}
      {s.data.held > 0 && <p className="text-sm text-muted">{t(S.held).replace('{0}', String(s.data.held))}</p>}
      <div className="flex flex-wrap items-center gap-3"><button type="button" className="btn btn-primary" disabled={left !== undefined || !s.data.left} onClick={() => void go()}>{t(S.go)}</button>
        <span role="status" className="text-sm text-muted">{left !== undefined ? t(S.going).replace('{0}', String(left)) : s.data.last_at ? t(S.last).replace('{0}', new Date(s.data.last_at).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' })) : ''}</span></div>
      {list(S.problems, s.data.problems)}{list(S.drafts, s.data.drafts)}
    </div>}</Async>
  )
}

export function BukkuCard({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<Conf>('/settings/bukku')
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const [edit, setEdit] = useState(false)
  const [drop, setDrop] = useState(false)
  const c = s.data
  if (!c || (!owner && !c.ready)) return null
  const run = async (f: () => Promise<unknown>) => { setBusy(true); try { await f(); s.reload() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) } }
  return (
    <PageSetup key={String(c.configured)} title={t(S.h)} hint={t(S.hint)} icon="upload" open={c.configured}>
      {!c.configured ? <form className="grid gap-3" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget)
        void run(async () => { await api('PUT', '/settings/bukku', { subdomain: f.get('sub'), token: String(f.get('token')).trim(), staging: !!f.get('test') }); toast(t(S.connected)) }) }}>
        <p className="text-sm">{t(S.where)}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.sub)}</span><input className="input w-full" name="sub" required maxLength={120} placeholder="kedaisaya.bukku.my" autoCapitalize="none" spellCheck={false} /></label>
          <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.token)}</span><input className="input w-full" name="token" type="password" autoComplete="off" required minLength={20} maxLength={2000} /></label></div>
        <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" name="test" />{t(S.test)}</label>
        <div className="flex flex-wrap items-center gap-3"><button className="btn btn-primary" disabled={busy}>{t(S.connect)}</button><span className="text-sm text-muted">{t(S.not)}</span></div>
      </form> : <>
        <p className="text-sm text-muted">{c.subdomain}.bukku.my</p>
        {owner && (edit || !c.ready) ? <Accounts conf={c} onSaved={() => { setEdit(false); s.reload() }} /> : <Send />}
        {owner && <div className="flex flex-wrap gap-2">{c.ready && !edit && <button type="button" className="btn" onClick={() => setEdit(true)}>{t(S.change)}</button>}
          <button type="button" className="btn" disabled={busy} onClick={() => setDrop(true)}>{t(S.drop)}</button></div>}
      </>}
      <ConfirmDialog open={drop} title={t(S.drop)} body={t(S.dropAsk)} confirmLabel={t(S.drop)} danger onCancel={() => setDrop(false)} onConfirm={() => { setDrop(false); setEdit(false); void run(() => api('DELETE', '/settings/bukku')) }} />
    </PageSetup>
  )
}
