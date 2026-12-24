import { useState } from 'react'
import type { FormEvent, MouseEvent } from 'react'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The Ask Laris robot on the signed-out screens. It only watches which field has focus: it never reads a value beyond a new password's length.
const L = {
  hello: { en: "Hi, I'm LARIS! Let's get you in.", ms: 'Hai, saya LARIS! Jom masuk.', zh: '嗨，我是 LARIS！一起进去吧。', ta: 'வணக்கம், நான் LARIS! உள்ளே போகலாம்.' },
  who: { en: 'Who is it today?', ms: 'Siapa hari ini?', zh: '今天是哪位？', ta: 'இன்று யார்?' },
  name: { en: 'Nice to meet you. What should I call you?', ms: 'Selamat berkenalan. Nama anda?', zh: '很高兴认识你，怎么称呼？', ta: 'சந்தித்ததில் மகிழ்ச்சி. உங்கள் பெயர்?' },
  biz: { en: 'Ooh, a new business! What is it called?', ms: 'Wah, perniagaan baharu! Apa namanya?', zh: '哇，新企业！叫什么名字？', ta: 'புதிய வணிகம்! அதன் பெயர் என்ன?' },
  shy: { en: "I'm not looking! 🙈", ms: 'Saya tak tengok! 🙈', zh: '我没有偷看！🙈', ta: 'நான் பார்க்கவில்லை! 🙈' },
  peek: { en: 'Okay, one little peek 👀', ms: 'Okey, intai sikit 👀', zh: '好吧，就偷看一下 👀', ta: 'சரி, கொஞ்சம் பார்க்கிறேன் 👀' },
  strong: { en: 'Long enough. Looking strong! 💪', ms: 'Cukup panjang. Nampak kukuh! 💪', zh: '长度够了，很稳！💪', ta: 'போதுமான நீளம். வலுவாக உள்ளது! 💪' },
  code: { en: 'Check your email. Six digits!', ms: 'Semak e-mel anda. Enam digit!', zh: '查一下邮箱，6 位数字！', ta: 'மின்னஞ்சலைப் பாருங்கள். ஆறு இலக்கங்கள்!' },
  busy: { en: 'One moment, checking…', ms: 'Sekejap, sedang semak…', zh: '稍等，正在检查…', ta: 'ஒரு நிமிடம், சரிபார்க்கிறேன்…' },
  oops: { en: "Oops, not quite. Let's try again.", ms: 'Alamak, belum tepat. Cuba lagi.', zh: '哎呀，不太对，再试一次。', ta: 'அடடா, சரியில்லை. மீண்டும் முயற்சிக்கலாம்.' },
} satisfies Record<string, Text>
const TIPS: Text[] = [
  { en: 'Hehe, that tickles!', ms: 'Hehe, geli!', zh: '嘿嘿，好痒！', ta: 'ஹிஹி, கூச்சமாக உள்ளது!' },
  { en: 'Tip: a long phrase makes a great password.', ms: 'Tip: frasa panjang ialah kata laluan yang bagus.', zh: '小贴士：长短语是很好的密码。', ta: 'குறிப்பு: நீண்ட சொற்றொடர் சிறந்த கடவுச்சொல்.' },
  { en: 'Inside, you can ask me anything about your business.', ms: 'Di dalam, tanya saya apa sahaja tentang perniagaan anda.', zh: '登录后，有关生意的事都可以问我。', ta: 'உள்ளே, உங்கள் வணிகம் பற்றி எதையும் கேளுங்கள்.' },
]
const MIN = 10  // same as MIN_PASSWORD in Signup.tsx
type Mood = 'idle' | 'talk' | 'think' | 'shy' | 'oops'
type Said = { text: Text; mood: Mood }
const says = (text: Text, mood: Mood = 'talk'): Said => ({ text, mood })

function forField(el: HTMLInputElement): Said | null {
  const a = el.autocomplete
  if (a === 'current-password' || a === 'new-password') return el.type === 'password' ? says(L.shy, 'shy') : says(L.peek)
  if (a === 'one-time-code') return says(L.code)
  if (a === 'username' || a === 'email') return says(L.who)
  if (a === 'name') return says(L.name)
  if (a === 'organization') return says(L.biz)
  return null
}

// Returns the robot and the handlers to put on an element around the form.
export function useBuddy(busy?: boolean, oops?: boolean) {
  useLang()
  const [said, setSaid] = useState<Said>(says(L.hello))
  const [tip, setTip] = useState(0)
  const [hop, setHop] = useState(0)
  const [fresh, setFresh] = useState(false)  // typing or moving on puts the last error behind us
  const now = (s: Said | null) => { if (s) { setSaid(s); setFresh(true) } }
  const watch = {
    onFocus: (e: { target: EventTarget }) => { if (e.target instanceof HTMLInputElement) now(forField(e.target)) },
    onInput: (e: FormEvent) => {
      const el = e.target as HTMLInputElement
      if (el.autocomplete !== 'new-password' || el.name === 'confirm' || !el.value) return now(forField(el))
      const left = MIN - el.value.length
      now(left > 0 ? says({ en: `${left} more to go…`, ms: `Lagi ${left}…`, zh: `还差 ${left} 个…`, ta: `இன்னும் ${left}…` }, 'shy') : says(L.strong))
    },
    onClick: (e: MouseEvent) => {
      const b = (e.target as HTMLElement).closest('button')
      if (b?.hasAttribute('aria-pressed')) now(b.getAttribute('aria-pressed') === 'true' ? says(L.shy, 'shy') : says(L.peek))
      else if (b?.type === 'submit') setFresh(false)
    },
  }
  const show = busy ? says(L.busy, 'think') : oops && !fresh ? says(L.oops, 'oops') : said
  const text = t(show.text)
  const robot = (
    <div className="buddy" data-m={show.mood}>
      <button type="button" className="buddy-bot" aria-label="LARIS" onClick={() => { now(says(TIPS[tip % TIPS.length])); setTip(tip + 1); setHop(hop + 1) }}>
        <span key={`${hop}${text}`} className="bot-hop"><span className="bot-inner"><img src="./brand/laris-bot.webp" alt="" draggable={false} width="64" height="80" /></span></span>
      </button>
      <p className="buddy-say" aria-live="polite">{text}</p>
    </div>
  )
  return { robot, watch }
}
