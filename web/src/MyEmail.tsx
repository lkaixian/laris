import { useState } from 'react'
import { api, newAccount } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// One's own sign-in email (src/api/account.py): a code to the new address first, then it changes and the licence goes along.
const S = {
  h: { en: 'Your email', ms: 'E-mel anda', zh: '您的邮箱', ta: 'உங்கள் மின்னஞ்சல்' },
  now: { en: 'You sign in with {0}.', ms: 'Anda log masuk dengan {0}.', zh: '您使用 {0} 登录。', ta: 'நீங்கள் {0} மூலம் உள்நுழைகிறீர்கள்.' },
  none: { en: 'Your account has no email yet. Add one to reset your password by yourself and to get codes.', ms: 'Akaun anda belum ada e-mel. Tambah satu untuk menetapkan semula kata laluan sendiri dan menerima kod.', zh: '您的账户还没有邮箱。添加后可自行重设密码并接收验证码。', ta: 'உங்கள் கணக்கில் இன்னும் மின்னஞ்சல் இல்லை. கடவுச்சொல்லை நீங்களே மீட்டமைக்கவும் குறியீடுகளைப் பெறவும் ஒன்றைச் சேர்க்கவும்.' },
  hint: { en: 'If you own the business, its licence moves to the new address too. The contact email on your documents stays as it is, under Settings.', ms: 'Jika anda pemilik perniagaan, lesennya turut berpindah ke alamat baharu. E-mel hubungan pada dokumen anda kekal, di bawah Tetapan.', zh: '如果您是企业所有者，许可证也会转到新地址。单据上的联系邮箱保持不变，可在“设置”中修改。', ta: 'நீங்கள் வணிகத்தின் உரிமையாளர் என்றால், அதன் உரிமமும் புதிய முகவரிக்கு மாறும். உங்கள் ஆவணங்களில் உள்ள தொடர்பு மின்னஞ்சல் அப்படியே இருக்கும்; அமைப்புகளில் மாற்றலாம்.' },
  change: { en: 'Change email', ms: 'Tukar e-mel', zh: '更改邮箱', ta: 'மின்னஞ்சலை மாற்று' }, add: { en: 'Add an email', ms: 'Tambah e-mel', zh: '添加邮箱', ta: 'மின்னஞ்சலைச் சேர்' },
  fresh: { en: 'New email', ms: 'E-mel baharu', zh: '新邮箱', ta: 'புதிய மின்னஞ்சல்' }, pw: { en: 'Your password', ms: 'Kata laluan anda', zh: '您的密码', ta: 'உங்கள் கடவுச்சொல்' },
  send: { en: 'Send a code to it', ms: 'Hantar kod kepadanya', zh: '向该邮箱发送验证码', ta: 'அதற்குக் குறியீட்டை அனுப்பு' },
  sent: { en: 'We sent a code to {0}. Enter it to finish. Until then nothing changes.', ms: 'Kami menghantar kod ke {0}. Masukkan untuk selesai. Sebelum itu tiada apa-apa berubah.', zh: '已向 {0} 发送验证码。输入后才会完成更改。', ta: '{0} முகவரிக்குக் குறியீடு அனுப்பப்பட்டது. முடிக்க அதை உள்ளிடவும். அதுவரை எதுவும் மாறாது.' },
  code: { en: '6-digit code', ms: 'Kod 6 digit', zh: '6 位验证码', ta: '6 இலக்கக் குறியீடு' },
  done: { en: 'Email changed. Sign in with {0} from now on.', ms: 'E-mel ditukar. Log masuk dengan {0} mulai sekarang.', zh: '邮箱已更改。以后请使用 {0} 登录。', ta: 'மின்னஞ்சல் மாற்றப்பட்டது. இனி {0} மூலம் உள்நுழையவும்.' },
  lic: { en: 'Your licence moved with it.', ms: 'Lesen anda turut berpindah.', zh: '您的许可证也已一并转移。', ta: 'உங்கள் உரிமமும் உடன் மாறியது.' },
  cancel: { en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து' }, busy: { en: 'Working...', ms: 'Sedang diproses...', zh: '处理中...', ta: 'செயல்படுகிறது...' },
} satisfies Record<string, Text>

export function MyEmail({ onChange }: { onChange: () => void }) {
  useLang()
  const s = useFetch<{ email?: string | null; email_usable?: boolean }>('/me/2fa')
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [mail, setMail] = useState(''), [pw, setPw] = useState(''), [code, setCode] = useState('')
  const [to, setTo] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const has = !!s.data?.email_usable
  const shut = () => { setOpen(false); setTo(''); setMail(''); setPw(''); setCode(''); setErr('') }
  const go = async () => {
    if (busy) return
    setBusy(true); setErr('')
    try {
      if (!to) { const r = await api<{ to: string }>('POST', '/me/email', { email: mail.trim(), password: pw }); setPw(''); setTo(r.to) } else {
        const r = await api<{ email: string; licence: boolean }>('POST', '/me/email/confirm', { email: to, code: code.trim() })
        newAccount(r.email)
        toast(t(S.done).replace('{0}', r.email) + (r.licence ? ' ' + t(S.lic) : ''))
        shut(); s.reload(); onChange()
      }
    } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  return (
    <section className="card mt-4 grid max-w-xl gap-3" aria-labelledby="mymail">
      <h2 id="mymail" className="text-base font-semibold">{t(S.h)}</h2>
      {s.data && <p className="text-sm">{has ? t(S.now).replace('{0}', s.data.email ?? '') : t(S.none)}</p>}
      <p className="text-sm text-muted">{t(S.hint)}</p>
      {!open ? <div><button type="button" className="btn" onClick={() => setOpen(true)}>{t(has ? S.change : S.add)}</button></div> :
        <form className="grid max-w-sm gap-3" onSubmit={e => { e.preventDefault(); void go() }}>
          {!to ? <>
            <label className="grid gap-1 text-sm font-semibold">{t(S.fresh)}<input autoFocus className="input font-normal" type="email" required maxLength={254} autoComplete="email" value={mail} onChange={e => setMail(e.target.value)} /></label>
            <label className="grid gap-1 text-sm font-semibold">{t(S.pw)}<input className="input font-normal" type="password" required autoComplete="current-password" value={pw} onChange={e => setPw(e.target.value)} /></label>
          </> : <>
            <p role="status" className="text-sm">{t(S.sent).replace('{0}', to)}</p>
            <label className="grid gap-1 text-sm font-semibold">{t(S.code)}<input autoFocus className="input font-normal" required inputMode="numeric" pattern="\s*\d{6}\s*" maxLength={8} autoComplete="one-time-code" value={code} onChange={e => setCode(e.target.value)} /></label>
          </>}
          {err && <p role="alert" className="text-sm text-warn">{err}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{busy ? t(S.busy) : t(to ? S.change : S.send)}</button>
            <button type="button" className="btn" onClick={shut}>{t(S.cancel)}</button>
          </div>
        </form>}
    </section>)
}
