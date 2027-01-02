import { useState } from 'react'
import { api } from './api'
import { ActionError, Async, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'
import { tz } from './zone'

// Settings, Customers: ask for a review after the delivery (src/api/customer.py ask_reviews). First the address, then what the customer reads, then the switch.
interface Review { enabled: boolean; url: string | null; sent: number; missed: number; last_at: string | null; message: string }
const S = {
  h: { en: 'Ask for a review after delivery', ms: 'Minta ulasan selepas penghantaran', zh: '送货后邀请评价', ta: 'விநியோகத்துக்குப் பின் மதிப்புரை கேள்' },
  p: { en: 'When an order is done and the customer has signed for it, LARIS thanks them and asks for a review. Each customer is asked once, and never when they reported a problem.', ms: 'Apabila pesanan siap dan pelanggan telah menandatangani penerimaan, LARIS mengucapkan terima kasih dan meminta ulasan. Setiap pelanggan ditanya sekali sahaja, dan tidak sekali-kali jika mereka melaporkan masalah.', zh: '订单完成且客户签收后，LARIS 会致谢并邀请评价。每位客户只邀请一次；反映过问题的不会邀请。', ta: 'ஆர்டர் முடிந்து வாடிக்கையாளர் கையொப்பமிட்ட பின், LARIS நன்றி கூறி மதிப்புரை கேட்கும். ஒவ்வொருவரிடமும் ஒருமுறை மட்டும்; சிக்கல் தெரிவித்தவர்களிடம் கேட்காது.' },
  on: { en: 'On', ms: 'Hidup', zh: '已开启', ta: 'இயக்கத்தில்' }, off: { en: 'Off', ms: 'Mati', zh: '已关闭', ta: 'நிறுத்தத்தில்' },
  url: { en: 'Where should they leave the review?', ms: 'Di manakah mereka patut memberi ulasan?', zh: '客户在哪里留下评价？', ta: 'மதிப்புரையை எங்கே இட வேண்டும்?' },
  urlP: { en: 'Paste the link of your review page, for example from Google or Facebook. It starts with https://', ms: 'Tampal pautan halaman ulasan anda, contohnya daripada Google atau Facebook. Ia bermula dengan https://', zh: '粘贴您的评价页面链接，例如 Google 或 Facebook，以 https:// 开头。', ta: 'உங்கள் மதிப்புரைப் பக்க இணைப்பை ஒட்டவும், எ.கா. Google அல்லது Facebook. இது https:// என்று தொடங்கும்.' },
  bad: { en: 'Paste a full link that starts with https://', ms: 'Tampal pautan penuh yang bermula dengan https://', zh: '请粘贴以 https:// 开头的完整链接。', ta: 'https:// என்று தொடங்கும் முழு இணைப்பை ஒட்டவும்.' },
  try: { en: 'Open it to check', ms: 'Buka untuk semak', zh: '打开检查', ta: 'திறந்து சரிபார்க்கவும்' },
  see: { en: 'What your customer reads', ms: 'Apa yang pelanggan anda baca', zh: '客户看到的内容', ta: 'வாடிக்கையாளர் படிப்பது' },
  link: { en: 'your link', ms: 'pautan anda', zh: '您的链接', ta: 'உங்கள் இணைப்பு' },
  how: { en: 'Sent on Telegram, or by email to customers who are not there, between 9 am and 6 pm. Not on WhatsApp.', ms: 'Dihantar melalui Telegram, atau e-mel kepada pelanggan yang tiada di sana, antara 9 pagi dan 6 petang. Bukan melalui WhatsApp.', zh: '上午 9 点至下午 6 点之间通过 Telegram 发送；不在 Telegram 的客户用电子邮件。不通过 WhatsApp。', ta: 'காலை 9 முதல் மாலை 6 வரை Telegram வழியாக, அங்கு இல்லாதவர்களுக்கு மின்னஞ்சலில். WhatsApp இல் இல்லை.' },
  start: { en: 'Switch on', ms: 'Hidupkan', zh: '开启', ta: 'இயக்கு' }, stop: { en: 'Switch off', ms: 'Matikan', zh: '关闭', ta: 'நிறுத்து' }, save: { en: 'Save the new link', ms: 'Simpan pautan baharu', zh: '保存新链接', ta: 'புதிய இணைப்பைச் சேமி' },
  didOn: { en: 'On. Deliveries signed from now on count.', ms: 'Dihidupkan. Penghantaran yang ditandatangani mulai sekarang dikira.', zh: '已开启，从现在起签收的送货才计入。', ta: 'இயக்கப்பட்டது. இனி கையொப்பமிடப்படும் விநியோகங்கள் கணக்கிடப்படும்.' },
  didOff: { en: 'Off. Nobody is asked.', ms: 'Dimatikan. Tiada sesiapa ditanya.', zh: '已关闭，不再邀请。', ta: 'நிறுத்தப்பட்டது. யாரிடமும் கேட்கப்படாது.' }, didSave: { en: 'Link saved.', ms: 'Pautan disimpan.', zh: '链接已保存。', ta: 'இணைப்பு சேமிக்கப்பட்டது.' },
  asked: { en: 'Customers asked', ms: 'Pelanggan ditanya', zh: '已邀请客户', ta: 'கேட்கப்பட்டவர்கள்' }, last: { en: 'last on', ms: 'terakhir pada', zh: '最近一次', ta: 'கடைசியாக' },
  missed: { en: 'Not reached, because there is no Telegram or working email', ms: 'Tidak dapat dihubungi, kerana tiada Telegram atau e-mel yang berfungsi', zh: '未送达（没有 Telegram 或可用的电子邮件）', ta: 'அடைய முடியவில்லை (Telegram அல்லது செயல்படும் மின்னஞ்சல் இல்லை)' },
  retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயல்' },
} satisfies Record<string, Text>

export function ReviewRequestCard() {
  useLang()
  const s = useFetch<Review>('/settings/review-request')
  return (
    <section className="card grid gap-4" aria-labelledby="rev-h">
      <div><h2 id="rev-h" className="flex flex-wrap items-center gap-3 text-lg font-semibold">{t(S.h)}{s.data && <span className="badge">{t(s.data.enabled ? S.on : S.off)}</span>}</h2>
        <p className="text-sm text-muted">{t(S.p)}</p></div>
      <Async s={s}>{s.data && <Form d={s.data} reload={s.reload} />}</Async>
    </section>
  )
}

function Form({ d, reload }: { d: Review; reload: () => void }) {
  const [url, setUrl] = useState(d.url ?? ''), [tried, setTried] = useState(false)
  const a = useAction(), toast = useToast()
  const link = url.trim(), ok = /^https:\/\/[^\s/]+\.\S+$/.test(link)
  const put = (enabled: boolean, said: Text) => { setTried(true); if (enabled && !ok) return; void a.run(async () => { await api('PUT', '/settings/review-request', { enabled, url: ok ? link : d.url }); toast(t(said)); reload() }) }
  const [before, after] = d.message.split('{u}')
  return (
    <form className="grid gap-4" noValidate onSubmit={e => { e.preventDefault(); put(true, d.enabled ? S.didSave : S.didOn) }}>
      <div className="grid gap-1">
        <label htmlFor="rev-url" className="text-sm font-semibold">{t(S.url)}</label>
        <input id="rev-url" className="input min-h-11" type="url" maxLength={300} value={url} placeholder="https://" aria-invalid={(tried && !ok) || undefined} aria-describedby={`rev-p${tried && !ok ? ' rev-e' : ''}`} onChange={e => setUrl(e.target.value)} />
        <p id="rev-p" className="text-sm text-muted">{t(S.urlP)}{ok && <> <a className="link" href={link} target="_blank" rel="noopener noreferrer">{t(S.try)}</a></>}</p>
        {tried && !ok && <p id="rev-e" role="alert" className="text-sm text-warn">{t(S.bad)}</p>}
      </div>
      <div className="grid gap-1">
        <h3 className="text-sm font-semibold">{t(S.see)}</h3>
        <p className="max-w-xl rounded-lg border border-hairline p-3 text-sm break-words">{before}<span className={ok ? 'underline' : 'text-muted'}>{ok ? link : `(${t(S.link)})`}</span>{after}</p>
        <p className="text-sm text-muted">{t(S.how)}</p>
      </div>
      <ActionError err={a.err} onRetry={() => put(true, S.didSave)} label={t(S.retry)} />
      <div className="flex flex-wrap gap-3">
        {!d.enabled ? <button type="submit" className="btn btn-primary min-h-11" disabled={a.busy}>{t(S.start)}</button> : <>
          {link !== d.url && <button type="submit" className="btn btn-primary min-h-11" disabled={a.busy}>{t(S.save)}</button>}
          <button type="button" className="btn min-h-11" disabled={a.busy} onClick={() => put(false, S.didOff)}>{t(S.stop)}</button></>}
      </div>
      {(d.enabled || d.sent + d.missed > 0) && <p className="text-sm">{t(S.asked)}: <strong>{d.sent}</strong>{d.last_at && `, ${t(S.last)} ${new Date(d.last_at).toLocaleDateString(locale(), { dateStyle: 'medium', timeZone: tz() })}`}
        {d.missed > 0 && <span className="block text-muted">{t(S.missed)}: {d.missed}</span>}</p>}
    </form>
  )
}
