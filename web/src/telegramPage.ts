// The page of the LARIS bot inside Telegram (/telegram.html, a Mini App). It holds no LARIS session: Telegram's signed initData says who opened it, and
// POST /api/telegram/app (src/api/telegram_app.py) answers what that person can do. Its own page, because only here Telegram's script may run.
import type { Text } from './i18n'

const W: Record<string, Text> = {
  title: { en: 'Your shop on Telegram', ms: 'Kedai anda di Telegram', zh: '您在 Telegram 上的店铺', ta: 'Telegram இல் உங்கள் கடை' },
  wait: { en: 'Loading...', ms: 'Memuatkan...', zh: '加载中...', ta: 'ஏற்றுகிறது...' },
  link: { en: 'First, link your LARIS account', ms: 'Mula-mula, pautkan akaun LARIS anda', zh: '第一步：关联您的 LARIS 账户', ta: 'முதலில், உங்கள் LARIS கணக்கை இணைக்கவும்' },
  linkP: { en: 'Then we know which shop the bot belongs to.', ms: 'Dengan itu kami tahu bot itu milik kedai yang mana.', zh: '这样我们才知道机器人属于哪家店。', ta: 'அப்போதுதான் bot எந்தக் கடைக்கு என்று எங்களுக்குத் தெரியும்.' },
  s1: { en: 'Open LARIS and sign in.', ms: 'Buka LARIS dan log masuk.', zh: '打开 LARIS 并登录。', ta: 'LARIS ஐத் திறந்து உள்நுழையவும்.' },
  s2: { en: 'Choose for how long, and press "Link my Telegram".', ms: 'Pilih tempohnya, dan tekan "Pautkan Telegram saya".', zh: '选择时长，并点“链接我的 Telegram”。', ta: 'எவ்வளவு காலம் எனத் தேர்ந்து, "என் Telegram ஐ இணை" ஐ அழுத்தவும்.' },
  s3: { en: 'Come back here.', ms: 'Kembali ke sini.', zh: '回到这里。', ta: 'இங்கே திரும்பி வாருங்கள்.' },
  open: { en: 'Open LARIS', ms: 'Buka LARIS', zh: '打开 LARIS', ta: 'LARIS ஐத் திற' },
  make: { en: 'Create the bot of {shop}', ms: 'Cipta bot {shop}', zh: '创建 {shop} 的机器人', ta: '{shop} இன் bot ஐ உருவாக்கு' },
  makeP: { en: 'Customers write to it and LARIS answers. Telegram asks you to confirm the name; LARIS does the rest.', ms: 'Pelanggan menulis kepadanya dan LARIS menjawab. Telegram meminta anda mengesahkan nama; LARIS menguruskan selebihnya.', zh: '客户给它发消息，LARIS 会回复。Telegram 会请您确认名称，其余由 LARIS 完成。', ta: 'வாடிக்கையாளர்கள் அதற்கு எழுதுவார்கள், LARIS பதிலளிக்கும். பெயரை உறுதிப்படுத்த Telegram கேட்கும்; மீதியை LARIS செய்யும்.' },
  bots: { en: 'Bots of {shop}', ms: 'Bot {shop}', zh: '{shop} 的机器人', ta: '{shop} இன் bot கள்' },
  count: { en: '{n} of {most} created', ms: '{n} daripada {most} dicipta', zh: '已创建 {n} 个，最多 {most} 个', ta: '{most} இல் {n} உருவாக்கப்பட்டது' },
  ownS: { en: 'On your own LARIS server. To create another, open Settings, Channels there.', ms: 'Di pelayan LARIS anda sendiri. Untuk mencipta lagi, buka Tetapan, Saluran di sana.', zh: '位于您自己的 LARIS 服务器。如需再创建，请在那里打开设置 > 渠道。', ta: 'உங்கள் சொந்த LARIS சேவையகத்தில். மேலும் உருவாக்க, அங்கே அமைப்புகள், சேனல்கள் ஐத் திறக்கவும்.' },
  first: { en: 'first bot', ms: 'bot pertama', zh: '第一个机器人', ta: 'முதல் bot' },
  another: { en: 'Create another bot', ms: 'Cipta bot lain', zh: '再创建一个机器人', ta: 'மற்றொரு bot ஐ உருவாக்கு' },
  back: { en: 'Back to all bots', ms: 'Kembali ke semua bot', zh: '返回所有机器人', ta: 'எல்லா bot களுக்கும் திரும்பு' },
  name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' },
  about: { en: 'Short text on its profile', ms: 'Teks pendek pada profilnya', zh: '资料页上的简短介绍', ta: 'சுயவிவரத்தில் உள்ள சிறு உரை' },
  description: { en: 'Text before somebody presses Start', ms: 'Teks sebelum seseorang menekan Start', zh: '点 Start 之前显示的文字', ta: 'Start ஐ அழுத்தும் முன் காட்டப்படும் உரை' },
  welcome: { en: 'Welcome message', ms: 'Mesej alu-aluan', zh: '欢迎消息', ta: 'வரவேற்புச் செய்தி' },
  helpM: { en: 'Help message', ms: 'Mesej bantuan', zh: '帮助消息', ta: 'உதவிச் செய்தி' },
  same: { en: 'Leave empty to use the words of your first bot.', ms: 'Biarkan kosong untuk menggunakan kata-kata bot pertama anda.', zh: '留空则使用第一个机器人的文字。', ta: 'உங்கள் முதல் bot இன் சொற்களைப் பயன்படுத்த காலியாக விடவும்.' },
  speaks: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  asFirst: { en: 'Same as the first bot', ms: 'Sama seperti bot pertama', zh: '与第一个机器人相同', ta: 'முதல் bot போலவே' },
  auto: { en: "The customer's language", ms: 'Bahasa pelanggan', zh: '客户的语言', ta: 'வாடிக்கையாளரின் மொழி' },
  ownW: { en: 'Its replies are set on your own server, under Settings, Channels.', ms: 'Balasannya ditetapkan di pelayan anda sendiri, di Tetapan, Saluran.', zh: '它的回复在您自己的服务器上设置：设置 > 渠道。', ta: 'அதன் பதில்கள் உங்கள் சொந்த சேவையகத்தில், அமைப்புகள், சேனல்கள் இல் அமைக்கப்படுகின்றன.' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  saved: { en: 'Saved. Telegram can take a few minutes to show a new name.', ms: 'Disimpan. Telegram mungkin mengambil beberapa minit untuk memaparkan nama baharu.', zh: '已保存。Telegram 可能需要几分钟才会显示新名称。', ta: 'சேமிக்கப்பட்டது. புதிய பெயரைக் காட்ட Telegram க்குச் சில நிமிடங்கள் ஆகலாம்.' },
  needName: { en: 'The bot needs a name.', ms: 'Bot memerlukan nama.', zh: '机器人需要一个名称。', ta: 'Bot க்குப் பெயர் தேவை.' },
  slow: { en: 'Telegram allows only a few changes a day. Try again tomorrow.', ms: 'Telegram hanya membenarkan beberapa perubahan sehari. Cuba lagi esok.', zh: 'Telegram 每天只允许少量更改，请明天再试。', ta: 'Telegram ஒரு நாளைக்குச் சில மாற்றங்களை மட்டுமே அனுமதிக்கும். நாளை மீண்டும் முயலவும்.' },
  makeB: { en: 'Create my bot', ms: 'Cipta bot saya', zh: '创建我的机器人', ta: 'என் bot ஐ உருவாக்கு' },
  after: { en: 'Waiting for Telegram. This page changes when your bot works.', ms: 'Menunggu Telegram. Halaman ini berubah apabila bot anda berfungsi.', zh: '等待 Telegram。机器人可用后，本页会自动更新。', ta: 'Telegram க்காகக் காத்திருக்கிறது. உங்கள் bot செயல்பட்டதும் இந்தப் பக்கம் மாறும்.' },
  has: { en: 'The bot of {shop} is connected', ms: 'Bot {shop} telah disambungkan', zh: '{shop} 的机器人已连接', ta: '{shop} இன் bot இணைக்கப்பட்டுள்ளது' },
  hasP: { en: 'Change its replies, disconnect it or get a new token in LARIS, under Settings, Channels.', ms: 'Ubah balasannya, putuskan sambungan atau dapatkan token baharu dalam LARIS, di Tetapan, Saluran.', zh: '在 LARIS 的设置 > 渠道中可更改回复、断开连接或更换令牌。', ta: 'பதில்களை மாற்ற, துண்டிக்க அல்லது புதிய token பெற LARIS இல் அமைப்புகள், சேனல்கள் செல்லவும்.' },
  bot: { en: 'Open the bot', ms: 'Buka bot', zh: '打开机器人', ta: 'Bot ஐத் திற' },
  owner: { en: 'Only the owner of the business can create its bot.', ms: 'Hanya pemilik perniagaan boleh mencipta botnya.', zh: '只有商家所有者可以创建机器人。', ta: 'வணிகத்தின் உரிமையாளர் மட்டுமே அதன் bot ஐ உருவாக்க முடியும்.' },
  several: { en: 'You own more than one business on LARIS, so create the bot in BotFather and paste its token in LARIS, under Settings, Channels.', ms: 'Anda memiliki lebih daripada satu perniagaan di LARIS, jadi cipta bot dalam BotFather dan tampal tokennya dalam LARIS, di Tetapan, Saluran.', zh: '您在 LARIS 有多家商家，请在 BotFather 创建机器人，再到 LARIS 的设置 > 渠道粘贴令牌。', ta: 'LARIS இல் உங்களுக்கு ஒன்றுக்கு மேற்பட்ட வணிகங்கள் உள்ளன. BotFather இல் bot ஐ உருவாக்கி, அதன் token ஐ LARIS இல் அமைப்புகள், சேனல்கள் பகுதியில் ஒட்டவும்.' },
  off: { en: 'Bots cannot be created right now. Try again later.', ms: 'Bot tidak dapat dicipta sekarang. Cuba lagi nanti.', zh: '目前无法创建机器人，请稍后再试。', ta: 'இப்போது bot உருவாக்க முடியாது. பிறகு முயலவும்.' },
  help: { en: 'Need help?', ms: 'Perlukan bantuan?', zh: '需要帮助？', ta: 'உதவி வேண்டுமா?' },
  linked: { en: 'Your LARIS account', ms: 'Akaun LARIS anda', zh: '您的 LARIS 账户', ta: 'உங்கள் LARIS கணக்கு' },
  linkedP: { en: 'This Telegram is linked to {shop}.', ms: 'Telegram ini dipautkan kepada {shop}.', zh: '此 Telegram 已链接到 {shop}。', ta: 'இந்த Telegram {shop} உடன் இணைக்கப்பட்டுள்ளது.' },
  until: { en: 'The link ends on {shop}.', ms: 'Pautan ini tamat pada {shop}.', zh: '链接将于 {shop} 结束。', ta: 'இணைப்பு {shop} அன்று முடிவடையும்.' },
  unlink: { en: 'Unlink', ms: 'Nyahpaut', zh: '取消链接', ta: 'இணைப்பை நீக்கு' },
  sure: { en: 'Unlink this Telegram? You can link it again from LARIS.', ms: 'Nyahpautkan Telegram ini? Anda boleh memautkannya semula daripada LARIS.', zh: '取消链接此 Telegram？您可以在 LARIS 中重新链接。', ta: 'இந்த Telegram இணைப்பை நீக்கவா? LARIS இலிருந்து மீண்டும் இணைக்கலாம்.' },
  yes: { en: 'Yes, unlink', ms: 'Ya, nyahpautkan', zh: '是，取消链接', ta: 'ஆம், நீக்கு' },
  no: { en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து செய்' },
  mine: { en: 'Your questions', ms: 'Soalan anda', zh: '您的问题', ta: 'உங்கள் கேள்விகள்' },
  st_open: { en: 'with us', ms: 'dengan kami', zh: '处理中', ta: 'எங்களிடம்' },
  st_waiting: { en: 'answered', ms: 'dijawab', zh: '已答复', ta: 'பதிலளிக்கப்பட்டது' },
  st_closed: { en: 'closed', ms: 'ditutup', zh: '已关闭', ta: 'மூடப்பட்டது' },
  sent: { en: 'Sent. Our answer comes in this chat.', ms: 'Dihantar. Jawapan kami akan tiba dalam sembang ini.', zh: '已发送。我们会在此聊天中答复。', ta: 'அனுப்பப்பட்டது. எங்கள் பதில் இந்த உரையாடலில் வரும்.' },
  short: { en: 'Write your question first.', ms: 'Tulis soalan anda dahulu.', zh: '请先写下您的问题。', ta: 'முதலில் உங்கள் கேள்வியை எழுதவும்.' },
  fail: { en: 'It was not sent. Try again.', ms: 'Ia tidak dihantar. Cuba lagi.', zh: '未能发送，请重试。', ta: 'அனுப்பப்படவில்லை. மீண்டும் முயலவும்.' },
  helpP: { en: 'Write your question. A person from our team answers in this chat.', ms: 'Tulis soalan anda. Ahli pasukan kami menjawab dalam sembang ini.', zh: '写下您的问题，我们的团队会在此聊天中答复。', ta: 'உங்கள் கேள்வியை எழுதவும். எங்கள் குழுவினர் இந்த உரையாடலில் பதிலளிப்பார்கள்.' },
  write: { en: 'Send', ms: 'Hantar', zh: '发送', ta: 'அனுப்பு' },
  back1: { en: 'Back', ms: 'Kembali', zh: '返回', ta: 'திரும்பு' },
  you: { en: 'You', ms: 'Anda', zh: '您', ta: 'நீங்கள்' },
  team: { en: 'LARIS team', ms: 'Pasukan LARIS', zh: 'LARIS 团队', ta: 'LARIS குழு' },
  reply: { en: 'Write back', ms: 'Balas', zh: '回复', ta: 'பதில் எழுதவும்' },
  sent1: { en: 'Sent. You can stay here: our answer appears by itself.', ms: 'Dihantar. Anda boleh kekal di sini: jawapan kami muncul sendiri.', zh: '已发送。可停留在此页，答复会自动显示。', ta: 'அனுப்பப்பட்டது. இங்கேயே இருக்கலாம்: எங்கள் பதில் தானாகத் தோன்றும்.' },
  reopen: { en: 'This question is closed. Writing opens it again.', ms: 'Soalan ini ditutup. Menulis akan membukanya semula.', zh: '此问题已关闭，回复即可重新打开。', ta: 'இந்தக் கேள்வி மூடப்பட்டது. எழுதினால் மீண்டும் திறக்கும்.' },
  page: { en: 'Add a picture or delete it', ms: 'Tambah gambar atau padam', zh: '添加图片或删除', ta: 'படம் சேர்க்க அல்லது நீக்க' },
  gone: { en: 'This question is no longer here.', ms: 'Soalan ini tiada lagi di sini.', zh: '此问题已不存在。', ta: 'இந்தக் கேள்வி இப்போது இங்கே இல்லை.' },
  full: { en: 'This question is full. Go back and send a new one.', ms: 'Soalan ini penuh. Kembali dan hantar yang baharu.', zh: '此问题已满，请返回并发送新问题。', ta: 'இந்தக் கேள்வி நிறைந்துவிட்டது. திரும்பிச் சென்று புதியதை அனுப்பவும்.' },
  many: { en: 'Too many messages. Try again in an hour.', ms: 'Terlalu banyak mesej. Cuba lagi dalam satu jam.', zh: '消息过多，请一小时后再试。', ta: 'அதிகச் செய்திகள். ஒரு மணி நேரத்தில் மீண்டும் முயலவும்.' },
  again: { en: 'Close this page and open it again from the LARIS bot in Telegram.', ms: 'Tutup halaman ini dan buka semula daripada bot LARIS dalam Telegram.', zh: '请关闭此页，再从 Telegram 的 LARIS 机器人重新打开。', ta: 'இந்தப் பக்கத்தை மூடி, Telegram இல் உள்ள LARIS bot இலிருந்து மீண்டும் திறக்கவும்.' },
  net: { en: 'LARIS could not be reached. Check your connection.', ms: 'LARIS tidak dapat dihubungi. Semak sambungan anda.', zh: '无法连接 LARIS，请检查网络。', ta: 'LARIS ஐ அடைய முடியவில்லை. உங்கள் இணைப்பைச் சரிபார்க்கவும்.' },
  retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயல்' },
}
interface WebApp { initData: string; initDataUnsafe?: { user?: { language_code?: string } }; ready(): void; expand(): void; close(): void; openLink(u: string): void; openTelegramLink(u: string): void }
interface Bot { id: number; username: string; name: string | null; main: boolean }
interface One { id: number; name: string; about: string; description: string; main: boolean; words: { welcome: string | null; help: string | null; language: string | null } | null }
interface Report { no: number; title: string; status: string; link: string; messages: { id: number; author: 'sender' | 'team'; body: string; created_at: string }[]; files: { id: string; name: string; picture: boolean; url: string }[] }
interface State { accounts: { shop: string; own: boolean; most: number; bots: Bot[] }[]; linked: boolean; business: string | null; bot: string | null; link: string | null; why: string | null; support: boolean; shops: string[]; until: string | null; tickets: { no: number; title: string; status: string; link: string }[] }

const tg = (window as { Telegram?: { WebApp?: WebApp } }).Telegram?.WebApp
const code = (tg?.initDataUnsafe?.user?.language_code || navigator.language || 'en').slice(0, 2)
const lang = (['en', 'ms', 'zh', 'ta'].includes(code) ? code : 'en') as keyof Text
const tx = (k: string, shop = '') => (W[k][lang] ?? W[k].en).replace('{shop}', shop)
const app = document.getElementById('app') as HTMLElement
document.documentElement.lang = lang
const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '') => { const e = document.createElement(tag); e.textContent = text; return e }
const button = (text: string, on: () => void, second = false) => { const b = el('button', text); b.type = 'button'; b.onclick = on; if (second) b.className = 'second'; return b }
const card = (...x: Node[]) => { const s = el('section'); s.append(...x); return s }
const openLaris = (page = 'settings/channels') => tg!.openLink(`${location.origin}/#/${page}`)

let shown = '', had = 0, waiting = false, asking = false, last: State | undefined
// kept between drawings, so that a new state never takes away what somebody is writing
const words = el('textarea'); words.rows = 3; words.maxLength = 4000; words.setAttribute('aria-labelledby', 'help')
const note = el('p'); note.setAttribute('role', 'status')
function draw(...x: Node[]) {
  const logo = el('img'); logo.src = '/brand/laris-logo.png'; logo.alt = 'LARIS'
  const typing = document.activeElement === words
  app.replaceChildren(logo, el('h1', tx('title')), ...x)
  if (typing) words.focus()
}
async function post<T = State>(path: string, body: object) {
  const r = await fetch('/api/telegram/app' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ init: tg!.initData, ...body }) })
  if (!r.ok) throw r.status
  return await r.json() as T
}
let busy = false
async function once(f: () => Promise<void>) {
  if (busy) return
  busy = true
  try { await f() } catch { note.textContent = tx('fail') } finally { busy = false }
}
const send = () => once(async () => {
  const text = words.value.trim()
  if (text.length < 3) { note.textContent = tx('short'); words.focus(); return }
  const s = await post('/ticket', { text, lang })
  words.value = ''; note.textContent = tx('sent'); show(s)
})
const unlink = () => once(async () => { const s = await post('/unlink', {}); asking = false; show(s) })
const ask = (on: boolean) => { asking = on; if (last) show(last) }
// One bot: its own screen, drawn once, so that the look every minute never touches what somebody is writing.
let one = 0
async function openBot(b: Bot) {
  one = b.id; shown = ''
  const status = el('p', tx('wait')); status.setAttribute('role', 'status')
  const back = button(tx('back'), () => { one = 0; shown = ''; if (last) show(last) }, true)
  const head = el('h2', `@${b.username}`); head.tabIndex = -1
  const put = (...x: Node[]) => { if (one === b.id) draw(card(head, ...x, status), back) }
  put(); head.focus()
  try {
    let was = await post<One>('/bot', { id: b.id })
    status.textContent = ''
    const field = (k: string, label: string, v: string, max: number, rows = 0, hint = '') => {
      const i = rows ? el('textarea') : el('input'); i.id = `b-${k}`; i.maxLength = max; i.value = v
      if (i instanceof HTMLTextAreaElement) i.rows = rows
      if (hint) i.placeholder = hint
      const l = el('label', label); l.htmlFor = i.id
      const w = el('div'); w.append(l, i)
      return { i, w }
    }
    const w = was.words, same = was.main ? '' : tx('same')
    const name = field('name', tx('name'), was.name, 64), about = field('about', tx('about'), was.about, 120, 2), description = field('description', tx('description'), was.description, 512, 4)
    const welcome = field('welcome', tx('welcome'), w?.welcome ?? '', 600, 3, same), help = field('help', tx('helpM'), w?.help ?? '', 1000, 3, same)
    const speaks = el('select'); speaks.id = 'b-speaks'
    speaks.append(...[...(was.main ? [] : [['', tx('asFirst')]]), ['auto', tx('auto')], ['en', 'English'], ['ms', 'Bahasa Melayu'], ['zh', '中文'], ['ta', 'தமிழ்']].map(([v, n]) => { const o = el('option', n); o.value = v; return o }))
    speaks.value = w?.language ?? ''
    const sl = el('label', tx('speaks')); sl.htmlFor = speaks.id
    const sw = el('div'); sw.append(sl, speaks)
    const save = button(tx('save'), () => void (async () => {
      if (busy) return
      if (!name.i.value.trim()) { status.textContent = tx('needName'); name.i.focus(); return }
      const body: Record<string, unknown> = {}, words: Record<string, unknown> = {}
      for (const [k, f] of [['name', name], ['about', about], ['description', description]] as const) if (f.i.value.trim() !== was[k]) body[k] = f.i.value
      if (was.words) {
        if (welcome.i.value.trim() !== (was.words.welcome ?? '')) words.welcome = welcome.i.value
        if (help.i.value.trim() !== (was.words.help ?? '')) words.help = help.i.value
        if (speaks.value !== (was.words.language ?? '')) words.language = speaks.value || null
      }
      busy = true; save.disabled = true; status.textContent = tx('wait')
      try { was = await post<One>('/bot/save', { id: b.id, ...body, ...(Object.keys(words).length ? { words } : {}) }); status.textContent = tx('saved') }
      catch (e) { status.textContent = tx(e === 429 ? 'slow' : e === 401 ? 'again' : 'fail') }
      finally { busy = false; save.disabled = false }
    })())
    put(name.w, about.w, description.w, ...(w ? [welcome.w, help.w, sw] : [el('p', tx('ownW'))]), save, button(tx('bot'), () => tg!.openTelegramLink(`https://t.me/${b.username}`), true))
  } catch (e) { status.textContent = tx(e === 401 ? 'again' : 'net') }
}
// One question to the LARIS team: the whole conversation, and a box to write back. New answers appear while it is open; the box is never drawn again.
let look: (() => Promise<void>) | undefined
async function openReport(no: number) {
  one = -no; shown = ''
  const status = el('p', tx('wait')); status.setAttribute('role', 'status')
  const head = el('h2', String(no)); head.tabIndex = -1
  const state = el('p'), talk = el('ol'), live = el('div'), files = el('ul'), more = el('section'); talk.className = 'talk'; live.setAttribute('role', 'log'); live.append(talk); files.className = 'files'; more.hidden = true
  let was = '', link = ''
  const put = (x: Report) => {
    const now = JSON.stringify(x)
    if (now === was) return
    was = now; link = x.link; more.hidden = false
    head.textContent = `${x.no} ${x.title}`; state.textContent = x.status === 'closed' ? tx('reopen') : ''; state.hidden = x.status !== 'closed'
    const time = (v: string) => new Date(v).toLocaleString(lang, { dateStyle: 'medium', timeStyle: 'short' })
    for (const m of x.messages.slice(talk.childElementCount)) {  // they are only ever added
      const l = el('li'), by = el('small', `${tx(m.author === 'team' ? 'team' : 'you')}, ${time(m.created_at)}`)
      l.className = m.author; l.append(by, el('p', m.body)); talk.append(l)
    }
    files.hidden = !x.files.length
    files.replaceChildren(...x.files.map(f => {
      const l = el('li'), a = el('a', f.picture ? '' : f.name); a.href = f.url
      a.onclick = e => { e.preventDefault(); tg!.openLink(location.origin + f.url) }
      if (f.picture) { const i = el('img'); i.src = f.url; i.alt = f.name; a.append(i) }
      l.append(a); return l
    }))
  }
  const box = el('textarea'); box.id = 'r-box'; box.rows = 3; box.maxLength = 4000
  const label = el('label', tx('reply')); label.htmlFor = box.id
  const go = button(tx('write'), () => void (async () => {
    const text = box.value.trim()
    if (busy) return
    if (!text) { box.focus(); return }
    busy = true; go.disabled = true; status.textContent = tx('wait')
    try { put(await post<Report>('/ticket/say', { no, text })); box.value = ''; status.textContent = tx('sent1') }
    catch (e) { status.textContent = tx(e === 401 ? 'again' : e === 404 ? 'gone' : e === 409 ? 'full' : e === 429 ? 'many' : 'fail') }
    finally { busy = false; go.disabled = false }
  })())
  more.append(label, box, go, button(tx('page'), () => tg!.openLink(link), true))
  draw(card(head, state, live, files, status), more, button(tx('back1'), () => { one = 0; shown = ''; look = undefined; if (last) show(last); void load() }, true))
  head.focus()
  const mine = async () => {
    try { const x = await post<Report>('/ticket/read', { no }); if (one === -no && !busy) { put(x); if (status.textContent === tx('wait') || status.textContent === tx('net')) status.textContent = '' } }
    catch (e) { if (!was || e === 401 || e === 404) status.textContent = tx(e === 401 ? 'again' : e === 404 ? 'gone' : 'net') }
  }
  look = mine
  await mine()
}
function show(s: State) {
  last = s
  if (one) return
  const bots = (x: State) => x.accounts.reduce((n, a) => n + a.bots.length, 0)
  if (waiting && bots(s) > had) waiting = false
  const now = JSON.stringify([s, waiting, asking])
  if (now === shown) return  // the same as before: leave the focus where it is
  shown = now
  const steps = () => { const o = el('ol'); o.append(...['s1', 's2', 's3'].map(k => el('li', tx(k)))); return o }
  const said = el('p', waiting ? tx('after') : ''); said.setAttribute('role', 'status')
  const make = () => { waiting = true; had = bots(s); tg!.openTelegramLink(s.link!); void load() }
  const lists = s.accounts.filter(a => a.bots.length).map(a => {
    const u = el('ul')
    u.append(...a.bots.map(b => { const l = el('li'); l.append(button(`${b.name || b.username}\n@${b.username}${b.main && !a.own && a.bots.length > 1 ? ` (${tx('first')})` : ''}`, () => void openBot(b), true)); return l }))
    return card(el('h2', tx('bots', a.shop)), el('p', tx('count').replace('{n}', String(a.bots.length)).replace('{most}', String(a.most))), u,
      ...(a.own ? [el('p', tx('ownS'))] : s.link && a.shop === s.business ? [button(tx('another'), make), said] : []))
  })
  const main = lists.length ? null : !s.linked ? card(el('h2', tx('link')), el('p', tx('linkP')), steps(), button(tx('open'), () => openLaris('account/telegram')))
    : s.bot ? card(el('h2', tx('has', s.business ?? '')), el('p', s.bot === '?' ? '' : `@${s.bot}`), el('p', tx('hasP')),
        ...(s.bot === '?' ? [] : [button(tx('bot'), () => tg!.openTelegramLink(`https://t.me/${s.bot}`))]), button(tx('open'), () => openLaris(), true))
    : s.link ? card(el('h2', tx('make', s.business ?? '')), el('p', tx('makeP')), button(tx('makeB'), make), said)
    : card(el('p', tx(s.why === 'not_owner' ? 'owner' : s.why === 'several' ? 'several' : 'off')), button(tx('open'), () => openLaris(), true))
  const account = card(el('h2', tx('linked')), el('p', tx('linkedP', s.shops.join(', '))),
    ...(s.until ? [el('p', tx('until', new Date(s.until).toLocaleString(lang, { dateStyle: 'medium', timeStyle: 'short' })))] : []),
    ...(asking ? [el('p', tx('sure')), button(tx('yes'), () => void unlink()), button(tx('no'), () => ask(false), true)] : [button(tx('unlink'), () => ask(true), true)]))
  const help = el('h2', tx('help')); help.id = 'help'
  const list = () => { const u = el('ul'); u.append(...s.tickets.map(x => { const l = el('li'); l.append(button(`${x.no} (${tx('st_' + x.status)}) ${x.title}`, () => void openReport(x.no), true)); return l })); return u }
  draw(...(main ? [main] : lists), ...(!main && !s.linked ? [card(el('h2', tx('link')), steps(), button(tx('open'), () => openLaris('account/telegram'), true))] : []), ...(s.support ? [card(help, el('p', tx('helpP')), words, button(tx('write'), () => void send()), note), ...(s.tickets.length ? [card(el('h2', tx('mine')), list())] : [])] : []),
    ...(s.linked ? [account] : []))
}
async function load() {
  try {
    return show(await post('', {}))
  } catch (e) { if (e === 401) { clearInterval(timer); shown = ''; return draw(card(el('p', tx('again')))) } }
  if (!shown && !one) draw(card(el('p', tx('net')), button(tx('retry'), () => void load())))
}
draw(card(el('p', tx('wait'))))
// The account was linked, or the bot was made, in another window: every 6 seconds while that is what we wait for, else once a minute and on coming back.
let ticks = 0
const timer = setInterval(() => { if (!tg?.initData || document.hidden) return; if (look && one < 0) void look(); else if (!one && (++ticks % 10 === 0 || waiting || !last?.linked)) void load() }, 6000)
document.addEventListener('visibilitychange', () => { if (!tg?.initData || document.hidden) return; if (look && one < 0) void look(); else if (!one) void load() })
const asked = Number(new URLSearchParams(location.search).get('ticket'))  // a button in the chat opens one question
if (tg?.initData) { tg.ready(); tg.expand(); if (asked > 0) void openReport(asked); void load() } else { clearInterval(timer); draw(card(el('p', tx('again')))) }
