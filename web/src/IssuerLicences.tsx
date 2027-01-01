import { useState } from 'react'
import { api, getAccount } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang, locale } from './i18n'
import type { Text } from './i18n'
import { buildPayload, signToken } from './licenseSign'
import type { Custom } from './licenseSign'
import type { Key } from './Issuer'
import { planName } from './PlanBadge'
import { STEP } from './Licence'
import { CustomFields, customOf, formOf } from './CustomLicence'

// Step 3 of the operator page: every business on this server. Change or renew signs a new key in this tab; revoke and restore need no key.
type Level = keyof typeof STEP
interface Row {
  id: string; org: string; email: string | null; seats_used: number; status: 'none' | 'active' | 'expiring' | 'expired' | 'invalid' | 'revoked'
  plan: string | null; seats: number | null; expires_at: string | null; revoke_reason: string | null; custom?: Custom | null; sent_plan?: { name: string; own_server: boolean } | null
  standing?: { level: Exclude<Level, 'good'>; reason: string; since: string } | null; notices?: number; unpaid_days?: number
}
const PAID = { starter: ['Lite', 3], standard: ['Standard', 15], pro: ['Pro', 1000], enterprise: ['Enterprise', 1000], custom: ['Custom', 10] } as const
const STATUS: Record<Row['status'], Text> = {
  none: { en: 'No licence', ms: 'Tiada lesen', zh: '无许可证' }, active: { en: 'Active', ms: 'Aktif', zh: '有效' },
  expiring: { en: 'Ending soon', ms: 'Hampir tamat', zh: '即将到期' }, expired: { en: 'Expired', ms: 'Tamat tempoh', zh: '已过期' },
  invalid: { en: 'Not valid', ms: 'Tidak sah', zh: '无效' }, revoked: { en: 'Revoked', ms: 'Ditarik balik', zh: '已撤销' },
}
// Enterprise is entered on the customer's own server: both keys, in case the email does not arrive.
function Keys({ pub, token, custom }: { pub: string; token: string; custom: boolean }) {
  const toast = useToast()
  const copy = (s: string) => void navigator.clipboard.writeText(s).then(() => toast(t({ en: 'Copied.', ms: 'Disalin.', zh: '已复制。' })), () => toast.error(t({ en: 'Could not copy. Select the text instead.', ms: 'Tidak dapat menyalin. Pilih teksnya.', zh: '无法复制，请手动选择文本。' })))
  const rows: [Text, string][] = [[{ en: 'Licence public key, for the setup window', ms: 'Kunci awam lesen, untuk tetingkap pemasangan', zh: '许可证公钥（用于安装窗口）' }, pub],
    [{ en: 'Licence key, for the Licence page on their server', ms: 'Kunci lesen, untuk halaman Lesen di pelayan mereka', zh: '许可证密钥（用于其服务器的许可证页面）' }, token]]
  return (
    <div className="mt-3 grid gap-3 rounded-ui border border-line p-3 text-sm">
      <p>{t({ en: 'These two go into LARIS Enterprise, not into this website. The licence key is shown only now.', ms: 'Kedua-duanya dimasukkan ke LARIS Enterprise, bukan laman web ini. Kunci lesen hanya ditunjukkan sekarang.', zh: '这两项需填入 LARIS Enterprise，而不是本网站。许可证密钥仅在此时显示。' })}{custom && <> <b>{t({ en: 'Their server must run LARIS Enterprise 2026.0.3 or newer: older versions refuse a custom licence.', ms: 'Pelayan mereka mesti menggunakan LARIS Enterprise 2026.0.3 atau lebih baharu: versi lama menolak lesen khas.', zh: '其服务器须运行 LARIS Enterprise 2026.0.3 或更新版本：旧版本会拒绝定制许可证。' })}</b></>}</p>
      {rows.map(([name, value]) => <div key={value}>
        <p className="font-semibold">{t(name)}</p>
        <code className="mt-1 block max-h-32 overflow-y-auto break-all rounded-ui bg-tint p-2">{value}</code>
        <button type="button" className="btn mt-2" onClick={() => copy(value)} aria-label={`${t({ en: 'Copy', ms: 'Salin', zh: '复制' })}: ${t(name)}`}>{t({ en: 'Copy', ms: 'Salin', zh: '复制' })}</button>
      </div>)}
    </div>
  )
}

function LicenceRow({ r, features, key_, ready, reload }: { r: Row; features: string[]; key_: Key | null; ready: boolean; reload: () => void }) {
  useLang()
  const [open, setOpen] = useState<'change' | 'revoke' | 'standing'>()
  const [level, setLevel] = useState<Level>(r.standing?.level ?? 'warning'), [urgent, setUrgent] = useState(false)
  const [plan, setPlan] = useState<keyof typeof PAID>(r.plan && r.plan in PAID ? r.plan as keyof typeof PAID : 'starter')
  const [seats, setSeats] = useState(String(r.seats ?? PAID[plan][1]))
  const [days, setDays] = useState('365')
  const [forever, setForever] = useState(!!r.plan && !r.expires_at)
  const [form, setForm] = useState(() => formOf(r.custom))
  const [reason, setReason] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [keys, setKeys] = useState<{ pub: string; token: string; custom: boolean }>()
  const toast = useToast()
  const url = `/license/admin/licences/${r.id}`

  const run = async (f: () => Promise<string | void>) => {
    setBusy(true); setErr('')
    try { const said = await f(); if (said) toast(said); setOpen(undefined); reload() } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  const change = () => {
    const n = Number(seats), d = Number(days)
    if (!key_ || !ready) return setErr(t({ en: 'Load the signing key that matches the server key in step 1 first.', ms: 'Muatkan kunci tandatangan yang sepadan dalam langkah 1 dahulu.', zh: '请先在第 1 步加载匹配的签名密钥。' }))
    if (!Number.isInteger(n) || n < Math.max(1, r.seats_used) || n > 1000) return setErr(t({ en: `Seats must be from ${Math.max(1, r.seats_used)} (accounts in use) to 1000.`, ms: `Tempat mesti dari ${Math.max(1, r.seats_used)} (akaun digunakan) hingga 1000.`, zh: `席位须在 ${Math.max(1, r.seats_used)}（在用账户数）到 1000 之间。` }))
    const custom = plan === 'custom' ? customOf(form) : undefined
    const own = plan === 'enterprise' || !!custom?.own_server
    if (custom === null) return setErr(t({ en: 'Give the licence a name, and use numbers of 0 or more for the limits.', ms: 'Berikan nama lesen, dan gunakan nombor 0 atau lebih untuk had.', zh: '请填写许可证名称，限额须为 0 或以上的数字。' }))
    if (!forever && (!Number.isInteger(d) || d < 1 || d > 1100)) return setErr(t({ en: 'Days valid must be from 1 to 1100.', ms: 'Hari sah laku mesti dari 1 hingga 1100.', zh: '有效天数须在 1 到 1100 之间。' }))
    void run(async () => {
      const q = await api<{ id: string; email: string; org: string }>('POST', `${url}/request`, { plan, seats: n })
      const token = await signToken(key_.pkcs8, buildPayload({ email: q.email, org: q.org.slice(0, 200), plan, seats: n, days: forever ? null : d, custom }))
      const out = await api<{ emailed: boolean }>('POST', '/license/admin/issue', { request_id: q.id, token })
      dispatchEvent(new Event('laris:perms'))  // it may be for the operator's own business: read the licence again
      setKeys(own ? { pub: key_.pub, token, custom: !!custom } : undefined)
      if (!out.emailed && own) return toast.warn(t({ en: 'Licence ready. The email did not go out: send them both keys below.', ms: 'Lesen sedia. E-mel tidak dihantar: hantar kedua-dua kunci di bawah.', zh: '许可证已生成。邮件未发出：请将下方两个密钥发给对方。' }))
      if (!out.emailed) return toast.warn(t({ en: 'Licence ready. The email did not go out; they can accept it on their Licence page.', ms: 'Lesen sedia. E-mel tidak dihantar; mereka boleh menerimanya di halaman Lesen.', zh: '许可证已生成。邮件未发出；对方可在许可证页面接受。' }))
      return t({ en: `Licence emailed to ${q.email}.`, ms: `Lesen dihantar ke ${q.email}.`, zh: `许可证已发送至 ${q.email}。` })
    })
  }
  const revoke = () => {
    if (!reason.trim()) return setErr(t({ en: 'Say why, for the activity log.', ms: 'Nyatakan sebab, untuk log aktiviti.', zh: '请填写原因（记入操作日志）。' }))
    void run(async () => { await api('POST', `${url}/revoke`, { reason: reason.trim() }); return t({ en: `Licence revoked for ${r.org}.`, ms: `Lesen ${r.org} ditarik balik.`, zh: `已撤销 ${r.org} 的许可证。` }) })
  }
  const stand = () => {
    if (reason.trim().length < 3) return setErr(t({ en: 'Write the reason: the owner reads it.', ms: 'Tulis sebabnya: pemilik akan membacanya.', zh: '请填写原因：负责人会看到。' }))
    void run(async () => {
      const x = await api<{ emailed: boolean }>('PUT', `${url}/standing`, { level, reason: reason.trim(), urgent })
      return x.emailed ? t({ en: `Saved. ${r.org} was told by email.`, ms: `Disimpan. ${r.org} dimaklumkan melalui e-mel.`, zh: `已保存，并已发邮件通知 ${r.org}。` }) : t({ en: 'Saved. No email went out; the owner sees it in LARIS.', ms: 'Disimpan. Tiada e-mel dihantar; pemilik melihatnya di LARIS.', zh: '已保存。未发送邮件；负责人会在 LARIS 中看到。' })
    })
  }
  const restore = () => void run(async () => { await api('POST', `${url}/restore`); return t({ en: `Licence restored for ${r.org}.`, ms: `Lesen ${r.org} dipulihkan.`, zh: `已恢复 ${r.org} 的许可证。` }) })
  const toggle = (what: 'change' | 'revoke' | 'standing') => { setErr(''); setReason(''); setOpen(open === what ? undefined : what) }

  return (
    <li className="card">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <h3 className="min-w-0 break-words font-semibold">{r.org}</h3>
        <span className="flex flex-wrap gap-1.5">{r.standing && <span className="badge badge-warn">{t(STEP[r.standing.level].name)}</span>}
          <span className={`badge ${r.status === 'active' || r.status === 'none' ? '' : 'badge-warn'}`}>{t(STATUS[r.status])}</span></span>
      </div>
      <p className="break-all text-sm text-muted">{r.email ?? t({ en: 'No verified email', ms: 'Tiada e-mel disahkan', zh: '无已验证邮箱' })}</p>
      <p className="mt-1 text-sm">
        {r.plan && <>{planName(r.plan, r.custom)} · {t(r.seats === null ? { en: `${r.seats_used} seats used, no limit`, ms: `${r.seats_used} tempat digunakan, tiada had`, zh: `已用 ${r.seats_used} 席位，不限` } : { en: `${r.seats_used} of ${r.seats} seats used`, ms: `${r.seats_used} daripada ${r.seats} tempat digunakan`, zh: `已用 ${r.seats_used}/${r.seats} 席位` })}
          {!r.expires_at && <> · {t({ en: 'no end date', ms: 'tiada tarikh tamat', zh: '永久有效' })}</>}
          {r.expires_at && <> · {t({ en: 'until', ms: 'hingga', zh: '有效期至' })} {new Date(r.expires_at).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' })}</>}</>}
      </p>
      {r.sent_plan && <p className="mt-1 text-sm">{r.sent_plan.own_server ? t({ en: `${r.sent_plan.name} key sent, for their own server.`, ms: `Kunci ${r.sent_plan.name} dihantar, untuk pelayan mereka sendiri.`, zh: `已发送 ${r.sent_plan.name} 密钥（用于其自己的服务器）。` })
        : t({ en: `${r.sent_plan.name} licence sent, not accepted yet.`, ms: `Lesen ${r.sent_plan.name} dihantar, belum diterima.`, zh: `已发送 ${r.sent_plan.name} 许可证，对方尚未接受。` })}</p>}
      {r.revoke_reason && <p className="mt-1 text-sm text-warn">{t({ en: 'Revoked:', ms: 'Ditarik balik:', zh: '撤销原因：' })} {r.revoke_reason}</p>}
      {r.standing && <p className="mt-1 break-words text-sm text-warn">{t(STEP[r.standing.level].name)}: {r.standing.reason}</p>}
      {!!r.unpaid_days && <p className="mt-1 text-sm">{t({ en: `Bill unpaid for ${r.unpaid_days} days.`, ms: `Bil belum dibayar selama ${r.unpaid_days} hari.`, zh: `账单已逾期 ${r.unpaid_days} 天。` })}</p>}
      {!!r.notices && <p className="mt-1 text-sm text-muted">{t({ en: `Notices so far: ${r.notices}`, ms: `Notis setakat ini: ${r.notices}`, zh: `累计通知：${r.notices}` })}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {r.email && <button type="button" className="btn" aria-expanded={open === 'change'} onClick={() => toggle('change')}>{r.plan ? t({ en: 'Change or renew', ms: 'Ubah atau baharui', zh: '变更或续期' }) : t({ en: 'Give a licence', ms: 'Beri lesen', zh: '发放许可证' })}</button>}
        {((r.status !== 'revoked' && r.status !== 'none') || r.sent_plan) && <button type="button" className="btn" aria-expanded={open === 'revoke'} onClick={() => toggle('revoke')}>{t({ en: 'Revoke', ms: 'Tarik balik', zh: '撤销' })}</button>}
        {r.sent_plan && !r.sent_plan.own_server && r.email === getAccount() && <a className="btn" href="#/licence">{t({ en: 'Accept it, this is your business', ms: 'Terima, ini perniagaan anda', zh: '接受（这是您的企业）' })}</a>}
        {r.revoke_reason && <button type="button" className="btn" aria-disabled={busy || undefined} onClick={() => !busy && restore()}>{t({ en: 'Restore', ms: 'Pulihkan', zh: '恢复' })}</button>}
        {r.email !== getAccount() && <button type="button" className="btn" aria-expanded={open === 'standing'} onClick={() => toggle('standing')}>{t({ en: 'Standing', ms: 'Kedudukan akaun', zh: '账户状态' })}</button>}
        {r.email && <a className="btn" href={`mailto:${r.email}?subject=${encodeURIComponent('Your LARIS licence')}`}>{t({ en: 'Email', ms: 'E-mel', zh: '发邮件' })}</a>}
      </div>
      {open === 'change' && <form className="mt-3 grid gap-3 sm:grid-cols-3" onSubmit={e => { e.preventDefault(); if (!busy) change() }}>
        <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Plan', ms: 'Pelan', zh: '套餐' })}
          <select className="input font-normal" value={plan} onChange={e => { const k = e.target.value as keyof typeof PAID; setPlan(k); setSeats(String(PAID[k][1])) }}>
            {Object.entries(PAID).map(([k, [name]]) => <option key={k} value={k}>{name}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Seats', ms: 'Tempat', zh: '席位' })}
          <input className="input font-normal" type="number" inputMode="numeric" min={1} max={1000} value={seats} onChange={e => setSeats(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Days valid', ms: 'Hari sah laku', zh: '有效天数' })}
          <input className="input font-normal" type="number" inputMode="numeric" min={1} max={1100} disabled={forever} value={forever ? '' : days} onChange={e => setDays(e.target.value)} />
        </label>
        <label className="flex min-h-11 items-center gap-2 text-sm sm:col-span-3"><input type="checkbox" className="size-4 shrink-0" checked={forever} onChange={e => setForever(e.target.checked)} />{t({ en: 'No end date (permanent)', ms: 'Tiada tarikh tamat (kekal)', zh: '永久有效（无到期日）' })}</label>
        {plan === 'custom' && <CustomFields f={form} set={setForm} features={features} />}
        <div className="sm:col-span-3"><button type="submit" className="btn btn-primary" aria-disabled={busy || !ready || undefined}>{t({ en: 'Sign and email', ms: 'Tandatangan dan e-mel', zh: '签名并发送' })}</button></div>
      </form>}
      {keys && <Keys {...keys} />}
      {open === 'revoke' && <form className="mt-3 grid gap-2" onSubmit={e => { e.preventDefault(); if (!busy) revoke() }}>
        <p className="text-sm text-muted">{t({ en: 'The business becomes read-only on this server. Refunds are made by hand, by bank transfer.', ms: 'Perniagaan menjadi baca sahaja pada pelayan ini. Bayaran balik dibuat secara manual, melalui pindahan bank.', zh: '该企业在此服务器上将变为只读。退款需人工通过银行转账处理。' })}</p>
        <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Reason', ms: 'Sebab', zh: '原因' })}
          <input className="input font-normal" maxLength={300} value={reason} onChange={e => setReason(e.target.value)} />
        </label>
        <div><button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{t({ en: `Revoke ${r.org}'s licence`, ms: `Tarik balik lesen ${r.org}`, zh: `撤销 ${r.org} 的许可证` })}</button></div>
      </form>}
      {open === 'standing' && <form className="mt-3 grid gap-3" onSubmit={e => { e.preventDefault(); if (!busy) stand() }}>
        <fieldset className="grid gap-1"><legend className="mb-1 text-sm font-semibold">{t({ en: 'Account standing', ms: 'Kedudukan akaun', zh: '账户状态' })}</legend>
          {(Object.keys(STEP) as Level[]).filter(k => k !== 'good' || r.standing).map(k => (
            <label key={k} className="flex min-h-11 items-start gap-2 py-1.5"><input type="radio" name={`st-${r.id}`} className="mt-1 size-4 shrink-0" checked={level === k} onChange={() => setLevel(k)} />
              <span><b>{t(STEP[k].name)}</b><span className="block text-sm text-muted">{t(STEP[k].what)}</span></span></label>
          ))}</fieldset>
        <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Reason, in words the owner will read', ms: 'Sebab, dalam kata-kata yang akan dibaca pemilik', zh: '原因（负责人会看到）' })}
          <textarea className="input min-h-20 py-2 font-normal" required minLength={3} maxLength={500} value={reason} onChange={e => setReason(e.target.value)} /></label>
        {(level === 'limited' || level === 'suspended') && <label className="flex min-h-11 items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5 size-4 shrink-0" checked={urgent} onChange={e => setUrgent(e.target.checked)} />
          {t({ en: 'Urgent: people are in danger or the law requires it. Otherwise our terms ask for a warning and 7 days first.', ms: 'Segera: orang dalam bahaya atau undang-undang menghendakinya. Jika tidak, terma kami memerlukan amaran dan 7 hari dahulu.', zh: '紧急：有人身危险或法律要求。否则按条款须先警告并给予 7 天。' })}</label>}
        <div><button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{t({ en: 'Save and tell the owner', ms: 'Simpan dan maklumkan pemilik', zh: '保存并通知负责人' })}</button></div>
      </form>}
      {err && <p role="alert" className="mt-2 text-sm text-warn">{err}</p>}
    </li>
  )
}

export function Licences({ key_, ready, features, changed }: { features: string[]; key_: Key | null; ready: boolean; changed: () => void }) {
  useLang()
  const s = useFetch<Row[]>('/license/admin/licences')
  const [q, setQ] = useState('')
  const [only, setOnly] = useState<'' | Row['status']>('')
  const rows = (s.data ?? []).filter(r => (!only || r.status === only) && `${r.org} ${r.email ?? ''}`.toLowerCase().includes(q.trim().toLowerCase()))
  return (
    <section aria-labelledby="iss-all" className="mt-6">
      <h2 id="iss-all" className="mb-1 text-lg font-semibold">{t({ en: 'Step 3. All licences', ms: 'Langkah 3. Semua lesen', zh: '第 3 步：全部许可证' })}</h2>
      <p className="mb-3 text-sm text-muted">{t({ en: 'Every business on this server. Upgrade, renew, revoke or email them.', ms: 'Setiap perniagaan pada pelayan ini. Naik taraf, baharui, tarik balik atau e-mel mereka.', zh: '此服务器上的所有企业。可升级、续期、撤销或发邮件。' })}</p>
      <div className="mb-3 flex flex-wrap gap-2">
        <input className="input min-w-0 flex-1" type="search" value={q} onChange={e => setQ(e.target.value)} aria-label={t({ en: 'Search by business or email', ms: 'Cari perniagaan atau e-mel', zh: '按企业或邮箱搜索' })} placeholder={t({ en: 'Search by business or email', ms: 'Cari perniagaan atau e-mel', zh: '按企业或邮箱搜索' })} />
        <select className="input w-auto" value={only} onChange={e => setOnly(e.target.value as typeof only)} aria-label={t({ en: 'Status', ms: 'Status', zh: '状态' })}>
          <option value="">{t({ en: 'All statuses', ms: 'Semua status', zh: '全部状态' })}</option>
          {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}
        </select>
      </div>
      <Async s={s} empty={rows.length === 0} emptyText={t({ en: 'Nothing matches.', ms: 'Tiada padanan.', zh: '没有匹配项。' })}>
        <ul className="grid gap-3">{rows.map(r => <LicenceRow key={r.id} r={r} features={features} key_={key_} ready={ready} reload={() => { s.reload(); changed() }} />)}</ul>
      </Async>
    </section>
  )
}
