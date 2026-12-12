import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Two-step sign-in for your own account (src/api/auth_routes.py).
const S = {
  h: { en: 'Two-step sign-in', ms: 'Log masuk dua langkah', zh: '两步验证', ta: 'இருபடி உள்நுழைவு' },
  hint: { en: 'Ask for a code from an authenticator app each time you sign in.', ms: 'Minta kod daripada aplikasi pengesah setiap kali log masuk.', zh: '每次登录时要求输入验证器应用中的验证码。', ta: 'ஒவ்வொரு உள்நுழைவிலும் authenticator செயலிக் குறியீடு கேட்கப்படும்.' },
  on: { en: 'On. Recovery codes left: {0}', ms: 'Aktif. Baki kod pemulihan: {0}', zh: '已开启。剩余恢复码：{0}', ta: 'இயக்கத்தில். மீதமுள்ள மீட்புக் குறியீடுகள்: {0}' },
  pw: { en: 'Your password', ms: 'Kata laluan anda', zh: '您的密码', ta: 'உங்கள் கடவுச்சொல்' }, code: { en: 'Code', ms: 'Kod', zh: '验证码', ta: 'குறியீடு' },
  start: { en: 'Set up', ms: 'Sediakan', zh: '设置', ta: 'அமை' }, enable: { en: 'Switch on', ms: 'Hidupkan', zh: '开启', ta: 'இயக்கு' }, off: { en: 'Switch off', ms: 'Matikan', zh: '关闭', ta: 'அணை' },
  scan: { en: 'Scan this with your authenticator app, or type the key, then enter the code it shows.', ms: 'Imbas dengan aplikasi pengesah, atau taip kuncinya, kemudian masukkan kod yang dipaparkan.', zh: '用验证器应用扫描，或手动输入密钥，然后填入它显示的验证码。', ta: 'authenticator செயலியில் ஸ்கேன் செய்யவும் அல்லது சாவியைத் தட்டச்சு செய்து, காட்டும் குறியீட்டை உள்ளிடவும்.' },
  keep: { en: 'Keep these recovery codes somewhere safe. Each works once if you lose your phone. They are shown only now.', ms: 'Simpan kod pemulihan ini di tempat selamat. Setiap satu boleh digunakan sekali jika telefon hilang. Dipaparkan sekarang sahaja.', zh: '请妥善保存这些恢复码。手机丢失时每个可使用一次。只在此时显示。', ta: 'இந்த மீட்புக் குறியீடுகளைப் பாதுகாப்பாக வைக்கவும். ஒவ்வொன்றும் ஒருமுறை. இப்போது மட்டுமே காட்டப்படும்.' },
} satisfies Record<string, Text>

export function TwoFactor() {
  useLang()
  const s = useFetch<{ enabled: boolean; recovery_left: number }>('/me/2fa')
  const toast = useToast()
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [setup, setSetup] = useState<{ secret: string; svg: string }>()
  const [codes, setCodes] = useState<string[]>()
  if (MOCK) return null
  const go = (p: Promise<unknown>) => p.catch(e => toast.error(msg(e)))
  const input = (label: Text, value: string, set: (v: string) => void, type = 'text') => (
    <label className="grid gap-1 text-sm"><span>{t(label)}</span><input className="input" type={type} required value={value} autoComplete={type === 'password' ? 'current-password' : 'one-time-code'} onChange={e => set(e.target.value)} /></label>)
  const submit = () => {
    if (s.data?.enabled) return go(api('POST', '/me/2fa/disable', { password, code }).then(() => { setPassword(''); setCode(''); setCodes(undefined); s.reload() }))
    if (setup) return go(api<{ recovery_codes: string[] }>('POST', '/me/2fa/enable', { code }).then(r => { setCodes(r.recovery_codes); setSetup(undefined); setCode(''); s.reload() }))
    return go(api<{ secret: string; svg: string }>('POST', '/me/2fa/setup', { password }).then(r => { setSetup(r); setPassword('') }))
  }
  return (
    <section className="mt-8 grid max-w-xl gap-3 border-t border-soft pt-6" aria-labelledby="tfa">
      <h2 id="tfa" className="text-base font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s} empty={false}>{s.data && <>
        {s.data.enabled && <p className="text-sm font-semibold">{t(S.on).replace('{0}', String(s.data.recovery_left))}</p>}
        {codes && <div className="card"><p className="text-sm">{t(S.keep)}</p><ul className="mt-2 grid grid-cols-2 gap-1 font-mono text-sm">{codes.map(c => <li key={c}>{c}</li>)}</ul></div>}
        {setup && <div className="grid gap-2 text-sm"><p>{t(S.scan)}</p><img className="size-60 bg-white p-2" alt="" src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(setup.svg)}`} /><code className="break-all">{setup.secret}</code></div>}
        <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void submit() }}>
          {!setup && input(S.pw, password, setPassword, 'password')}
          {(setup || s.data.enabled) && input(S.code, code, setCode)}
          <button type="submit" className="btn">{t(s.data.enabled ? S.off : setup ? S.enable : S.start)}</button>
        </form>
      </>}</Async>
    </section>
  )
}
