import { useState } from 'react'
import { ApiError, api, logout } from './api'
import { deviceLabel } from './Team'
import { useProof } from './TwoFactor'
import { useToast } from './Toast'
import { PageHeader, msg, useFetch } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// #/connect?key=<fingerprint of the phone's key>: opened by LARIS Mobile for Android so a person can sign in there with everything the website offers
// (src/api/app_auth.py). The code goes only to the app on this same phone, by its package name, and only that phone's key can use it.
const S = {
  h: { en: 'Connect this phone', ms: 'Sambungkan telefon ini', zh: '连接此手机', ta: 'இந்தத் தொலைபேசியை இணைக்கவும்' },
  what: { en: 'LARIS Mobile for Android on this phone will be able to sign in as {0}, at {1}, with your fingerprint or screen lock, and to approve sign-ins on other devices.', ms: 'LARIS untuk Android pada telefon ini boleh log masuk sebagai {0}, di {1}, dengan cap jari atau kunci skrin anda, dan meluluskan log masuk pada peranti lain.', zh: '此手机上的 LARIS 安卓应用将可以用您的指纹或屏幕锁以 {0}（{1}）的身份登录，并批准其他设备上的登录。', ta: 'இந்தத் தொலைபேசியில் உள்ள Android க்கான LARIS, உங்கள் கைரேகை அல்லது திரைப் பூட்டைக் கொண்டு {1} இல் {0} ஆக உள்நுழையவும், பிற சாதனங்களின் உள்நுழைவுகளை அனுமதிக்கவும் முடியும்.' },
  only: { en: 'Continue only if you just pressed Sign in in the LARIS app on this phone.', ms: 'Teruskan hanya jika anda baru menekan Log masuk dalam aplikasi LARIS pada telefon ini.', zh: '只有当您刚刚在此手机的 LARIS 应用中点击了登录，才继续。', ta: 'இந்தத் தொலைபேசியின் LARIS செயலியில் நீங்கள் இப்போது உள்நுழை என்பதை அழுத்தியிருந்தால் மட்டும் தொடரவும்.' },
  go: { en: 'Connect this phone', ms: 'Sambungkan telefon ini', zh: '连接此手机', ta: 'இந்தத் தொலைபேசியை இணை' },
  done: { en: 'Connected. Going back to the app.', ms: 'Disambungkan. Kembali ke aplikasi.', zh: '已连接，正在返回应用。', ta: 'இணைக்கப்பட்டது. செயலிக்குத் திரும்புகிறது.' },
  back: { en: 'Open the LARIS app', ms: 'Buka aplikasi LARIS', zh: '打开 LARIS 应用', ta: 'LARIS செயலியைத் திற' },
  soon: { en: 'If the app did not open, press the button. It works for two minutes.', ms: 'Jika aplikasi tidak terbuka, tekan butang ini. Ia berfungsi selama dua minit.', zh: '如果应用没有打开，请点击按钮。两分钟内有效。', ta: 'செயலி திறக்கவில்லை என்றால் பொத்தானை அழுத்தவும். இது இரண்டு நிமிடங்கள் செயல்படும்.' },
  ask: { en: 'Your sign-ins do not ask this phone yet. To have it approve them, open Account, Approve sign-ins on your phone, and press Switch on.', ms: 'Log masuk anda belum meminta kelulusan telefon ini. Untuk itu, buka Akaun, Luluskan log masuk pada telefon anda, dan tekan Hidupkan.', zh: '您的登录目前还不会询问此手机。如需由它批准，请打开“账户”，在“在手机上批准登录”中点击“开启”。', ta: 'உங்கள் உள்நுழைவுகள் இன்னும் இந்தத் தொலைபேசியைக் கேட்பதில்லை. அதற்கு, கணக்கு பக்கத்தில் தொலைபேசி அனுமதிப் பகுதியில் இயக்கு என்பதை அழுத்தவும்.' },
  other: { en: 'Use another account', ms: 'Guna akaun lain', zh: '使用其他账户', ta: 'வேறு கணக்கைப் பயன்படுத்து' },
  account: { en: 'Open Account', ms: 'Buka Akaun', zh: '打开账户', ta: 'கணக்கைத் திற' },
  start: { en: 'This page is opened by the LARIS app. On your Android phone, open LARIS and press Sign in.', ms: 'Halaman ini dibuka oleh aplikasi LARIS. Pada telefon Android anda, buka LARIS dan tekan Log masuk.', zh: '此页面由 LARIS 应用打开。请在安卓手机上打开 LARIS 并点击登录。', ta: 'இந்தப் பக்கத்தை LARIS செயலி திறக்கிறது. உங்கள் Android தொலைபேசியில் LARIS ஐத் திறந்து உள்நுழை என்பதை அழுத்தவும்.' },
  get: { en: 'Get the Android app', ms: 'Dapatkan aplikasi Android', zh: '获取安卓应用', ta: 'Android செயலியைப் பெறுக' },
} satisfies Record<string, Text>

export function Connect({ name, org }: { name: string; org: string }) {
  useLang()
  const toast = useToast()
  const proof = useProof(toast)
  const [link, setLink] = useState('')
  const asked = useFetch<{ enabled: boolean }>('/me/app').data?.enabled !== false  // unknown: say nothing
  const [older, setOlder] = useState(false)  // signed in more than five minutes ago: the password is asked for
  const key = /[?&]key=([0-9a-f]{64})(&|$)/.exec(location.hash)?.[1]
  if (!key || !/Android|iPhone/.test(navigator.userAgent)) return (
    <section className="card grid max-w-xl gap-3"><PageHeader title={t(S.h)} /><p>{t(S.start)}</p><p><a className="btn" href="/download/android">{t(S.get)}</a></p></section>)
  if (link) return (
    <section className="card grid max-w-xl gap-3"><PageHeader title={t(S.h)} /><p role="status">{t(S.done)}</p><p><a className="btn btn-primary" href={link}>{t(S.back)}</a></p><p className="text-sm text-muted">{t(S.soon)}</p>
      {!asked && <p className="text-sm">{t(S.ask)} <a className="link" href="#/account">{t(S.account)}</a></p>}</section>)
  return (
    <section className="card grid max-w-xl gap-3">
      <PageHeader title={t(S.h)} />
      <p>{t(S.what).replace('{0}', name).replace('{1}', org)}</p>
      <p className="text-sm text-muted">{deviceLabel(navigator.userAgent)} · {location.host}</p>
      <p className="font-semibold">{t(S.only)}</p>
      <form className="grid gap-3" onSubmit={e => { e.preventDefault(); const done = (r: { code: string }) => {
        const to = /iPhone/.test(navigator.userAgent) ? `my.laris.app://connected?code=${r.code}` : `intent://connected?code=${r.code}#Intent;scheme=my.laris.app;package=my.laris.app;end`  // the code is only good for the phone that asked
        setLink(to); location.href = to
      }
        if (older) void proof.run('/me/app/connect', done, { key })
        else api<{ code: string }>('POST', '/me/app/connect', { key }).then(done, er => { if (er instanceof ApiError && er.code === 'password_needed') setOlder(true); else toast.error(msg(er)) })
      }}>
        {older && proof.fields}
        <button type="submit" className="btn btn-primary" disabled={older && !proof.ready}>{t(S.go)}</button>
        <button type="button" className="btn" onClick={() => void logout()}>{t(S.other)}</button>
      </form>
    </section>)
}
