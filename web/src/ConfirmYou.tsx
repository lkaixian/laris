import { useEffect, useRef, useState } from 'react'
import { ApiError, api } from './api'
import type { ConfirmAsk } from './api'
import { msg } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// "Confirm it's you", over the page whose change is waiting (src/api/account.py). api.ts opens it when the server answers confirm_needed and sends the same change
// again after it. A full-screen <dialog>, so the form underneath keeps what was typed.
const S = {
  h: { en: 'Confirm it\'s you', ms: 'Sahkan ini anda', zh: '确认是您本人', ta: 'இது நீங்கள்தான் என்பதை உறுதிப்படுத்தவும்' },
  p: { en: 'You are changing important details, so LARIS asks for a second proof. It then counts for 10 minutes on this device.', ms: 'Anda sedang menukar butiran penting, jadi LARIS meminta bukti kedua. Selepas itu ia sah selama 10 minit pada peranti ini.', zh: '您正在更改重要资料，因此 LARIS 需要再次验证。验证后在此设备上 10 分钟内有效。', ta: 'நீங்கள் முக்கிய விவரங்களை மாற்றுகிறீர்கள், எனவே LARIS இரண்டாவது சான்றைக் கேட்கிறது. பின்னர் அது இந்தச் சாதனத்தில் 10 நிமிடங்களுக்குச் செல்லும்.' },
  app: { en: 'Ask my phone', ms: 'Tanya telefon saya', zh: '在手机上批准', ta: 'என் தொலைபேசியைக் கேள்' },
  appHint: { en: 'Approve it in the LARIS app.', ms: 'Luluskan dalam aplikasi LARIS.', zh: '在 LARIS 应用中批准。', ta: 'LARIS செயலியில் அனுமதிக்கவும்.' },
  type: { en: 'Open the LARIS app and type this number:', ms: 'Buka aplikasi LARIS dan taip nombor ini:', zh: '打开 LARIS 应用，输入这个数字：', ta: 'LARIS செயலியைத் திறந்து இந்த எண்ணை உள்ளிடவும்:' },
  wait: { en: 'Waiting for your phone. This page goes on by itself.', ms: 'Menunggu telefon anda. Halaman ini akan diteruskan sendiri.', zh: '正在等待您的手机，此页面会自动继续。', ta: 'உங்கள் தொலைபேசிக்காகக் காத்திருக்கிறது. இந்தப் பக்கம் தானாகத் தொடரும்.' },
  email: { en: 'E-mail me a code', ms: 'E-melkan kod kepada saya', zh: '给我发送验证码', ta: 'குறியீட்டை மின்னஞ்சலில் அனுப்பு' },
  emailHint: { en: 'To {0}.', ms: 'Ke {0}.', zh: '发送到 {0}。', ta: '{0} முகவரிக்கு.' },
  sent: { en: 'We sent a code to {0}. It works for 10 minutes.', ms: 'Kami menghantar kod ke {0}. Ia sah selama 10 minit.', zh: '已向 {0} 发送验证码，10 分钟内有效。', ta: '{0} முகவரிக்குக் குறியீடு அனுப்பப்பட்டது. அது 10 நிமிடங்களுக்குச் செல்லும்.' },
  code: { en: 'Code', ms: 'Kod', zh: '验证码', ta: 'குறியீடு' },
  totp: { en: 'Code from your authenticator app', ms: 'Kod daripada aplikasi pengesah anda', zh: '验证器应用中的验证码', ta: 'உங்கள் Authenticator செயலியின் குறியீடு' },
  rec: { en: 'Recovery code', ms: 'Kod pemulihan', zh: '恢复码', ta: 'மீட்புக் குறியீடு' },
  useRec: { en: 'Use a recovery code', ms: 'Guna kod pemulihan', zh: '使用恢复码', ta: 'மீட்புக் குறியீட்டைப் பயன்படுத்து' },
  pw: { en: 'Your password', ms: 'Kata laluan anda', zh: '您的密码', ta: 'உங்கள் கடவுச்சொல்' },
  pwHint: { en: 'Your account has no email and no two-step sign-in yet. Add one under Account to protect it better.', ms: 'Akaun anda belum ada e-mel atau log masuk dua langkah. Tambah di bawah Akaun untuk perlindungan lebih baik.', zh: '您的账户还没有邮箱，也未开启两步登录。请在“账户”中添加，以更好地保护账户。', ta: 'உங்கள் கணக்கில் இன்னும் மின்னஞ்சலோ இருபடி உள்நுழைவோ இல்லை. சிறந்த பாதுகாப்பிற்கு கணக்கு பகுதியில் சேர்க்கவும்.' },
  go: { en: 'Confirm and save', ms: 'Sahkan dan simpan', zh: '确认并保存', ta: 'உறுதிப்படுத்திச் சேமி' },
  back: { en: 'Go back without saving', ms: 'Kembali tanpa menyimpan', zh: '返回，不保存', ta: 'சேமிக்காமல் திரும்பு' },
  busy: { en: 'Checking...', ms: 'Menyemak...', zh: '验证中...', ta: 'சரிபார்க்கிறது...' },
} satisfies Record<string, Text>

type Stage = 'pick' | 'totp' | 'email' | 'phone' | 'recovery' | 'password'

export function ConfirmYou() {
  const [ask, setAsk] = useState<ConfirmAsk>()
  useEffect(() => {
    const h = (e: Event) => { e.preventDefault(); setAsk((e as CustomEvent<ConfirmAsk>).detail) }  // preventDefault: somebody is there to ask
    addEventListener('laris:confirm', h); return () => removeEventListener('laris:confirm', h)
  }, [])
  return ask ? <Panel ask={ask} end={ok => { setAsk(undefined); ask.done(ok) }} /> : null
}

function Panel({ ask, end }: { ask: ConfirmAsk; end: (ok: boolean) => void }) {
  useLang()
  const ways = ask.methods
  const box = useRef<HTMLDialogElement>(null)
  const [stage, setStage] = useState<Stage>(ways[0] === 'password' ? 'password' : ways.length === 1 && ways[0] === 'totp' ? 'totp' : 'pick')
  const [phone, setPhone] = useState<{ challenge: string; number: number }>()
  const [to, setTo] = useState(ask.to ?? '')
  const [val, setVal] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    box.current?.showModal()
    const out = () => end(false)  // signed out meanwhile: nothing is left to confirm
    addEventListener('laris:signedout', out); return () => removeEventListener('laris:signedout', out)
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {  // ask every two seconds whether the phone has answered
    if (!phone) return
    let stop = false
    const timer = setInterval(async () => {
      try { if ((await api<{ status: string }>('POST', '/me/confirm/approval', { challenge: phone.challenge })).status === 'approved' && !stop) { stop = true; end(true) } }
      catch (e) { if (!stop && !(e instanceof ApiError && e.status === 0)) { stop = true; setPhone(undefined); setStage('pick'); setErr(msg(e)) } }
    }, 2000)
    return () => { stop = true; clearInterval(timer) }
  }, [phone])  // eslint-disable-line react-hooks/exhaustive-deps

  const go = async (fn: () => Promise<void>) => {
    if (busy) return
    setBusy(true); setErr('')
    try { await fn() } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  const open = (s: Stage) => { setPhone(undefined); setVal(''); setErr(''); setStage(s) }
  const start = (way: 'app' | 'email') => go(async () => {
    const r = await api<{ challenge: string; number: number; to: string }>('POST', '/me/confirm/start', { way })
    open(way === 'app' ? 'phone' : 'email')
    if (way === 'app') setPhone(r); else setTo(r.to)
  })
  const send = () => go(async () => { await api('POST', '/me/confirm', stage === 'password' ? { password: val } : { code: val.trim() }); end(true) })

  const choice = (label: string, hint: string, on: () => void) =>
    <button type="button" className="card grid w-full gap-1 text-left text-ink" aria-disabled={busy || undefined} onClick={on}><span className="font-semibold">{label}</span>{hint && <span className="text-sm text-ink-2">{hint}</span>}</button>
  const pick = (w: string) => w === 'app' ? choice(t(S.app), t(S.appHint), () => void start('app')) : w === 'email' ? choice(t(S.email), t(S.emailHint).replace('{0}', to), () => void start('email')) : choice(t(S.totp), '', () => open('totp'))
  return (
    <dialog ref={box} aria-labelledby="cy-h" onCancel={e => { e.preventDefault(); end(false) }} className="confirm-page m-0 h-dvh max-h-none w-screen max-w-none overflow-y-auto bg-surface p-4 text-ink">
      <div className="mx-auto grid max-w-md gap-4 py-[8vh]">
        <h1 id="cy-h" className="text-2xl font-semibold">{t(S.h)}</h1>
        <p className="text-base text-ink-2">{t(S.p)}</p>
        {err && <p role="alert" className="text-base font-semibold text-warn">{err}</p>}
        {stage === 'pick' && ways.map(w => <div key={w}>{pick(w)}</div>)}
        {stage === 'phone' && phone && <div role="status" aria-live="polite" className="grid gap-3">
          <p className="text-base">{t(S.type)}</p>
          <p className="text-5xl font-semibold tabular-nums">{phone.number}</p>
          <p className="text-sm text-ink-2">{t(S.wait)}</p>
        </div>}
        {stage !== 'pick' && stage !== 'phone' && <form className="grid gap-3" onSubmit={e => { e.preventDefault(); if (val.trim()) void send() }}>
          {stage === 'email' && <p role="status" className="text-base">{t(S.sent).replace('{0}', to)}</p>}
          {stage === 'password' && <p className="text-base text-ink-2">{t(S.pwHint)}</p>}
          <label className="grid gap-1 text-sm font-semibold">{t(stage === 'password' ? S.pw : stage === 'totp' ? S.totp : stage === 'recovery' ? S.rec : S.code)}
            <input key={stage} autoFocus required className="input font-normal" value={val} onChange={e => setVal(e.target.value)}
              {...(stage === 'password' ? { type: 'password', autoComplete: 'current-password' } : { autoComplete: 'one-time-code', maxLength: 20, autoCapitalize: 'none', spellCheck: false, inputMode: stage === 'recovery' ? 'text' : 'numeric' })} /></label>
          <div><button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{busy ? t(S.busy) : t(S.go)}</button></div>
        </form>}
        <div className="flex flex-wrap gap-2 border-t border-soft pt-4">
          {stage !== 'pick' && stage !== 'password' && ways.filter(w => w !== (stage === 'phone' ? 'app' : stage)).map(w =>
            <button key={w} type="button" className="btn" aria-disabled={busy || undefined} onClick={() => w === 'totp' ? open('totp') : void start(w as 'app' | 'email')}>{t(w === 'app' ? S.app : w === 'email' ? S.email : S.totp)}</button>)}
          {ask.recovery && stage !== 'recovery' && <button type="button" className="btn" onClick={() => open('recovery')}>{t(S.useRec)}</button>}
          <button type="button" className="btn" onClick={() => end(false)}>{t(S.back)}</button>
        </div>
      </div>
    </dialog>)
}
