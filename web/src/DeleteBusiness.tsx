import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// An owner deletes the business (src/api/closing.py): password, then a second code, then a 7-day wait.
const S = {
  h: { en: 'Delete this business', ms: 'Padam perniagaan ini', zh: '删除此商户', ta: 'இந்த வணிகத்தை நீக்கு' },
  hint: { en: 'Erases {0} and everything in it, for every user. It happens after {1} days and you can stop it until then. Download the records you need first.', ms: 'Memadam {0} dan semua di dalamnya, untuk setiap pengguna. Ia berlaku selepas {1} hari dan boleh dihentikan sebelum itu. Muat turun rekod yang anda perlukan dahulu.', zh: '删除 {0} 及其全部数据（影响所有用户）。{1} 天后执行，在此之前可以取消。请先下载需要保留的记录。', ta: '{0} மற்றும் அதிலுள்ள அனைத்தும் எல்லா பயனர்களுக்கும் அழிக்கப்படும். {1} நாட்களுக்குப் பிறகு நடக்கும்; அதுவரை நிறுத்தலாம். தேவையான பதிவுகளை முதலில் பதிவிறக்கவும்.' },
  pw: { en: 'Your password', ms: 'Kata laluan anda', zh: '您的密码', ta: 'உங்கள் கடவுச்சொல்' },
  app: { en: 'Code from your authenticator app', ms: 'Kod daripada aplikasi pengesah', zh: '验证器应用中的验证码', ta: 'அங்கீகரிப்பு செயலியின் குறியீடு' },
  mail: { en: 'Code we e-mailed you', ms: 'Kod yang kami e-melkan', zh: '邮件中的验证码', ta: 'மின்னஞ்சலில் அனுப்பிய குறியீடு' },
  next: { en: 'Continue', ms: 'Teruskan', zh: '继续', ta: 'தொடரவும்' },
  go: { en: 'Delete my business', ms: 'Padam perniagaan saya', zh: '删除我的商户', ta: 'என் வணிகத்தை நீக்கு' },
  due: { en: '{0} will be deleted on {1}.', ms: '{0} akan dipadam pada {1}.', zh: '{0} 将于 {1} 删除。', ta: '{0} {1} அன்று நீக்கப்படும்.' },
  keep: { en: 'Keep my business', ms: 'Kekalkan perniagaan saya', zh: '保留我的商户', ta: 'என் வணிகத்தை வைத்திரு' },
} satisfies Record<string, Text>

type State = { name: string; delete_after: string | null; method: 'app' | 'email'; wait_days: number }

export function DeleteBusiness() {
  useLang()
  const s = useFetch<State>('/me/business/deletion')
  const toast = useToast()
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [asked, setAsked] = useState(false)
  if (MOCK) return null
  const go = (p: Promise<unknown>) => p.catch(e => toast.error(msg(e)))
  const done = () => { setPassword(''); setCode(''); setAsked(false); s.reload() }
  const submit = () => asked
    ? go(api('POST', '/me/business/deletion', { password, code }).then(done))
    : go(api('POST', '/me/business/deletion/code', { password }).then(() => setAsked(true)))
  return (
    <section className="mt-8 grid max-w-xl gap-3 border-t border-soft pt-6" aria-labelledby="delbiz">
      <h2 id="delbiz" className="text-base font-semibold">{t(S.h)}</h2>
      <Async s={s} empty={false}>{s.data && (s.data.delete_after
        ? <>
            <p role="alert" className="text-sm text-warn">{t(S.due).replace('{0}', s.data.name).replace('{1}', new Date(s.data.delete_after).toLocaleDateString(locale()))}</p>
            <button type="button" className="btn btn-primary justify-self-start" onClick={() => go(api('DELETE', '/me/business/deletion').then(done))}>{t(S.keep)}</button>
          </>
        : <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void submit() }}>
            <p className="text-sm text-muted">{t(S.hint).replace('{0}', s.data.name).replace('{1}', String(s.data.wait_days))}</p>
            <label className="grid gap-1 text-sm"><span>{t(S.pw)}</span><input className="input" type="password" required autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} /></label>
            {asked && <label className="grid gap-1 text-sm"><span>{t(s.data.method === 'app' ? S.app : S.mail)}</span><input className="input" required inputMode="numeric" autoComplete="one-time-code" value={code} onChange={e => setCode(e.target.value)} /></label>}
            <button type="submit" className="btn justify-self-start">{t(asked ? S.go : S.next)}</button>
          </form>)}
      </Async>
    </section>
  )
}
