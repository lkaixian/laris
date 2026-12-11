import { useState } from 'react'
import { publicApi } from './api'
import { t } from './i18n'
import type { Text } from './i18n'

// Asked on the public delivery page once the goods are signed for.
const S = {
  q: { en: 'How was this delivery?', ms: 'Bagaimana penghantaran ini?', zh: '这次送货如何？', ta: 'இந்த டெலிவரி எப்படி இருந்தது?' },
  comment: { en: 'Anything to tell us? (optional)', ms: 'Ada apa-apa untuk dimaklumkan? (pilihan)', zh: '还有什么想告诉我们？（可选）', ta: 'ஏதேனும் சொல்ல விரும்புகிறீர்களா? (விருப்பம்)' },
  send: { en: 'Send rating', ms: 'Hantar penilaian', zh: '提交评分', ta: 'மதிப்பீட்டை அனுப்பு' }, thanks: { en: 'Thank you for your rating.', ms: 'Terima kasih atas penilaian anda.', zh: '感谢您的评分。', ta: 'உங்கள் மதிப்பீட்டுக்கு நன்றி.' },
  fail: { en: 'Could not send. Try again.', ms: 'Tidak dapat dihantar. Cuba lagi.', zh: '发送失败，请重试。', ta: 'அனுப்ப முடியவில்லை. மீண்டும் முயற்சிக்கவும்.' },
} satisfies Record<string, Text>

export function DeliveryFeedback({ token }: { token: string }) {
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [state, setState] = useState<'ask' | 'sent' | 'failed'>('ask')
  if (state === 'sent') return <p role="status" className="card">{t(S.thanks)}</p>
  return (
    <form className="card grid gap-2" onSubmit={e => { e.preventDefault(); if (rating) publicApi('POST', `/public/delivery/${encodeURIComponent(token)}/feedback`, { rating, ...(comment.trim() ? { comment: comment.trim() } : {}) }).then(() => setState('sent'), () => setState('failed')) }}>
      <fieldset className="flex flex-wrap gap-3"><legend className="mb-1 font-semibold">{t(S.q)}</legend>
        {[1, 2, 3, 4, 5].map(n => <label key={n} className="flex min-h-11 items-center gap-1"><input type="radio" name="rating" required checked={rating === n} onChange={() => setRating(n)} />{n}</label>)}</fieldset>
      <input className="input" maxLength={500} aria-label={t(S.comment)} placeholder={t(S.comment)} value={comment} onChange={e => setComment(e.target.value)} />
      {state === 'failed' && <p role="alert" className="text-sm text-warn">{t(S.fail)}</p>}
      <div><button type="submit" className="btn">{t(S.send)}</button></div>
    </form>
  )
}
