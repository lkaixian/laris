import { useEffect, useState } from 'react'
import { api, ApiError } from './api'
import { ConfirmDialog } from './kit'
import { msg, useLookAgain } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

export interface OneBot { bot_id: number; username: string; name: string | null; webhook_ok: boolean | null; last_error: string | null; welcome: string | null; help: string | null; language: string | null }
export interface Bots { most: number; more: OneBot[] }

const W = {
  title: { en: 'More bots', ms: 'Lagi bot', zh: '更多机器人', ta: 'மேலும் bot கள்' },
  about: { en: 'One for each branch or brand, for example. Every bot answers for the same shop, and can have words of its own.', ms: 'Contohnya satu untuk setiap cawangan atau jenama. Setiap bot menjawab untuk kedai yang sama, dan boleh mempunyai kata-katanya sendiri.', zh: '例如每个分店或品牌一个。所有机器人都为同一家店回复，并可各自设置文字。', ta: 'உதாரணமாக ஒவ்வொரு கிளை அல்லது பிராண்டுக்கும் ஒன்று. எல்லா bot களும் ஒரே கடைக்காகப் பதிலளிக்கும், ஒவ்வொன்றுக்கும் தனிச் சொற்கள் இருக்கலாம்.' },
  count: { en: '{n} of {most} created', ms: '{n} daripada {most} dicipta', zh: '已创建 {n} 个，最多 {most} 个', ta: '{most} இல் {n} உருவாக்கப்பட்டது' },
  full: { en: 'You have the most bots one account can have. Disconnect one to add another.', ms: 'Anda sudah mempunyai jumlah bot maksimum untuk satu akaun. Putuskan satu untuk menambah yang lain.', zh: '您的机器人数量已达账户上限。断开一个后才能再添加。', ta: 'ஒரு கணக்கிற்கான அதிகபட்ச bot கள் உங்களிடம் உள்ளன. மற்றொன்றைச் சேர்க்க ஒன்றைத் துண்டிக்கவும்.' },
  works: { en: 'Working', ms: 'Berfungsi', zh: '运行正常', ta: 'செயல்படுகிறது' },
  bad: { en: 'Needs attention', ms: 'Perlu perhatian', zh: '需要处理', ta: 'கவனம் தேவை' },
  check: { en: 'Checking...', ms: 'Menyemak...', zh: '检查中...', ta: 'சரிபார்க்கிறது...' },
  set: { en: 'Settings', ms: 'Tetapan', zh: '设置', ta: 'அமைப்புகள்' },
  welcome: { en: 'Welcome message', ms: 'Mesej alu-aluan', zh: '欢迎消息', ta: 'வரவேற்புச் செய்தி' },
  help: { en: 'Help message', ms: 'Mesej bantuan', zh: '帮助消息', ta: 'உதவிச் செய்தி' },
  same: { en: 'Empty: the same as your first bot', ms: 'Kosong: sama seperti bot pertama anda', zh: '留空：与第一个机器人相同', ta: 'காலி: உங்கள் முதல் bot போலவே' },
  lang: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  first: { en: 'Same as the first bot', ms: 'Sama seperti bot pertama', zh: '与第一个机器人相同', ta: 'முதல் bot போலவே' },
  auto: { en: "The customer's language", ms: 'Bahasa pelanggan', zh: '客户的语言', ta: 'வாடிக்கையாளரின் மொழி' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  saving: { en: 'Saving...', ms: 'Menyimpan...', zh: '保存中...', ta: 'சேமிக்கிறது...' },
  saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
  off: { en: 'Disconnect', ms: 'Putuskan sambungan', zh: '断开连接', ta: 'துண்டி' },
  offT: { en: 'Disconnect @{bot}?', ms: 'Putuskan sambungan @{bot}?', zh: '断开 @{bot}？', ta: '@{bot} ஐத் துண்டிக்கவா?' },
  offP: { en: 'Customers who write to it get no answer any more. If they are waiting for a reply, it comes from your first bot, which they must have opened.', ms: 'Pelanggan yang menulis kepadanya tidak lagi mendapat jawapan. Jika mereka menunggu balasan, ia datang daripada bot pertama anda, yang perlu mereka buka dahulu.', zh: '客户再给它发消息将得不到回复。等待回复的客户会从您的第一个机器人收到，但他们必须先打开过它。', ta: 'அதற்கு எழுதும் வாடிக்கையாளர்களுக்கு இனி பதில் கிடைக்காது. பதிலுக்குக் காத்திருப்பவர்களுக்கு அது உங்கள் முதல் bot இலிருந்து வரும்; அவர்கள் அதைத் திறந்திருக்க வேண்டும்.' },
  gone: { en: 'Bot disconnected.', ms: 'Bot diputuskan.', zh: '机器人已断开。', ta: 'Bot துண்டிக்கப்பட்டது.' },
  renew: { en: 'Get a new token', ms: 'Dapatkan token baharu', zh: '更换令牌', ta: 'புதிய token பெறு' },
  renewP: { en: 'The old token stops working at once. LARIS uses the new one by itself, and customers notice nothing.', ms: 'Token lama terus berhenti berfungsi. LARIS menggunakan token baharu dengan sendiri, dan pelanggan tidak perasan apa-apa.', zh: '旧令牌会立即失效。LARIS 会自动使用新令牌，客户不会察觉。', ta: 'பழைய token உடனே செயலிழக்கும். LARIS புதியதைத் தானாகப் பயன்படுத்தும், வாடிக்கையாளர்களுக்கு எதுவும் தெரியாது.' },
  renewed: { en: 'The bot has a new token.', ms: 'Bot mempunyai token baharu.', zh: '机器人已更换令牌。', ta: 'Bot க்குப் புதிய token கிடைத்தது.' },
  add: { en: 'Add a bot', ms: 'Tambah bot', zh: '添加机器人', ta: 'Bot ஐச் சேர்' },
  added: { en: 'Bot connected.', ms: 'Bot disambungkan.', zh: '机器人已连接。', ta: 'Bot இணைக்கப்பட்டது.' },
  tg: { en: 'Create a bot in Telegram', ms: 'Cipta bot dalam Telegram', zh: '在 Telegram 中创建机器人', ta: 'Telegram இல் bot ஐ உருவாக்கு' },
  opens: { en: '(opens Telegram)', ms: '(membuka Telegram)', zh: '（打开 Telegram）', ta: '(Telegram ஐத் திறக்கும்)' },
  how: { en: 'The LARIS bot makes it for you: press Start there, then the button, and confirm the name. This page connects it by itself.', ms: 'Bot LARIS menciptanya untuk anda: tekan Start di sana, kemudian butangnya, dan sahkan nama. Halaman ini menyambungkannya sendiri.', zh: 'LARIS 机器人会帮您创建：在那里点 Start，再点按钮并确认名称。本页会自动连接。', ta: 'LARIS bot உங்களுக்காக உருவாக்கும்: அங்கே Start ஐ அழுத்தி, பின் பொத்தானை அழுத்தி, பெயரை உறுதிப்படுத்தவும். இந்தப் பக்கம் தானாக இணைக்கும்.' },
  private: { en: "Customers' messages go from Telegram straight to your server, never through LARIS. Because the LARIS bot makes this bot, Telegram also lets it replace the bot's token. If you do not want that, use BotFather instead.", ms: 'Mesej pelanggan pergi terus dari Telegram ke pelayan anda, tidak pernah melalui LARIS. Kerana bot LARIS mencipta bot ini, Telegram juga membenarkannya menggantikan token bot itu. Jika anda tidak mahu, guna BotFather.', zh: '客户的消息从 Telegram 直接到您的服务器，绝不经过 LARIS。由于此机器人由 LARIS 机器人创建，Telegram 也允许它更换该机器人的令牌。如不希望如此，请改用 BotFather。', ta: 'வாடிக்கையாளர் செய்திகள் Telegram இலிருந்து நேராக உங்கள் சேவையகத்திற்குச் செல்லும், LARIS வழியாக அல்ல. இந்த bot ஐ LARIS bot உருவாக்குவதால், அதன் token ஐ மாற்றவும் Telegram அனுமதிக்கும். அது வேண்டாம் என்றால் BotFather ஐப் பயன்படுத்தவும்.' },
  wait: { en: 'Waiting for you in Telegram...', ms: 'Menunggu anda di Telegram...', zh: '正在等待您在 Telegram 中操作...', ta: 'Telegram இல் உங்களுக்காகக் காத்திருக்கிறது...' },
  again: { en: 'Open it again', ms: 'Buka semula', zh: '再次打开', ta: 'மீண்டும் திற' },
  stop: { en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து செய்' },
  token: { en: 'Or paste the token of a bot from BotFather', ms: 'Atau tampal token bot daripada BotFather', zh: '或粘贴来自 BotFather 的机器人令牌', ta: 'அல்லது BotFather இலிருந்து ஒரு bot இன் token ஐ ஒட்டவும்' },
  connect: { en: 'Connect bot', ms: 'Sambungkan bot', zh: '连接机器人', ta: 'Bot ஐ இணை' },
} satisfies Record<string, Text>
const LANGS = [['en', 'English'], ['ms', 'Bahasa Melayu'], ['zh', '中文'], ['ta', 'தமிழ்']]

// An own server (LARIS Enterprise): the LARIS bot on larisniaga.com makes the bot, and this server fetches it (src/own_bots.py).
export function CreateHere({ onDone }: { onDone: () => void }) {
  useLang()
  const [x, setX] = useState<{ link: string; code: string }>()
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const start = async () => {
    if (busy) return
    const w = window.open('', '_blank')  // opened by the press itself, or the browser blocks it
    if (w) w.opener = null
    setErr(''); setBusy(true)
    try { const r = await api<{ link: string; code: string }>('POST', '/settings/telegram/create'); setX(r); if (w) w.location.href = r.link }
    catch (e) { w?.close(); setErr(msg(e)) }
    finally { setBusy(false) }
  }
  useEffect(() => {
    if (!x) return
    let live = true, to = 0
    const ask = async () => {
      try {
        if ((await api<{ done: boolean }>('POST', '/settings/telegram/created', { code: x.code })).done) { if (live) { setX(undefined); onDone() } return }
      } catch (e) { if (live && !(e instanceof ApiError && (e.status === 503 || e.status === 0))) { setX(undefined); setErr(msg(e)); return } }
      if (live) to = window.setTimeout(() => void ask(), 3000)
    }
    to = window.setTimeout(() => void ask(), 3000)
    return () => { live = false; clearTimeout(to) }
  }, [x]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="grid gap-2">
      <p className="text-sm">{t(W.how)}</p>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn btn-primary" aria-disabled={busy || !!x || undefined} onClick={() => { if (!x) void start() }}>{t(W.tg)}<span className="sr-only"> {t(W.opens)}</span></button>
        {x && <><span role="status" className="text-sm text-muted">{t(W.wait)} <a className="link" href={x.link} target="_blank" rel="noopener noreferrer">{t(W.again)}</a></span><button type="button" className="btn" onClick={() => setX(undefined)}>{t(W.stop)}</button></>}
      </div>
      <p className="text-sm text-muted">{t(W.private)}</p>
      {err && <p role="alert" className="text-sm text-warn">{err}</p>}
    </div>
  )
}

function One({ b, renewable, onChange }: { b: OneBot; renewable: boolean; onChange: (x: Bots, done: Text) => void }) {
  const [f, setF] = useState({ welcome: b.welcome ?? '', help: b.help ?? '', language: b.language ?? '' })
  const [ask, setAsk] = useState<'off' | 'renew' | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const url = `/settings/telegram/bots/${b.bot_id}`
  const run = async (method: 'POST' | 'DELETE', path: string, body: unknown, done: Text) => {
    if (busy) return
    setAsk(null); setErr(''); setBusy(true)
    try { onChange(await api<Bots>(method, path, body), done) } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  const text = (k: 'welcome' | 'help', max: number) => (
    <label className="flex flex-col gap-1 text-sm font-semibold">{t(W[k])}
      <textarea className="input w-full py-2 font-normal" rows={3} maxLength={max} value={f[k]} placeholder={t(W.same)} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)
  return (
    <li className="grid gap-2 py-3">
      <p className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{b.name || b.username}</span>
        <a className="link" href={`https://t.me/${b.username}`} target="_blank" rel="noreferrer">@{b.username}<span className="sr-only"> {t(W.opens)}</span></a>
        <span className={b.webhook_ok === false ? 'badge badge-warn' : 'badge'}>{t(b.webhook_ok === null ? W.check : b.webhook_ok ? W.works : W.bad)}</span>
      </p>
      {b.webhook_ok === false && b.last_error && <p className="text-sm text-warn">{b.last_error}</p>}
      <details><summary className="min-h-11 cursor-pointer content-center text-sm font-semibold">{t(W.set)}<span className="sr-only"> @{b.username}</span></summary>
        <form className="mt-2 grid gap-3" onSubmit={e => { e.preventDefault(); void run('POST', url, { ...f, language: f.language || null }, W.saved) }}>
          {text('welcome', 600)}{text('help', 1000)}
          <label className="flex flex-col gap-1 text-sm font-semibold">{t(W.lang)}
            <select className="input font-normal" value={f.language} onChange={e => setF({ ...f, language: e.target.value })}>
              <option value="">{t(W.first)}</option><option value="auto">{t(W.auto)}</option>{LANGS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{t(busy ? W.saving : W.save)}</button>
            {renewable && <button type="button" className="btn" onClick={() => setAsk('renew')}>{t(W.renew)}</button>}
            <button type="button" className="btn" onClick={() => setAsk('off')}>{t(W.off)}</button>
          </div>
        </form>
      </details>
      {err && <p role="alert" className="text-sm text-warn">{err}</p>}
      <ConfirmDialog open={ask === 'off'} danger title={t(W.offT).replace('{bot}', b.username)} body={t(W.offP)} confirmLabel={t(W.off)} onCancel={() => setAsk(null)} onConfirm={() => void run('DELETE', url, undefined, W.gone)} />
      <ConfirmDialog open={ask === 'renew'} title={`${t(W.renew)}: @${b.username}`} body={t(W.renewP)} confirmLabel={t(W.renew)} onCancel={() => setAsk(null)} onConfirm={() => void run('POST', `${url}/new-token`, undefined, W.renewed)} />
    </li>
  )
}

// Settings > Channels: the bots beside the first one (an Enterprise account may have 10 in all).
export function MoreBots({ bots, renewable, createLink, createHere, reload }: { bots: Bots; renewable: boolean; createLink: string | null; createHere: boolean; reload: () => void }) {
  useLang()
  const [token, setToken] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [waiting, setWaiting] = useState(0)  // how many there were when Telegram was opened
  const toast = useToast()
  const n = bots.more.length + 1
  const done = (_: Bots, text: Text) => { toast(t(text)); reload() }
  useLookAgain(reload, waiting ? 4000 : 0)
  useEffect(() => { if (waiting && n > waiting) { setWaiting(0); toast(t(W.added)) } }, [waiting, n]) // eslint-disable-line react-hooks/exhaustive-deps
  const add = async () => {
    if (busy || !token.trim()) return
    setErr(''); setBusy(true)
    try { const x = await api<Bots>('POST', '/settings/telegram/bots', { token: token.trim() }); setToken(''); done(x, W.added) } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  return (
    <section className="card mt-8 max-w-xl" aria-labelledby="tgm">
      <h2 id="tgm" className="flex flex-wrap items-center gap-2 text-md font-semibold">{t(W.title)} <span className="badge">{t(W.count).replace('{n}', String(n)).replace('{most}', String(bots.most))}</span></h2>
      <p className="mb-2 text-sm text-muted">{t(W.about)}</p>
      {bots.more.length > 0 && <ul className="divide-y divide-hairline">{bots.more.map(b => <One key={b.bot_id} b={b} renewable={renewable} onChange={done} />)}</ul>}
      {n >= bots.most ? <p className="text-sm text-muted">{t(W.full)}</p> : (
        <details className="border-t border-hairline pt-2" open={bots.more.length === 0 || undefined}><summary className="min-h-11 cursor-pointer content-center text-sm font-semibold">{t(W.add)}</summary>
          <div className="mt-2 grid gap-4">
            {createHere && <CreateHere onDone={() => { toast(t(W.added)); reload() }} />}
            {createLink && <div className="flex flex-wrap items-center gap-3">
              <a className="btn btn-primary" href={createLink} target="_blank" rel="noopener noreferrer" onClick={() => setWaiting(n)}>{t(W.tg)}<span className="sr-only"> {t(W.opens)}</span></a>
              {waiting > 0 && <><span role="status" className="text-sm text-muted">{t(W.wait)}</span><button type="button" className="btn" onClick={() => setWaiting(0)}>{t(W.stop)}</button></>}</div>}
            <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void add() }}>
              <label className="flex flex-col gap-1 text-sm font-semibold">{t(W.token)}
                <input className="input font-normal" type="password" autoComplete="off" spellCheck={false} value={token} aria-invalid={!!err || undefined} aria-describedby={err ? 'tgm-err' : undefined} onChange={e => { setToken(e.target.value); setErr('') }} /></label>
              <div><button type="submit" className="btn" aria-disabled={busy || !token.trim() || undefined}>{t(W.connect)}</button></div>
              {err && <p id="tgm-err" role="alert" className="text-sm text-warn">{err}</p>}
            </form>
          </div>
        </details>)}
    </section>
  )
}
