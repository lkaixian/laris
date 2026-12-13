import { useEffect, useState } from 'react'
import { MOCK, api } from './api'
import { msg } from './ui'
import { t, useLang } from './i18n'
import { useToast } from './Toast'

const S = {
  h: { en: 'Alerts on this phone', ms: 'Makluman pada telefon ini', zh: '此手机上的提醒', ta: 'இந்த தொலைபேசியில் அறிவிப்புகள்' },
  hint: { en: 'Get a short alert for a new enquiry, an accepted quote or a payment. It never shows prices or customer numbers. Each phone or computer is turned on separately.', ms: 'Dapatkan makluman ringkas untuk pertanyaan baharu, sebut harga diterima atau bayaran. Ia tidak menunjukkan harga atau nombor pelanggan. Setiap telefon atau komputer dihidupkan berasingan.', zh: '新咨询、报价被接受或收到付款时，会收到简短提醒。提醒不显示价格或客户号码。每部手机或电脑需分别开启。', ta: 'புதிய விசாரணை, ஏற்கப்பட்ட விலைப்புள்ளி அல்லது கட்டணம் வந்தால் சுருக்கமான அறிவிப்பு வரும். விலை அல்லது வாடிக்கையாளர் எண் காட்டப்படாது. ஒவ்வொரு தொலைபேசி/கணினியையும் தனியாக இயக்கவும்.' },
  on: { en: 'Turn on for this device', ms: 'Hidupkan untuk peranti ini', zh: '为此设备开启', ta: 'இந்த சாதனத்தில் இயக்கு' },
  off: { en: 'Turn off for this device', ms: 'Matikan untuk peranti ini', zh: '为此设备关闭', ta: 'இந்த சாதனத்தில் நிறுத்து' },
  test: { en: 'Send test', ms: 'Hantar ujian', zh: '发送测试', ta: 'சோதனை அனுப்பு' },
  ios: { en: 'On iPhone and iPad this works only after you tap Share, then Add to Home Screen, and open LARIS from the new icon (iOS 16.4 or newer).', ms: 'Pada iPhone dan iPad ini hanya berfungsi selepas anda tekan Kongsi, kemudian Tambah ke Skrin Utama, dan buka LARIS daripada ikon baharu (iOS 16.4 atau lebih baharu).', zh: '在 iPhone 和 iPad 上，需先点“分享”，再点“添加到主屏幕”，并从新图标打开 LARIS 才能使用（iOS 16.4 或更新）。', ta: 'iPhone மற்றும் iPad இல், பகிர் பின் முகப்புத் திரையில் சேர் என்பதைத் தொட்டு, புதிய ஐகானிலிருந்து LARIS ஐத் திறந்த பின்னரே இது செயல்படும் (iOS 16.4 அல்லது புதியது).' },
  denied: { en: 'Alerts are blocked in this browser. Allow notifications for this site in the browser settings, then try again.', ms: 'Makluman disekat dalam pelayar ini. Benarkan pemberitahuan untuk laman ini dalam tetapan pelayar, kemudian cuba lagi.', zh: '此浏览器已阻止提醒。请在浏览器设置中允许本网站的通知，然后重试。', ta: 'இந்த உலாவியில் அறிவிப்புகள் தடுக்கப்பட்டுள்ளன. உலாவி அமைப்புகளில் இந்த தளத்திற்கு அனுமதி அளித்து மீண்டும் முயலவும்.' },
  unsupported: { en: 'This browser cannot receive alerts.', ms: 'Pelayar ini tidak dapat menerima makluman.', zh: '此浏览器无法接收提醒。', ta: 'இந்த உலாவியால் அறிவிப்புகளைப் பெற முடியாது.' },
  sent: { en: 'Test sent.', ms: 'Ujian dihantar.', zh: '测试已发送。', ta: 'சோதனை அனுப்பப்பட்டது.' },
  none: { en: 'The test did not reach any device. Turn it off and on again.', ms: 'Ujian tidak sampai ke mana-mana peranti. Matikan dan hidupkan semula.', zh: '测试未送达任何设备。请关闭后重新开启。', ta: 'சோதனை எந்த சாதனத்தையும் அடையவில்லை. நிறுத்தி மீண்டும் இயக்கவும்.' },
}

const b64u = (s: string) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))
const ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
const standalone = window.matchMedia?.('(display-mode: standalone)').matches || (navigator as unknown as { standalone?: boolean }).standalone === true
const can = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

/** Settings, Channels: alerts for this device. Hidden while the server has no VAPID keys. */
export function PushCard() {
  useLang()
  const toast = useToast()
  const [key, setKey] = useState<string | null>(null)
  const [mine, setMine] = useState(false)
  const [busy, setBusy] = useState(false)
  const reg = () => navigator.serviceWorker.ready
  useEffect(() => {
    if (MOCK) return
    void api<{ key: string }>('GET', '/push/key').then(r => { setKey(r.key); return can ? reg().then(g => g.pushManager.getSubscription()).then(s => setMine(!!s)) : undefined }).catch(() => setKey(null))
  }, [])
  if (MOCK || !key) return null
  const run = (f: () => Promise<void>) => { setBusy(true); void f().catch(e => toast.error(msg(e))).finally(() => setBusy(false)) }
  const turnOn = () => run(async () => {
    if (!can) return toast.error(t(S.unsupported))
    if (await Notification.requestPermission() !== 'granted') return toast.error(t(S.denied))
    const sub = (await (await reg()).pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64u(key) })).toJSON()
    await api('POST', '/push/subscribe', { endpoint: sub.endpoint, p256dh: sub.keys?.p256dh, auth: sub.keys?.auth })
    setMine(true)
  })
  const turnOff = () => run(async () => {
    const sub = await (await reg()).pushManager.getSubscription()
    if (sub) { await api('POST', '/push/unsubscribe', { endpoint: sub.endpoint }); await sub.unsubscribe() }
    setMine(false)
  })
  const test = () => run(async () => { const r = await api<{ sent: number }>('POST', '/push/test'); if (r.sent) toast(t(S.sent)); else toast.error(t(S.none)) })
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="push-h">
      <h2 id="push-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      {ios && !standalone && <p className="text-sm" role="note">{t(S.ios)}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" disabled={busy} onClick={mine ? turnOff : turnOn}>{t(mine ? S.off : S.on)}</button>
        {mine && <button type="button" className="btn" disabled={busy} onClick={test}>{t(S.test)}</button>}
      </div>
    </section>
  )
}
