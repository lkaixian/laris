import { useEffect, useState } from 'react'
import { t, useLang } from './i18n'
import { Icon } from './icons'

// Full page when the app cannot get through to LARIS and has nothing to show yet (api.ts raises 'laris:reach'). It tries again by itself:
// after 5 s, 15 s, then every 30 s, and the button tries now. The page disappears when a request gets through (App no longer renders it).
const S = {
  h: { en: 'Cannot reach LARIS', ms: 'Tidak dapat sambung ke LARIS', zh: '无法连接到 LARIS', ta: 'LARIS ஐ அடைய முடியவில்லை' },
  what: { en: 'This computer got no answer from the server. Check your internet connection. If other websites work, the LARIS server may be off or restarting: that usually takes a minute or two.',
    ms: 'Komputer ini tidak mendapat jawapan daripada pelayan. Semak sambungan internet anda. Jika laman lain berfungsi, pelayan LARIS mungkin dimatikan atau sedang dimulakan semula: ini biasanya mengambil seminit dua.',
    zh: '这台电脑没有收到服务器的回应。请检查网络连接。如果其他网站可以打开，可能是 LARIS 服务器已关闭或正在重启，通常需要一两分钟。',
    ta: 'இந்தக் கணினிக்கு சேவையகத்திடமிருந்து பதில் கிடைக்கவில்லை. உங்கள் இணைய இணைப்பைச் சரிபார்க்கவும். மற்ற இணையதளங்கள் வேலை செய்தால், LARIS சேவையகம் அணைந்திருக்கலாம் அல்லது மறுதொடக்கம் ஆகலாம்: இது பொதுவாக ஒன்றிரண்டு நிமிடங்கள் ஆகும்.' },
  safe: { en: 'Nothing you saved is lost. This page tries again by itself.', ms: 'Tiada apa yang anda simpan hilang. Halaman ini mencuba semula sendiri.', zh: '您保存的内容不会丢失。此页面会自动重试。', ta: 'நீங்கள் சேமித்தது எதுவும் இழக்கப்படவில்லை. இந்தப் பக்கம் தானாகவே மீண்டும் முயலும்.' },
  next: { en: 'Trying again in', ms: 'Mencuba semula dalam', zh: '下次重试：', ta: 'மீண்டும் முயல்வது:' },
  sec: { en: 's', ms: 's', zh: ' 秒', ta: ' வி' },
  trying: { en: 'Trying now…', ms: 'Mencuba sekarang…', zh: '正在重试…', ta: 'இப்போது முயல்கிறது…' },
  now: { en: 'Try again now', ms: 'Cuba lagi sekarang', zh: '立即重试', ta: 'இப்போது மீண்டும் முயல்' },
  status: { en: 'Public status page', ms: 'Halaman status awam', zh: '公开状态页', ta: 'பொது நிலைப் பக்கம்' },
}
const WAITS = [5, 15, 30]

export function ServerDown({ onRetry }: { onRetry: () => void }) {
  useLang()
  const [attempt, setAttempt] = useState(0)
  const [left, setLeft] = useState(WAITS[0])
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    setLeft(WAITS[Math.min(attempt, WAITS.length - 1)])
    const id = setInterval(() => setLeft(n => n - 1), 1000)
    return () => clearInterval(id)
  }, [attempt])
  const go = () => {
    setBusy(true); onRetry(); setTimeout(() => setBusy(false), 1500)
    setAttempt(a => a + 1)
  }
  useEffect(() => { if (left <= 0) go() }, [left])  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <main className="grid min-h-dvh place-content-center p-6"><div className="card mx-auto grid max-w-lg gap-4 p-8 text-center">
      <Icon name="warn" className="mx-auto size-10 text-warn" />
      <h1 role="alert" className="text-2xl font-semibold">{t(S.h)}</h1>
      <p>{t(S.what)}</p>
      <p className="text-muted">{t(S.safe)}</p>
      <p className="tabular-nums text-muted" aria-hidden={busy}>{busy ? t(S.trying) : `${t(S.next)} ${Math.max(left, 0)}${t(S.sec)}`}</p>
      <div className="flex flex-wrap justify-center gap-3">
        <button type="button" className="btn btn-primary" disabled={busy} onClick={go}>{t(S.now)}</button>
        <a className="btn" href="/status">{t(S.status)}</a>
      </div>
    </div></main>
  )
}
