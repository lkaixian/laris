import { useState } from 'react'
import { api } from './api'
import { clawAdd, CLAW, CODEX, codexAdd, EndsAfter, FRESH, LimitsFields, READS, ReadsFields, SOURCES, TOOLS } from './aiLimits'
import type { Limits } from './aiLimits'
import { useToast } from './Toast'
import { Async, msg } from './ui'
import type { useFetch } from './ui'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's AI tools and keys: how to connect one, and what each may do (src/api/ai_connect.py, src/api/public_api.py).
export interface Key {
  id: string; name: string; key_prefix: string; created_at: string; last_used_at: string | null; revoked: boolean; mcp_role: string | null
  linked: boolean; tools: string[] | null; sources: string[] | null; reads?: string[] | null; note: string | null; paused: boolean; expires_at: string | null; expired: boolean; allowed_by: string | null
}
export type Keys = ReturnType<typeof useFetch<Key[]>>
export const isAi = (k: Key) => k.linked || !!k.mcp_role

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('AI tools', 'Alat AI', 'AI 工具', 'AI கருவிகள்'),
  p: x('Let an AI tool look things up in LARIS and work out prices. It cannot send or approve a quote or a message. If you allow it, it can also suggest a new look for your papers, which you accept or refuse, and work on your website.', 'Benarkan alat AI mencari maklumat dalam LARIS dan mengira harga. Ia tidak boleh menghantar atau meluluskan sebut harga atau mesej. Jika anda benarkan, ia juga boleh mencadangkan rupa baharu untuk dokumen anda, yang anda terima atau tolak, dan mengusahakan laman web anda.', '让 AI 工具在 LARIS 中查询资料并计算价格。它不能发送或批准报价和消息。若您允许，它还可以为单据建议新样式，由您决定是否采用，也可以制作您的网站。', 'AI கருவி LARIS இல் தகவல்களைத் தேடி விலை கணக்கிட அனுமதிக்கவும். அது மேற்கோளையோ செய்தியையோ அனுப்பவோ அங்கீகரிக்கவோ முடியாது. நீங்கள் அனுமதித்தால் உங்கள் ஆவணங்களுக்குப் புதிய தோற்றத்தையும் பரிந்துரைக்கும்; ஏற்பதும் மறுப்பதும் நீங்களே. உங்கள் இணையதளத்திலும் பணிபுரியும்.'),
  addr: x('Address to give your AI tool', 'Alamat untuk diberikan kepada alat AI anda', '提供给 AI 工具的地址', 'உங்கள் AI கருவிக்குக் கொடுக்க வேண்டிய முகவரி'),
  cmd: x('Run this once', 'Jalankan ini sekali', '运行一次此命令', 'இதை ஒருமுறை இயக்கவும்'),
  file: x('Add this to .gemini/config/mcp_config.json in your home folder', 'Tambah ini dalam .gemini/config/mcp_config.json di folder rumah anda', '加入主文件夹中的 .gemini/config/mcp_config.json', 'முகப்புக் கோப்புறையில் .gemini/config/mcp_config.json இல் சேர்க்கவும்'),
  which: x('Your AI tool', 'Alat AI anda', '您的 AI 工具', 'உங்கள் AI கருவி'), other: x('Another tool', 'Alat lain', '其他工具', 'மற்றொரு கருவி'),
  claude: x('In Claude, open the settings for connectors, add a custom connector and paste the address. Then sign in here and press Allow.', 'Dalam Claude, buka tetapan penyambung, tambah penyambung tersuai dan tampal alamat ini. Kemudian log masuk di sini dan tekan Benarkan.', '在 Claude 中打开连接器设置，添加自定义连接器并粘贴此地址。然后在这里登录并点击“允许”。', 'Claude இல் இணைப்பிகளின் அமைப்புகளைத் திறந்து, தனிப்பயன் இணைப்பியைச் சேர்த்து முகவரியை ஒட்டவும். பின் இங்கே உள்நுழைந்து அனுமதி என்பதை அழுத்தவும்.'),
  code: x('Then type /mcp in Claude Code, choose laris and Authenticate. Your browser opens here: sign in and press Allow.', 'Kemudian taip /mcp dalam Claude Code, pilih laris dan Authenticate. Pelayar anda dibuka di sini: log masuk dan tekan Benarkan.', '然后在 Claude Code 中输入 /mcp，选择 laris 和 Authenticate。浏览器会打开此处：登录并点击“允许”。', 'பின் Claude Code இல் /mcp என்று தட்டச்சு செய்து, laris, Authenticate ஐத் தேர்ந்தெடுக்கவும். உலாவி இங்கே திறக்கும்: உள்நுழைந்து அனுமதி என்பதை அழுத்தவும்.'),
  anti: x('Then open MCP Servers in Antigravity, choose laris and Authenticate. Sign in here, press Allow, and copy the code it shows back into Antigravity.', 'Kemudian buka MCP Servers dalam Antigravity, pilih laris dan Authenticate. Log masuk di sini, tekan Benarkan, dan salin kod yang dipaparkan ke dalam Antigravity.', '然后在 Antigravity 中打开 MCP Servers，选择 laris 和 Authenticate。在这里登录，点击“允许”，再把显示的代码复制回 Antigravity。', 'பின் Antigravity இல் MCP Servers ஐத் திறந்து, laris, Authenticate ஐத் தேர்ந்தெடுக்கவும். இங்கே உள்நுழைந்து, அனுமதி என்பதை அழுத்தி, காட்டும் குறியீட்டை Antigravity இல் நகலெடுக்கவும்.'),
  any: x('Add it as a remote MCP server. The tool opens your browser here: sign in and press Allow. If it cannot open a browser, create a key below and tick that it is for an AI tool.', 'Tambahnya sebagai pelayan MCP jauh. Alat itu membuka pelayar anda di sini: log masuk dan tekan Benarkan. Jika ia tidak boleh membuka pelayar, cipta kunci di bawah dan tandakan bahawa ia untuk alat AI.', '将它添加为远程 MCP 服务器。工具会在浏览器中打开此处：登录并点击“允许”。如果它无法打开浏览器，请在下方创建密钥并勾选用于 AI 工具。', 'இதைத் தொலை MCP சேவையகமாகச் சேர்க்கவும். கருவி உலாவியை இங்கே திறக்கும்: உள்நுழைந்து அனுமதி என்பதை அழுத்தவும். உலாவியைத் திறக்க முடியாவிட்டால், கீழே விசையை உருவாக்கி AI கருவிக்கானது என்று குறிக்கவும்.'),
  multi: x('More than one business? Press "Allow, then add another business" and sign in to the next one. The tool then asks which business you mean.', 'Lebih daripada satu perniagaan? Tekan "Benarkan, kemudian tambah perniagaan lain" dan log masuk ke perniagaan seterusnya. Alat itu akan bertanya perniagaan yang mana.', '有多家企业？点击“允许，然后添加另一家企业”并登录下一家。之后工具会询问您指的是哪家企业。', 'ஒன்றுக்கு மேற்பட்ட வணிகங்களா? "அனுமதித்து, மற்றொரு வணிகத்தைச் சேர்" என்பதை அழுத்தி அடுத்ததில் உள்நுழையவும். எந்த வணிகம் என்று கருவி கேட்கும்.'),
  copy: x('Copy', 'Salin', '复制', 'நகலெடு'), copied: x('Copied.', 'Disalin.', '已复制。', 'நகலெடுக்கப்பட்டது.'),
  noCopy: x('Your browser did not allow copying. Select the text instead.', 'Pelayar anda tidak membenarkan salinan. Pilih teks itu.', '浏览器不允许复制，请手动选取文字。', 'உலாவி நகலெடுக்க அனுமதிக்கவில்லை. உரையைத் தேர்ந்தெடுக்கவும்.'),
  none: x('No AI tool is connected yet.', 'Belum ada alat AI yang disambungkan.', '尚未连接任何 AI 工具。', 'இன்னும் எந்த AI கருவியும் இணைக்கப்படவில்லை.'), noneH: x('Follow the steps above. It appears here once you press Allow.', 'Ikut langkah di atas. Ia muncul di sini selepas anda menekan Benarkan.', '按照上述步骤操作。点击“允许”后会显示在这里。', 'மேலே உள்ள படிகளைப் பின்பற்றவும். அனுமதி அழுத்தியதும் இங்கே தோன்றும்.'),
  by: x('Allowed by {0} on {1}.', 'Dibenarkan oleh {0} pada {1}.', '由 {0} 于 {1} 允许。', '{1} அன்று {0} அனுமதித்தார்.'), made: x('Created {1}.', 'Dicipta {1}.', '创建于 {1}。', '{1} அன்று உருவாக்கப்பட்டது.'),
  used: x('Last used {0}.', 'Terakhir digunakan {0}.', '最后使用于 {0}。', 'கடைசியாக {0} அன்று பயன்படுத்தப்பட்டது.'), unused: x('Not used yet.', 'Belum digunakan.', '尚未使用。', 'இன்னும் பயன்படுத்தப்படவில்லை.'),
  ends: x('Stops on {0}.', 'Berhenti pada {0}.', '将于 {0} 停止。', '{0} அன்று நிற்கும்.'),
  on: x('On', 'Aktif', '已启用', 'இயங்குகிறது'), paused: x('Paused', 'Dijeda', '已暂停', 'இடைநிறுத்தப்பட்டது'), ended: x('Ended', 'Tamat', '已到期', 'முடிந்தது'), off: x('Stopped', 'Dihentikan', '已停止', 'நிறுத்தப்பட்டது'),
  key: x('copied key, acts as {0}', 'kunci disalin, bertindak sebagai {0}', '复制的密钥，角色为 {0}', 'நகலெடுத்த விசை, {0} ஆகச் செயல்படும்'),
  change: x('Change', 'Ubah', '更改', 'மாற்று'), pause: x('Pause', 'Jeda', '暂停', 'இடைநிறுத்து'), resume: x('Resume', 'Sambung semula', '恢复', 'மீண்டும் தொடங்கு'), stop: x('Stop for good', 'Hentikan terus', '永久停止', 'நிரந்தரமாக நிறுத்து'),
  sure: x('Stop {0}? It loses access at once and must be connected again to come back.', 'Hentikan {0}? Ia hilang akses serta-merta dan mesti disambungkan semula.', '停止 {0}？它会立即失去访问权限，需要重新连接才能恢复。', '{0} ஐ நிறுத்தவா? உடனே அணுகலை இழக்கும்; மீண்டும் வர புதிதாக இணைக்க வேண்டும்.'),
  yes: x('Yes, stop it', 'Ya, hentikan', '是，停止', 'ஆம், நிறுத்து'), cancel: x('Cancel', 'Batal', '取消', 'ரத்து செய்'), save: x('Save changes', 'Simpan perubahan', '保存更改', 'மாற்றங்களைச் சேமி'),
  saved: x('{0} saved.', '{0} disimpan.', '{0} 已保存。', '{0} சேமிக்கப்பட்டது.'), stopped: x('{0} stopped.', '{0} dihentikan.', '{0} 已停止。', '{0} நிறுத்தப்பட்டது.'),
  name: x('Name', 'Nama', '名称', 'பெயர்'), one: x('Leave at least one thing it can do, or pause it instead.', 'Tinggalkan sekurang-kurangnya satu perkara, atau jedakan sahaja.', '请至少保留一项功能，或改为暂停。', 'குறைந்தது ஒன்றையாவது விடவும், அல்லது இடைநிறுத்தவும்.'),
  role: x('It still sees only what its role may see.', 'Ia masih hanya nampak apa yang boleh dilihat oleh peranannya.', '它仍然只能看到其角色可见的内容。', 'அதன் பங்கு பார்க்கக்கூடியதை மட்டுமே இன்னும் பார்க்கும்.'),
  old: x('Show stopped ones', 'Tunjuk yang telah dihentikan', '显示已停止的', 'நிறுத்தப்பட்டவற்றைக் காட்டு'),
}
const day = (s: string) => new Date(s).toLocaleDateString(locale())

export function Copy({ label, text }: { label: string; text: string }) {
  const toast = useToast()
  return (
    <div className="grid gap-1"><span className="text-sm font-semibold">{label}</span>
      <div className="flex flex-wrap items-start gap-2">
        <pre className="input m-0 h-auto min-w-0 py-2 max-w-full flex-1 basis-64 overflow-x-auto whitespace-pre-wrap break-all font-mono text-sm" tabIndex={0}>{text}</pre>
        <button type="button" className="btn" onClick={() => navigator.clipboard.writeText(text).then(() => toast(t(S.copied)), () => toast.error(t(S.noCopy)))}>{t(S.copy)}<span className="sr-only"> {label}</span></button>
      </div></div>)
}

/** One AI tool or key: its state, its limits, and changing them. */
export function KeyCard({ k, reload }: { k: Key; reload: () => void }) {
  const toast = useToast()
  const [open, setOpen] = useState<'edit' | 'stop'>()
  const [v, setV] = useState<Limits>(FRESH)
  const [name, setName] = useState('')
  const [reads, setReads] = useState<string[]>([])
  const [err, setErr] = useState('')
  const ai = isAi(k)
  const send = async (body?: object, ok = S.saved) => {
    setErr('')
    try { await api(body ? 'PATCH' : 'DELETE', `/settings/api-keys/${k.id}`, body); toast(t(ok).replace('{0}', k.name)); setOpen(undefined); reload() } catch (e) { setErr(msg(e)) }
  }
  const edit = () => { setName(k.name); setReads(k.reads ?? []); setV({ tools: k.tools ?? FRESH.tools, sources: k.sources ?? SOURCES.map(x => x[0]), days: -1, note: k.note ?? '' }); setErr(''); setOpen(open === 'edit' ? undefined : 'edit') }
  const save = () => {
    if (ai && !v.tools.length) return setErr(t(S.one))
    void send({ name, ...(v.days >= 0 ? { days: v.days } : {}), ...(ai ? { tools: v.tools, sources: v.sources, note: v.note } : { reads }) })
  }
  const state = k.revoked ? S.off : k.expired ? S.ended : k.paused ? S.paused : S.on
  const words = (all: [string, Text][], has: string[] | null) => all.filter(([id]) => !has || has.includes(id)).map(([, l]) => t(l)).join(', ')
  return (
    <li className="card min-w-0">
      <p className="flex flex-wrap items-center gap-2"><span className="min-w-0 break-words font-semibold">{k.name}</span><span className={`badge ${state === S.on ? '' : 'text-warn'}`}>{t(state)}</span>
        {k.mcp_role && <span className="text-sm text-muted">{t(S.key).replace('{0}', k.mcp_role)}</span>}</p>
      {k.key_prefix && <p className="break-all font-mono text-sm">{k.key_prefix}...</p>}
      {ai && !k.revoked && <p className="mt-1 text-sm">{words(TOOLS, k.tools ?? FRESH.tools)}{(!k.tools || k.tools.includes('search')) && <><br />{t(x('Searches', 'Mencari dalam', '搜索', 'தேடுவது'))}: {words(SOURCES, k.sources) || t(x('nothing', 'tiada', '无', 'எதுவுமில்லை'))}</>}</p>}
      {!ai && !k.revoked && <p className="mt-1 text-sm">{t(x('Reads', 'Membaca', '读取', 'படிப்பது'))}: {[t(x('prices', 'harga', '价格', 'விலைகள்')), words(READS, k.reads ?? [])].filter(Boolean).join(', ')}</p>}
      <p className="text-sm text-muted">{t(k.linked && k.allowed_by ? S.by : S.made).replace('{0}', k.allowed_by ?? '').replace('{1}', day(k.created_at))} {k.last_used_at ? t(S.used).replace('{0}', day(k.last_used_at)) : t(S.unused)}{k.expires_at && !k.revoked && !k.expired && ` ${t(S.ends).replace('{0}', day(k.expires_at))}`}</p>
      {!k.revoked && open !== 'stop' && <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" className="btn" aria-expanded={open === 'edit'} onClick={edit}>{t(S.change)}<span className="sr-only"> {k.name}</span></button>
        <button type="button" className="btn" onClick={() => void send({ paused: !k.paused })}>{t(k.paused ? S.resume : S.pause)}<span className="sr-only"> {k.name}</span></button>
        <button type="button" className="btn" onClick={() => { setErr(''); setOpen('stop') }}>{t(S.stop)}<span className="sr-only"> {k.name}</span></button></div>}
      {open === 'stop' && <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label={k.name}>
        <span className="text-sm font-semibold">{t(S.sure).replace('{0}', k.name)}</span>
        <button type="button" className="btn btn-danger" autoFocus onClick={() => void send(undefined, S.stopped)}>{t(S.yes)}<span className="sr-only"> {k.name}</span></button>
        <button type="button" className="btn" onClick={() => setOpen(undefined)}>{t(S.cancel)}</button></div>}
      {open === 'edit' && <form className="mt-3 grid gap-4 border-t border-soft pt-3" onSubmit={e => { e.preventDefault(); save() }}>
        <label className="grid max-w-sm gap-1 text-sm font-semibold">{t(S.name)}<input className="input font-normal" required maxLength={60} value={name} onChange={e => setName(e.target.value)} /></label>
        {ai ? <LimitsFields v={v} set={setV} changing /> : <><ReadsFields v={reads} set={setReads} /><EndsAfter days={v.days} set={days => setV({ ...v, days })} changing /></>}
        {k.mcp_role && <p className="text-sm text-muted">{t(S.role)}</p>}
        <div className="flex flex-wrap gap-2"><button type="submit" className="btn btn-primary">{t(S.save)}</button><button type="button" className="btn" onClick={() => setOpen(undefined)}>{t(S.cancel)}</button></div>
      </form>}
      {err && <p role="alert" className="mt-2 text-sm text-warn">{err}</p>}
    </li>)
}

export function KeyList({ s, list, none, hint, guide }: { s: Keys; list: Key[]; none: string; hint: string; guide?: string }) {
  const [old, setOld] = useState(false)
  const shown = list.filter(k => old || !k.revoked)
  return (
    <Async s={s} rows={2} empty={!list.length} emptyText={none} emptyHint={hint}>
      {list.some(k => k.revoked) && <label className="mb-2 flex min-h-11 items-center gap-2"><input type="checkbox" checked={old} onChange={e => setOld(e.target.checked)} />{t(S.old)}</label>}
      <ul className="grid gap-2" data-guide={guide}>{shown.map(k => <KeyCard key={k.id} k={k} reload={s.reload} />)}</ul>
    </Async>)
}

export function AiTools({ s }: { s: Keys }) {
  useLang()
  const [at, setAt] = useState(0)
  const url = `${location.origin}/api/mcp`
  const how: [string, string, string, Text][] = [
    ['Claude', t(S.addr), url, S.claude],
    ['Claude Code', t(S.cmd), `claude mcp add --transport http --scope user laris ${url}`, S.code],
    ['Antigravity', t(S.file), `{ "mcpServers": { "laris": { "serverUrl": "${url}" } } }`, S.anti],
    ['Codex', t(S.cmd), codexAdd(url), CODEX],
    ['OpenClaw', t(S.cmd), clawAdd(url), CLAW],
    [t(S.other), t(S.addr), url, S.any]]
  const [, label, text, then] = how[at]
  return (
    <section className="mb-6" aria-labelledby="ai-tools">
      <h2 id="ai-tools" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="mb-3 mt-1 text-sm text-muted">{t(S.p)}</p>
      <div className="card mb-3 grid gap-3" data-guide="api-ai">
        <div className="flex flex-wrap gap-2" role="group" aria-label={t(S.which)}>
          {how.map(([n], i) => <button key={n} type="button" className={`btn ${at === i ? 'btn-primary' : ''}`} aria-pressed={at === i} onClick={() => setAt(i)}>{n}</button>)}</div>
        <Copy label={label} text={text} />
        <p className="text-sm">{t(then)}</p>
        <p className="text-sm text-muted">{t(S.multi)}</p>
      </div>
      <KeyList s={s} list={(s.data ?? []).filter(isAi)} none={t(S.none)} hint={t(S.noneH)} guide="api-ai-list" />
    </section>)
}
