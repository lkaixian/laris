import { useRef, useState } from 'react'
import { api } from './api'
import { Async, PageHeader, useAction, ActionError, useFetch } from './ui'
import { UsageBars } from './AiActivity'
import { AiTools, KeyList, isAi } from './AiTools'
import type { Key, Keys as KeysOf } from './AiTools'
import { AiCommands } from './AiCommands'
import { ReadsFields } from './aiLimits'
import { t, useLang } from './i18n'

interface Usage { period: string; approved_quotes: number; quotes_sent: number; api_calls: number; free_allowance: number; over_allowance: boolean; note: string }

function UsageCard() {
  useLang()
  const s = useFetch<Usage>('/usage')
  const u = s.data
  return (
    <section className="mb-6" aria-labelledby="usage" data-guide="api-usage">
      <h2 id="usage" className="mb-2 text-lg font-semibold">{t({ en: 'Usage this month', ms: 'Penggunaan bulan ini', zh: '本月用量', ta: 'இந்த மாதப் பயன்பாடு' })}</h2>
      <Async s={s} empty={false} rows={2}>
        {u && <>
          <dl className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            {([[t({ en: 'Approved quotes', ms: 'Sebut harga diluluskan', zh: '已批准的报价', ta: 'அங்கீகரிக்கப்பட்ட மேற்கோள்கள்' }), t({ en: `${u.approved_quotes} of ${u.free_allowance} free`, ms: `${u.approved_quotes} daripada ${u.free_allowance} percuma`, zh: `${u.approved_quotes} / ${u.free_allowance} 免费`, ta: `${u.free_allowance} இலவசத்தில் ${u.approved_quotes}` })], [t({ en: 'Quotes sent', ms: 'Sebut harga dihantar', zh: '已发送的报价', ta: 'அனுப்பிய மேற்கோள்கள்' }), String(u.quotes_sent)], [t({ en: 'API calls', ms: 'Panggilan API', zh: 'API 调用', ta: 'API அழைப்புகள்' }), String(u.api_calls)]] as const).map(([k, v]) => (
              <div key={k} className="card"><dt className="text-sm text-muted">{k}</dt><dd className="text-lg font-semibold">{v}</dd></div>
            ))}
          </dl>
          <p className={`mt-2 ${u.over_allowance ? 'font-semibold text-warn' : 'text-sm'}`}>
            {u.over_allowance ? t({ en: `You are over the free allowance by ${u.approved_quotes - u.free_allowance} ${u.approved_quotes - u.free_allowance === 1 ? 'quote' : 'quotes'} this month.`, ms: `Anda melebihi had percuma sebanyak ${u.approved_quotes - u.free_allowance} sebut harga bulan ini.`, zh: `本月您已超出免费额度 ${u.approved_quotes - u.free_allowance} 份报价。`, ta: `இந்த மாதம் இலவச அளவை ${u.approved_quotes - u.free_allowance} மேற்கோள்கள் மீறியுள்ளீர்கள்.` })
              : t({ en: `You have ${u.free_allowance - u.approved_quotes} free ${u.free_allowance - u.approved_quotes === 1 ? 'quote' : 'quotes'} left this month.`, ms: `Anda ada ${u.free_allowance - u.approved_quotes} sebut harga percuma lagi bulan ini.`, zh: `本月您还剩 ${u.free_allowance - u.approved_quotes} 份免费报价。`, ta: `இந்த மாதம் உங்களுக்கு ${u.free_allowance - u.approved_quotes} இலவச மேற்கோள்கள் மீதமுள்ளன.` })}
          </p>
          <p className="text-sm text-muted">{t({ en: 'Shown for planning. LARIS does not bill anything yet.', ms: 'Untuk perancangan sahaja. LARIS belum mengenakan sebarang bayaran.', zh: '仅供规划参考。LARIS 目前不收取任何费用。', ta: 'திட்டமிடலுக்காக மட்டும். LARIS இன்னும் எதற்கும் கட்டணம் வசூலிப்பதில்லை.' })}</p>
        </>}
      </Async>
    </section>
  )
}

function Keys({ s }: { s: KeysOf }) {
  useLang()
  const [name, setName] = useState('')
  const [ai, setAi] = useState(false)
  const [reads, setReads] = useState<string[]>([])
  const [roleId, setRoleId] = useState('')
  const roles = useFetch<{ roles: { id: string; name: string; class: string }[] }>('/roles')
  const staffRoles = (roles.data?.roles ?? []).filter(x => x.class === 'staff')
  const [made, setMade] = useState<{ name: string; key: string }>()
  const [copied, setCopied] = useState('')
  const [err, setErr] = useState('')
  const add = useAction()
  const box = useRef<HTMLInputElement>(null)
  const create = () => {
    if (!name.trim()) return setErr(t({ en: 'Give the key a name, for example the program that will use it.', ms: 'Beri nama kepada kunci, contohnya program yang akan menggunakannya.', zh: '请为密钥命名，例如将使用它的程序名称。', ta: 'விசைக்கு ஒரு பெயர் கொடுங்கள், எடுத்துக்காட்டாக அதைப் பயன்படுத்தும் நிரல்.' }))
    if (ai && !roleId) return setErr(t({ en: 'Choose which role the AI tool acts as.', ms: 'Pilih peranan yang dilakonkan oleh alat AI.', zh: '请选择 AI 工具以哪个角色运行。', ta: 'AI கருவி எந்தப் பங்காகச் செயல்படும் என்பதைத் தேர்ந்தெடுக்கவும்.' }))
    setErr(''); setCopied('')
    add.run(async () => { const r = await api<{ name: string; key: string }>('POST', '/settings/api-keys', { name: name.trim(), ...(ai ? { mcp_role_id: roleId } : { reads }) }); setMade(r); setName(''); setReads([]); s.reload(); requestAnimationFrame(() => box.current?.select()) })
  }
  const copy = async () => {
    try { await navigator.clipboard.writeText(made!.key); setCopied(t({ en: 'Copied.', ms: 'Disalin.', zh: '已复制。', ta: 'நகலெடுக்கப்பட்டது.' })) } catch { box.current?.select(); setCopied(t({ en: 'Could not copy automatically. The key is selected, press Ctrl+C.', ms: 'Tidak dapat menyalin secara automatik. Kunci telah dipilih, tekan Ctrl+C.', zh: '无法自动复制。密钥已选中，请按 Ctrl+C。', ta: 'தானாக நகலெடுக்க முடியவில்லை. விசை தேர்ந்தெடுக்கப்பட்டுள்ளது, Ctrl+C அழுத்தவும்.' })) }
  }
  return (
    <section className="mb-6" aria-labelledby="keys">
      <h2 id="keys" className="text-lg font-semibold">{t({ en: 'API keys', ms: 'Kunci API', zh: 'API 密钥', ta: 'API விசைகள்' })}</h2>
      <p className="mb-3 mt-1 text-sm text-muted">{t({ en: 'A key lets another program of yours read from LARIS: prices, and whatever you tick. It works for your business only, cannot change anything, and never sees costs or margins.', ms: 'Kunci membolehkan program anda yang lain membaca daripada LARIS: harga, dan apa yang anda tandakan. Ia hanya untuk perniagaan anda, tidak boleh mengubah apa-apa, dan tidak pernah nampak kos atau margin.', zh: '密钥让您的其他程序从 LARIS 读取：价格，以及您勾选的内容。它只适用于您的业务，不能更改任何内容，也看不到成本或利润。', ta: 'ஒரு விசை உங்கள் மற்றொரு நிரலை LARIS இலிருந்து படிக்க அனுமதிக்கும்: விலைகள், மற்றும் நீங்கள் குறிப்பவை. இது உங்கள் வணிகத்திற்கு மட்டுமே; எதையும் மாற்றாது; செலவு அல்லது லாபத்தை ஒருபோதும் பார்க்காது.' })}</p>
      <form className="mb-4 flex flex-wrap items-end gap-2" data-guide="api-create" onSubmit={e => { e.preventDefault(); create() }}>
        <label className="flex min-w-56 flex-1 flex-col gap-1 text-sm font-semibold">{t({ en: 'New key name', ms: 'Nama kunci baharu', zh: '新密钥名称', ta: 'புதிய விசைப் பெயர்' })}
          <input className="input font-normal" maxLength={60} value={name} onChange={e => setName(e.target.value)} /></label>
        <button type="submit" className="btn btn-primary" aria-disabled={add.busy || undefined}>{add.busy ? t({ en: 'Creating...', ms: 'Mencipta...', zh: '正在创建...', ta: 'உருவாக்குகிறது...' }) : t({ en: 'Create key', ms: 'Cipta kunci', zh: '创建密钥', ta: 'விசையை உருவாக்கு' })}</button>
        <div className="w-full">
          {!ai && <ReadsFields v={reads} set={setReads} />}
          <label className="flex min-h-11 items-start gap-2 text-sm font-semibold" data-guide="api-mcp">
            <input type="checkbox" className="mt-0.5 size-5 shrink-0" checked={ai} onChange={e => setAi(e.target.checked)} />
            <span>{t({ en: 'This key is for an AI tool (MCP)', ms: 'Kunci ini untuk alat AI (MCP)', zh: '此密钥用于 AI 工具 (MCP)', ta: 'இந்த விசை AI கருவிக்கானது (MCP)' })}<span className="block font-normal text-muted">{t({ en: 'The tool can search your quotes, contacts and catalog, limited to what the role below may see. It needs your agreement under AI settings first. Names and contact details are replaced by placeholders, but addresses are not.', ms: 'Alat ini boleh mencari sebut harga, kenalan dan katalog anda, terhad kepada apa yang boleh dilihat oleh peranan di bawah. Ia memerlukan persetujuan anda dahulu di Tetapan AI. Nama dan butiran hubungan digantikan dengan pengganti, tetapi alamat tidak.', zh: '该工具可搜索您的报价、联系人和目录，范围限于下方角色可查看的内容。需先在“AI 设置”中获得您的同意。姓名和联系方式会被占位符取代，但地址不会。', ta: 'இந்தக் கருவி உங்கள் மேற்கோள்கள், தொடர்புகள், பட்டியலைத் தேடலாம்; கீழே உள்ள பங்கு காணக்கூடியவற்றுக்கு மட்டும். முதலில் AI அமைப்புகளில் உங்கள் ஒப்புதல் தேவை. பெயர்களும் தொடர்பு விவரங்களும் இடஒதுக்கீடுகளால் மாற்றப்படும்; முகவரிகள் மாற்றப்படாது.' })}</span></span></label>
          {ai && (
            <label className="mt-1 flex max-w-sm flex-col gap-1 text-sm font-semibold">{t({ en: 'Acts as this role', ms: 'Bertindak sebagai peranan ini', zh: '以此角色运行', ta: 'இந்தப் பங்காகச் செயல்படும்' })}
              <select className="input font-normal" value={roleId} onChange={e => setRoleId(e.target.value)}>
                <option value="">{t({ en: 'Choose a role', ms: 'Pilih peranan', zh: '选择角色', ta: 'பங்கைத் தேர்ந்தெடுக்கவும்' })}</option>
                {staffRoles.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}
              </select></label>)}
        </div>
      </form>
      {err && <p role="alert" className="mb-2 text-sm text-warn">{err}</p>}
      <ActionError err={add.err} onRetry={create} label={t({ en: 'Retry creating the key', ms: 'Cuba cipta kunci semula', zh: '重试创建密钥', ta: 'விசையை உருவாக்க மீண்டும் முயல்' })} />
      {made && (
        <div className="card mb-4 border-l-4 border-l-amber" role="group" aria-label={t({ en: 'New API key', ms: 'Kunci API baharu', zh: '新的 API 密钥', ta: 'புதிய API விசை' })}>
          <p className="font-semibold">{t({ en: 'Copy it now, it is shown once.', ms: 'Salin sekarang, ia hanya dipaparkan sekali.', zh: '请立即复制，它只显示一次。', ta: 'இப்போதே நகலெடுக்கவும், இது ஒருமுறை மட்டுமே காட்டப்படும்.' })}</p>
          <p className="text-sm text-muted">{t({ en: `This is the key for ${made.name}. LARIS cannot show it again. If you lose it, revoke it and create a new one.`, ms: `Ini ialah kunci untuk ${made.name}. LARIS tidak boleh menunjukkannya lagi. Jika hilang, batalkannya dan cipta yang baharu.`, zh: `这是 ${made.name} 的密钥。LARIS 无法再次显示。如果丢失，请撤销并创建新的密钥。`, ta: `இது ${made.name} க்கான விசை. LARIS இதை மீண்டும் காட்ட முடியாது. தொலைந்தால் ரத்து செய்து புதியதை உருவாக்கவும்.` })}</p>
          <input ref={box} readOnly aria-label={t({ en: `API key for ${made.name}`, ms: `Kunci API untuk ${made.name}`, zh: `${made.name} 的 API 密钥`, ta: `${made.name} க்கான API விசை` })} className="input mt-2 w-full font-mono text-sm" value={made.key} onFocus={e => e.currentTarget.select()} />
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <button type="button" className="btn btn-primary" onClick={copy}>{t({ en: 'Copy key', ms: 'Salin kunci', zh: '复制密钥', ta: 'விசையை நகலெடு' })}</button>
            <button type="button" className="btn" onClick={() => { setMade(undefined); setCopied('') }}>{t({ en: 'I have copied it', ms: 'Saya telah menyalinnya', zh: '我已复制', ta: 'நகலெடுத்துவிட்டேன்' })}</button>
            <span role="status" className="text-sm">{copied}</span>
          </div>
        </div>
      )}
      <KeyList s={s} list={(s.data ?? []).filter(k => !isAi(k))} none={t({ en: 'No API keys yet.', ms: 'Belum ada kunci API.', zh: '还没有 API 密钥。', ta: 'இன்னும் API விசைகள் இல்லை.' })} hint={t({ en: 'Create a key above when another program needs to ask LARIS for prices.', ms: 'Cipta kunci di atas apabila program lain perlu meminta harga daripada LARIS.', zh: '当其他程序需要向 LARIS 询问价格时，请在上方创建密钥。', ta: 'மற்றொரு நிரல் LARIS இடம் விலை கேட்க வேண்டியபோது மேலே ஒரு விசையை உருவாக்கவும்.' })} guide="api-list" />
    </section>
  )
}

export function ApiAccessView() {
  useLang()
  const s = useFetch<Key[]>('/settings/api-keys')
  return (
    <>
      <PageHeader title={t({ en: 'Connect to external platforms', ms: 'Sambung ke platform luar', zh: '连接外部平台', ta: 'வெளி தளங்களுடன் இணைக்கவும்' })} description={t({ en: 'Let AI tools and your other programs use LARIS, within limits you set and can change at any time.', ms: 'Benarkan alat AI dan program anda yang lain menggunakan LARIS, dalam had yang anda tetapkan dan boleh ubah pada bila-bila masa.', zh: '让 AI 工具和您的其他程序使用 LARIS，范围由您设定，随时可以更改。', ta: 'AI கருவிகளும் உங்கள் பிற நிரல்களும் LARIS ஐப் பயன்படுத்த அனுமதிக்கவும்; வரம்புகளை நீங்களே அமைத்து எப்போது வேண்டுமானாலும் மாற்றலாம்.' })} />
      <AiTools s={s} />
      <AiCommands />
      <UsageCard />
      <div className="mb-6" data-guide="api-ai-usage"><UsageBars /></div>
      <Keys s={s} />
      <section className="card" aria-labelledby="how" data-guide="api-how">
        <h2 id="how" className="text-lg font-semibold">{t({ en: 'How to call it', ms: 'Cara memanggilnya', zh: '如何调用', ta: 'எப்படி அழைப்பது' })}</h2>
        <p className="mt-1 text-sm text-muted">{t({ en: 'Calls with examples, events, connecting an AI tool, errors and limits are on one page you can send to your developer.', ms: 'Panggilan dengan contoh, peristiwa, sambungan alat AI, ralat dan had ada di satu halaman yang boleh dihantar kepada pembangun anda.', zh: '调用示例、事件、连接 AI 工具、错误和限制都在同一页面，您可以发给开发人员。', ta: 'எடுத்துக்காட்டுகள், நிகழ்வுகள், AI கருவி இணைப்பு, பிழைகள், வரம்புகள் ஒரே பக்கத்தில் உள்ளன; உங்கள் உருவாக்குநருக்கு அனுப்பலாம்.' })}</p>
        <p className="mt-3"><a className="btn min-h-11" href="#/developers">{t({ en: 'Open the developer page', ms: 'Buka halaman pembangun', zh: '打开开发者页面', ta: 'உருவாக்குநர் பக்கத்தைத் திற' })}</a></p>
      </section>
    </>
  )
}
