import { useState } from 'react'
import { api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's own commands for their AI tools (src/api/ai_commands.py): kept in LARIS, so every connected tool has a change at once.
interface Command { id: string; name: string; description: string; body: string; asks: string[] }
type Draft = Pick<Command, 'name' | 'description' | 'body'> & { id?: string }

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('Your own commands', 'Arahan anda sendiri', '您自己的命令', 'உங்கள் சொந்தக் கட்டளைகள்'),
  p: x('Give your AI tools ready-made jobs. In Claude Code type / and the name; other tools list them under prompts. A change here reaches every connected tool, with nothing to install again.', 'Beri alat AI anda tugas siap pakai. Dalam Claude Code taip / dan namanya; alat lain menyenaraikannya di bawah prompts. Perubahan di sini sampai ke setiap alat yang disambungkan, tanpa memasang semula.', '为您的 AI 工具准备现成的任务。在 Claude Code 中输入 / 和名称；其他工具会列在 prompts 下。在这里修改后，所有已连接的工具都会更新，无需重新安装。', 'உங்கள் AI கருவிகளுக்குத் தயாரான வேலைகளைக் கொடுங்கள். Claude Code இல் / மற்றும் பெயரைத் தட்டச்சு செய்யவும்; மற்ற கருவிகள் prompts இன் கீழ் காட்டும். இங்கே செய்யும் மாற்றம் இணைந்த எல்லாக் கருவிகளுக்கும் செல்லும்; மீண்டும் நிறுவ வேண்டாம்.'),
  none: x('No commands yet.', 'Belum ada arahan.', '还没有命令。', 'இன்னும் கட்டளைகள் இல்லை.'),
  noneH: x('Start from an example, or write your own.', 'Mulakan daripada contoh, atau tulis sendiri.', '从示例开始，或自己编写。', 'எடுத்துக்காட்டிலிருந்து தொடங்குங்கள், அல்லது சொந்தமாக எழுதுங்கள்.'),
  add: x('Write a command', 'Tulis arahan', '编写命令', 'கட்டளை எழுது'), from: x('Start from an example', 'Mulakan daripada contoh', '从示例开始', 'எடுத்துக்காட்டிலிருந்து தொடங்கு'),
  name: x('Name', 'Nama', '名称', 'பெயர்'), nameH: x('Small letters, numbers and hyphens, for example week-plan', 'Huruf kecil, nombor dan tanda sempang, contohnya week-plan', '小写字母、数字和连字符，例如 week-plan', 'சிறிய ஆங்கில எழுத்துகள், எண்கள், இடைக்கோடு; எ.கா. week-plan'),
  what: x('What it is for', 'Kegunaannya', '用途', 'எதற்காக'), body: x('What the tool should do', 'Apa yang alat patut lakukan', '工具应该做什么', 'கருவி என்ன செய்ய வேண்டும்'),
  bodyH: x('Put a word in curly brackets where you want to be asked, for example {product}.', 'Letak perkataan dalam kurungan kurawal di tempat anda mahu ditanya, contohnya {product}.', '在需要询问的地方写上花括号，例如 {product}。', 'கேட்கப்பட வேண்டிய இடத்தில் சுருள் அடைப்பில் சொல்லை இடவும், எ.கா. {product}.'),
  asks: x('Asks for', 'Bertanya', '会询问', 'கேட்பது'), change: x('Change', 'Ubah', '更改', 'மாற்று'), remove: x('Remove', 'Buang', '删除', 'நீக்கு'), save: x('Save command', 'Simpan arahan', '保存命令', 'கட்டளையைச் சேமி'), cancel: x('Cancel', 'Batal', '取消', 'ரத்து செய்'),
  saved: x('{0} saved.', '{0} disimpan.', '{0} 已保存。', '{0} சேமிக்கப்பட்டது.'), gone: x('{0} removed.', '{0} dibuang.', '{0} 已删除。', '{0} நீக்கப்பட்டது.'),
  sure: x('Remove {0}?', 'Buang {0}?', '删除 {0}？', '{0} ஐ நீக்கவா?'), yes: x('Yes, remove it', 'Ya, buang', '是，删除', 'ஆம், நீக்கு'),
}
// The words go to the AI tool as they stand here, so the examples are in the language the owner reads.
const EXAMPLES: [string, Text, Text][] = [
  ['week-plan', x('What is due this week', 'Apa yang perlu siap minggu ini', '本周到期的工作', 'இந்த வாரம் முடிக்க வேண்டியவை'), x('List my open orders in LARIS. Say what is late, what is due in the next 7 days, and what to start today. Keep it to ten lines.', 'Senaraikan pesanan saya yang belum siap dalam LARIS. Nyatakan yang lewat, yang perlu siap dalam 7 hari, dan apa yang patut dimulakan hari ini. Hadkan kepada sepuluh baris.', '列出我在 LARIS 中未完成的订单。说明哪些已逾期、哪些在 7 天内到期、今天应先做什么。不超过十行。', 'LARIS இல் உள்ள முடியாத ஆர்டர்களைப் பட்டியலிடு. தாமதமானவை, அடுத்த 7 நாட்களில் முடிக்க வேண்டியவை, இன்று தொடங்க வேண்டியவை எவை என்று சொல். பத்து வரிகளுக்குள் இருக்கட்டும்.')],
  ['price-reply', x('A price reply for a customer', 'Balasan harga untuk pelanggan', '给客户的报价回复', 'வாடிக்கையாளருக்கான விலைப் பதில்'), x('Work out the price of {quantity} x {product} with my LARIS price rules. Then write a short, friendly reply I can paste into WhatsApp. If LARIS has no price for it, say so and do not guess.', 'Kira harga {quantity} x {product} dengan peraturan harga LARIS saya. Kemudian tulis balasan ringkas dan mesra yang boleh saya tampal di WhatsApp. Jika LARIS tiada harganya, nyatakan dan jangan teka.', '用我的 LARIS 定价规则计算 {quantity} 个 {product} 的价格。然后写一段简短友好的回复，让我贴到 WhatsApp。如果 LARIS 没有价格，请说明，不要猜。', 'என் LARIS விலை விதிகளைக் கொண்டு {quantity} x {product} விலையைக் கணக்கிடு. பிறகு WhatsApp இல் ஒட்டக்கூடிய சுருக்கமான, நட்பான பதிலை எழுது. LARIS இல் விலை இல்லையென்றால் அதைச் சொல், ஊகிக்காதே.')],
  ['before-quote', x('What we quoted before', 'Apa yang pernah kita sebut harga', '以前的报价', 'முன்பு கொடுத்த மேற்கோள்கள்'), x('Search my LARIS quotes for {product}. Show the last five with date, quantity and price, and tell me how the price changed.', 'Cari sebut harga LARIS saya untuk {product}. Tunjukkan lima yang terakhir dengan tarikh, kuantiti dan harga, dan beritahu bagaimana harganya berubah.', '在我的 LARIS 报价单中搜索 {product}。列出最近五份的日期、数量和价格，并说明价格如何变化。', 'என் LARIS மேற்கோள்களில் {product} ஐத் தேடு. கடைசி ஐந்தின் தேதி, அளவு, விலையைக் காட்டி, விலை எப்படி மாறியது என்று சொல்.')],
]

export function AiCommands() {
  useLang()
  const s = useFetch<Command[]>('/settings/ai-commands')
  const toast = useToast()
  const [d, setD] = useState<Draft>()
  const [ask, setAsk] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const open = (v?: Draft) => { setErr(''); setAsk(''); setD(v) }
  const run = async (f: () => Promise<unknown>, said: Text, name: string) => {
    if (busy) return
    setBusy(true); setErr('')
    try { await f(); toast(t(said).replace('{0}', name)); open(); s.reload() } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  const save = (v: Draft) => run(() => api(v.id ? 'PUT' : 'POST', '/settings/ai-commands' + (v.id ? '/' + v.id : ''), { name: v.name, description: v.description, body: v.body }), S.saved, v.name)
  const have = (s.data ?? []).map(c => c.name), left = EXAMPLES.filter(([n]) => !have.includes(n))
  return (
    <section className="mb-6" aria-labelledby="ai-commands" data-guide="api-commands">
      <h2 id="ai-commands" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="mb-3 mt-1 text-sm text-muted">{t(S.p)}</p>
      <Async s={s} rows={1} empty={!s.data?.length} emptyText={t(S.none)} emptyHint={t(S.noneH)}>
        <ul className="grid gap-2">{s.data?.map(c => (
          <li key={c.id} className="card min-w-0">
            <p className="break-all font-mono font-semibold">/{c.name}</p>
            <p className="text-sm [overflow-wrap:anywhere]">{c.description}</p>
            {!!c.asks.length && <p className="text-sm text-muted">{t(S.asks)}: {c.asks.join(', ')}</p>}
            {ask === c.id
              ? <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label={c.name}><span className="text-sm font-semibold">{t(S.sure).replace('{0}', c.name)}</span>
                <button type="button" className="btn btn-danger" autoFocus onClick={() => void run(() => api('DELETE', `/settings/ai-commands/${c.id}`), S.gone, c.name)}>{t(S.yes)}<span className="sr-only"> {c.name}</span></button>
                <button type="button" className="btn" onClick={() => setAsk('')}>{t(S.cancel)}</button></div>
              : <div className="mt-3 flex flex-wrap gap-2">
                <button type="button" className="btn" onClick={() => open(c)}>{t(S.change)}<span className="sr-only"> {c.name}</span></button>
                <button type="button" className="btn" onClick={() => { open(); setAsk(c.id) }}>{t(S.remove)}<span className="sr-only"> {c.name}</span></button></div>}
          </li>))}</ul>
      </Async>
      {!d && !!s.data && <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" className="btn btn-primary" onClick={() => open({ name: '', description: '', body: '' })}>{t(S.add)}</button>
        {!!left.length && <><span className="text-sm text-muted">{t(S.from)}:</span>{left.map(([n, what, body]) => <button key={n} type="button" className="btn" onClick={() => open({ name: n, description: t(what), body: t(body) })}>{t(what)}</button>)}</>}
      </div>}
      {d && <div className="mt-3"><form className="card grid gap-3" onSubmit={e => { e.preventDefault(); void save(d) }}>
        <label className="grid max-w-sm gap-1 text-sm font-semibold">{t(S.name)}
          <input className="input font-normal" autoFocus required pattern="[a-z][a-z0-9\-]*" title={t(S.nameH)} maxLength={30} autoCapitalize="none" spellCheck={false} value={d.name} onChange={e => setD({ ...d, name: e.target.value })} />
          <span className="font-normal text-muted">{t(S.nameH)}</span></label>
        <label className="grid gap-1 text-sm font-semibold">{t(S.what)}<input className="input font-normal" required maxLength={200} value={d.description} onChange={e => setD({ ...d, description: e.target.value })} /></label>
        <label className="grid gap-1 text-sm font-semibold">{t(S.body)}<textarea className="input min-h-32 font-normal" required maxLength={4000} value={d.body} onChange={e => setD({ ...d, body: e.target.value })} />
          <span className="font-normal text-muted">{t(S.bodyH)}</span></label>
        <div className="flex flex-wrap gap-2"><button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{t(S.save)}</button><button type="button" className="btn" onClick={() => open()}>{t(S.cancel)}</button></div>
      </form></div>}
      {err && <p role="alert" className="mt-2 text-sm text-warn">{err}</p>}
    </section>)
}
