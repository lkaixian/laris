import { useEffect, useState } from 'react'
import { ApiError, MOCK, api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Show a quote to the customer in another currency. The rate is typed, or kept up to date by the server (src/fx.py): Bank Negara Malaysia or the business's own link.
const S = {
  h: { en: 'Quote currency', ms: 'Mata wang sebut harga', zh: '报价货币', ta: 'மேற்கோள் நாணயம்' },
  hint: { en: 'The customer sees prices in this currency at your rate. Your books, invoices and payments stay in your own currency. A quote keeps the rate it was made with.', ms: 'Pelanggan melihat harga dalam mata wang ini pada kadar anda. Rekod, invois dan bayaran kekal dalam mata wang anda. Sebut harga mengekalkan kadar semasa ia dibuat.', zh: '客户按您的汇率看到该货币价格。账目、发票和收款仍用您的本币。每份报价保留其创建时的汇率。', ta: 'வாடிக்கையாளர் உங்கள் விகிதத்தில் இந்த நாணயத்தில் விலைகளைப் பார்ப்பார். உங்கள் கணக்குகள், விலைப்பட்டியல்கள், கட்டணங்கள் உங்கள் நாணயத்திலேயே இருக்கும். மேற்கோள் உருவாக்கப்பட்ட விகிதத்தையே வைத்திருக்கும்.' },
  own: { en: 'MYR, Ringgit (your own)', ms: 'MYR, Ringgit (mata wang anda)', zh: 'MYR 马币（本币）', ta: 'MYR ரிங்கிட்' }, cur: { en: 'Currency', ms: 'Mata wang', zh: '货币', ta: 'நாணயம்' },
  rate: { en: 'RM for 1 unit', ms: 'RM bagi 1 unit', zh: '1 单位等于多少 RM', ta: '1 அலகுக்கு RM' },
  def: { en: 'Default for new quotes', ms: 'Lalai untuk sebut harga baharu', zh: '新报价默认值', ta: 'புதிய மேற்கோள்களுக்கான இயல்பு' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
  from: { en: 'Where the rate comes from', ms: 'Sumber kadar', zh: '汇率来源', ta: 'விகிதத்தின் மூலம்' },
  typed: { en: 'I type it', ms: 'Saya taip sendiri', zh: '我自己输入', ta: 'நானே உள்ளிடுவேன்' },
  bnm: { en: 'Bank Negara Malaysia', ms: 'Bank Negara Malaysia', zh: '马来西亚国家银行', ta: 'பேங்க் நெகாரா மலேசியா' },
  bnmH: { en: 'The middle rate Bank Negara Malaysia publishes. LARIS looks about once an hour. It is not the rate your bank gives you.', ms: 'Kadar tengah yang diterbitkan oleh Bank Negara Malaysia. LARIS menyemak kira-kira sejam sekali. Ia bukan kadar yang diberikan oleh bank anda.', zh: '马来西亚国家银行公布的中间价。LARIS 大约每小时查看一次。这不是您的银行给您的汇率。', ta: 'பேங்க் நெகாரா மலேசியா வெளியிடும் நடு விகிதம். LARIS சுமார் ஒரு மணி நேரத்திற்கு ஒருமுறை பார்க்கும். இது உங்கள் வங்கி தரும் விகிதம் அல்ல.' },
  mine: { en: 'My own link', ms: 'Pautan saya sendiri', zh: '我自己的链接', ta: 'எனது சொந்த இணைப்பு' },
  link: { en: 'Link to the live rate', ms: 'Pautan kadar langsung', zh: '实时汇率链接', ta: 'நேரடி விகித இணைப்பு' },
  linkH: { en: 'An https link from a rate service that answers with JSON, not a web page. LARIS reads it about once an hour. It is stored encrypted, so a key inside it stays private.', ms: 'Pautan https daripada perkhidmatan kadar yang menjawab dengan JSON, bukan halaman web. LARIS membacanya kira-kira sejam sekali. Ia disimpan secara disulitkan, jadi kunci di dalamnya kekal rahsia.', zh: '来自汇率服务的 https 链接，须返回 JSON，而不是网页。LARIS 大约每小时读取一次。链接会加密保存，其中的密钥不会外泄。', ta: 'JSON ஆகப் பதிலளிக்கும் விகிதச் சேவையின் https இணைப்பு, வலைப்பக்கம் அல்ல. LARIS சுமார் ஒரு மணி நேரத்திற்கு ஒருமுறை படிக்கும். இது குறியாக்கப்பட்டுச் சேமிக்கப்படுவதால் அதிலுள்ள சாவி தனிப்பட்டதாகவே இருக்கும்.' },
  keep: { en: 'Saved link: {0}. Leave empty to keep it.', ms: 'Pautan disimpan: {0}. Biarkan kosong untuk mengekalkannya.', zh: '已保存的链接：{0}。留空则保留。', ta: 'சேமித்த இணைப்பு: {0}. அதை வைத்திருக்க காலியாக விடவும்.' },
  read: { en: 'Read the link', ms: 'Baca pautan', zh: '读取链接', ta: 'இணைப்பைப் படி' }, reading: { en: 'Reading...', ms: 'Membaca...', zh: '读取中...', ta: 'படிக்கிறது...' },
  pick: { en: 'Which number is the rate', ms: 'Nombor manakah kadar itu', zh: '哪个数字是汇率', ta: 'எந்த எண் விகிதம்' }, choose: { en: 'Choose a number', ms: 'Pilih nombor', zh: '选择数字', ta: 'எண்ணைத் தேர்ந்தெடு' },
  flip: { en: 'This number is how much {0} you get for RM 1', ms: 'Nombor ini ialah jumlah {0} bagi RM 1', zh: '此数字表示 1 RM 可兑换多少 {0}', ta: 'இந்த எண் RM 1-க்குக் கிடைக்கும் {0}' },
  becomes: { en: 'New quotes will use 1 {0} = RM {1}. Check that this looks right.', ms: 'Sebut harga baharu akan menggunakan 1 {0} = RM {1}. Pastikan ia betul.', zh: '新报价将使用 1 {0} = RM {1}。请确认是否正确。', ta: 'புதிய மேற்கோள்கள் 1 {0} = RM {1} பயன்படுத்தும். இது சரியா எனப் பார்க்கவும்.' },
  now: { en: 'Now: 1 {0} = RM {1}', ms: 'Sekarang: 1 {0} = RM {1}', zh: '当前：1 {0} = RM {1}', ta: 'இப்போது: 1 {0} = RM {1}' },
  dated: { en: 'rate of {0}, checked {1}', ms: 'kadar {0}, disemak {1}', zh: '{0} 的汇率，检查于 {1}', ta: '{0} விகிதம், சரிபார்த்தது {1}' },
  update: { en: 'Update now', ms: 'Kemas kini sekarang', zh: '立即更新', ta: 'இப்போதே புதுப்பி' }, updating: { en: 'Updating...', ms: 'Mengemas kini...', zh: '更新中...', ta: 'புதுப்பிக்கிறது...' },
  kept: { en: 'The last rate is still in use.', ms: 'Kadar terakhir masih digunakan.', zh: '仍在使用上次的汇率。', ta: 'கடைசி விகிதம் இன்னும் பயன்பாட்டில் உள்ளது.' },
  pickFirst: { en: 'Press Read the link, then choose the number to use.', ms: 'Tekan Baca pautan, kemudian pilih nombor untuk digunakan.', zh: '请先点“读取链接”，再选择要使用的数字。', ta: 'இணைப்பைப் படி என்பதை அழுத்தி, பயன்படுத்த வேண்டிய எண்ணைத் தேர்ந்தெடுக்கவும்.' },
} satisfies Record<string, Text>
// Why a rate could not be read: the fixed codes of src/fx.py (the API puts rate_ in front).
const WHY: Record<string, Text> = {
  bad_address: { en: 'The link must start with https:// and lead to a public address.', ms: 'Pautan mesti bermula dengan https:// dan menuju ke alamat awam.', zh: '链接必须以 https:// 开头，并指向公网地址。', ta: 'இணைப்பு https:// என்று தொடங்கி பொது முகவரிக்குச் செல்ல வேண்டும்.' },
  unreachable: { en: 'The rate service did not answer in time.', ms: 'Perkhidmatan kadar tidak menjawab dalam masa.', zh: '汇率服务未及时响应。', ta: 'விகிதச் சேவை நேரத்துக்குள் பதிலளிக்கவில்லை.' },
  refused: { en: 'The rate service answered with an error. Check the link and any key in it.', ms: 'Perkhidmatan kadar menjawab dengan ralat. Semak pautan dan kunci di dalamnya.', zh: '汇率服务返回错误。请检查链接及其中的密钥。', ta: 'விகிதச் சேவை பிழையுடன் பதிலளித்தது. இணைப்பையும் அதிலுள்ள சாவியையும் சரிபார்க்கவும்.' },
  too_big: { en: 'The answer is too long. Use a link that returns only exchange rates.', ms: 'Jawapan terlalu panjang. Gunakan pautan yang hanya memberikan kadar pertukaran.', zh: '返回内容过长。请使用只返回汇率的链接。', ta: 'பதில் மிக நீளமானது. மாற்று விகிதங்களை மட்டும் தரும் இணைப்பைப் பயன்படுத்தவும்.' },
  not_json: { en: 'The answer is not JSON. A link to a web page does not work here.', ms: 'Jawapan bukan JSON. Pautan ke halaman web tidak berfungsi di sini.', zh: '返回内容不是 JSON。此处不能使用网页链接。', ta: 'பதில் JSON அல்ல. வலைப்பக்க இணைப்பு இங்கே வேலை செய்யாது.' },
  number_missing: { en: 'The chosen number is no longer in the answer. Read the link again.', ms: 'Nombor yang dipilih tiada lagi dalam jawapan. Baca pautan semula.', zh: '所选数字已不在返回内容中。请重新读取链接。', ta: 'தேர்ந்தெடுத்த எண் பதிலில் இல்லை. இணைப்பை மீண்டும் படிக்கவும்.' },
  no_numbers: { en: 'There is no number in the answer.', ms: 'Tiada nombor dalam jawapan.', zh: '返回内容中没有数字。', ta: 'பதிலில் எண் எதுவும் இல்லை.' },
  not_quoted: { en: 'Bank Negara Malaysia does not publish this rate.', ms: 'Bank Negara Malaysia tidak menerbitkan kadar ini.', zh: '马来西亚国家银行不公布此汇率。', ta: 'பேங்க் நெகாரா மலேசியா இந்த விகிதத்தை வெளியிடுவதில்லை.' },
  jumped: { en: 'The new rate is more than 20% away from the last one, so it was not used. If it is right, press Save.', ms: 'Kadar baharu berbeza lebih 20% daripada yang terakhir, jadi ia tidak digunakan. Jika betul, tekan Simpan.', zh: '新汇率与上次相差超过 20%，因此未采用。如果正确，请点“保存”。', ta: 'புதிய விகிதம் கடைசி விகிதத்திலிருந்து 20%-க்கு மேல் வேறுபடுகிறது, எனவே பயன்படுத்தப்படவில்லை. சரியென்றால் சேமி அழுத்தவும்.' },
  link_unreadable: { en: 'The saved link cannot be read any more. Paste it again.', ms: 'Pautan yang disimpan tidak dapat dibaca lagi. Tampal semula.', zh: '已保存的链接无法再读取。请重新粘贴。', ta: 'சேமித்த இணைப்பை இனி படிக்க முடியாது. மீண்டும் ஒட்டவும்.' },
}
const why = (e: unknown) => { const w = e instanceof ApiError ? WHY[e.code.replace(/^rate_/, '')] : undefined; return w ? t(w) : msg(e) }
const fill = (x: Text, ...v: string[]) => v.reduce((s, a, i) => s.replace(`{${i}}`, a), t(x))
const CODES = ['SGD', 'USD', 'EUR', 'GBP', 'AUD', 'NZD', 'CNY', 'JPY', 'KRW', 'TWD', 'HKD', 'THB', 'IDR', 'BND', 'VND', 'PHP', 'INR', 'AED', 'SAR', 'CHF', 'CAD']  // src/api/quoting.py Code

function CurrencyPick({ value, onChange }: { value: string; onChange: (c: string) => void }) {
  return <label className="grid gap-1 text-sm"><span>{t(S.cur)}</span><select className="input" value={value} onChange={e => onChange(e.target.value)}><option value="">{t(S.own)}</option>{CODES.map(x => <option key={x}>{x}</option>)}</select></label>
}
function RateInput({ value, onChange }: { value: string; onChange: (r: string) => void }) {
  return <label className="grid gap-1 text-sm"><span>{t(S.rate)}</span><input className="input w-32" type="number" min={0.000001} step="0.000001" required value={value} onChange={e => onChange(e.target.value)} /></label>
}

export function QuoteCurrency({ id, editable, currency, rate, onSaved }: { id: string; editable: boolean; currency: string; rate: string; onSaved: () => void }) {
  useLang()
  const toast = useToast()
  const [c, setC] = useState(currency)
  const [r, setR] = useState(rate ? String(Number(rate)) : '')
  useEffect(() => { setC(currency); setR(rate ? String(Number(rate)) : '') }, [currency, rate])
  if (!editable) return currency ? <p className="card text-sm">{t(S.h)}: {currency}, 1 {currency} = RM {Number(rate)}</p> : null
  const save = () => void api('PUT', `/documents/${id}/currency`, { currency: c || null, rate: c ? r : null }).then(() => { toast(t(S.saved)); onSaved() }).catch(e => toast.error(msg(e)))
  return (
    <form className="card grid gap-2" onSubmit={e => { e.preventDefault(); save() }} aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <div className="flex flex-wrap items-end gap-2">
        <CurrencyPick value={c} onChange={setC} />
        {c && <RateInput value={r} onChange={setR} />}
        <button type="submit" className="btn">{t(S.save)}</button>
      </div>
    </form>
  )
}

type Source = 'typed' | 'bnm' | 'link'
interface Saved { currency: string | null; rate: string | null; source?: Source; link_host?: string | null; field?: string | null; flip?: boolean; on?: string | null; checked_at?: string | null; error?: string | null; bnm?: boolean }
interface Found { numbers: { field: string; value: string }[]; field: string | null; flip: boolean }

export function CurrencySettings() {
  const s = useFetch<Saved>(MOCK ? null : '/settings/quote-currency')
  if (MOCK || !s.data) return null
  return <div className="mt-4" data-guide="st-currency"><DefaultForm first={s.data} /></div>
}

function DefaultForm({ first }: { first: Saved }) {
  const [lang] = useLang()
  const toast = useToast()
  const [d, setD] = useState(first)
  const [c, setC] = useState(d.currency ?? '')
  const [r, setR] = useState(d.rate ? String(Number(d.rate)) : '')
  const [src, setSrc] = useState<Source>(d.source ?? 'typed')
  const [link, setLink] = useState('')
  const [found, setFound] = useState<Found>()
  const [field, setField] = useState(d.field ?? ''), [flip, setFlip] = useState(!!d.flip)
  const [busy, setBusy] = useState<'' | 'read' | 'save' | 'update'>(''), [err, setErr] = useState('')
  const run = async (what: typeof busy, f: () => Promise<void>) => {
    if (busy) return
    setErr(''); setBusy(what)
    try { await f() } catch (e) { if (e instanceof ApiError) e.shown = true; setErr(why(e)) } finally { setBusy('') }
  }
  const forget = () => { setFound(undefined); setField(''); setErr('') }  // another currency or link: the chosen number means nothing now
  const read = () => run('read', async () => {
    const x = await api<Found>('POST', '/settings/quote-currency/read', { currency: c, ...(link.trim() ? { link: link.trim() } : {}) })
    setFound(x); setField(x.field ?? ''); setFlip(x.flip)
  })
  const save = () => run('save', async () => {
    if (c && src === 'link' && !field) return setErr(t(S.pickFirst))
    const body = !c ? { currency: null, rate: null } : src === 'typed' ? { currency: c, rate: r } : src === 'bnm' ? { currency: c, source: src }
      : { currency: c, source: src, field, flip, ...(link.trim() ? { link: link.trim() } : {}) }
    const x = await api<Saved>('PUT', '/settings/quote-currency', body)
    setD(x); setR(x.rate ? String(Number(x.rate)) : ''); setLink(''); setFound(undefined); toast(t(S.saved))
  })
  const update = () => run('update', async () => { const x = await api<Saved>('POST', '/settings/quote-currency/refresh'); setD(x); setR(x.rate ? String(Number(x.rate)) : '') })
  const chosen = Number(found?.numbers.find(n => n.field === field)?.value ?? 0)
  const live = d.source !== 'typed' && !!d.source && d.currency === c && d.source === src && !!d.rate
  const day = (x: string) => new Date(x).toLocaleDateString(locale(lang), { day: 'numeric', month: 'short' })
  return (
    <form className="card grid gap-3" onSubmit={e => { e.preventDefault(); void save() }} aria-label={t(S.def)}>
      <h2 className="text-lg font-semibold">{t(S.def)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <div className="flex flex-wrap items-end gap-2">
        <CurrencyPick value={c} onChange={x => { setC(x); forget() }} />
        {c && <label className="grid gap-1 text-sm"><span>{t(S.from)}</span>
          <select className="input" value={src} onChange={e => { setSrc(e.target.value as Source); setErr('') }}>
            <option value="typed">{t(S.typed)}</option>{(d.bnm || src === 'bnm') && <option value="bnm">{t(S.bnm)}</option>}<option value="link">{t(S.mine)}</option>
          </select></label>}
        {c && src === 'typed' && <RateInput value={r} onChange={setR} />}
      </div>
      {c && src === 'bnm' && <p className="text-sm text-muted">{t(S.bnmH)}</p>}
      {c && src === 'link' && <div className="grid gap-3">
        <div className="grid gap-1 text-sm">
          <label htmlFor="fx-link">{t(S.link)}</label>
          <div className="flex flex-wrap gap-2">
            <input id="fx-link" className="input min-w-0 flex-1 basis-56" type="url" inputMode="url" autoComplete="off" spellCheck={false} placeholder="https://" maxLength={500} aria-describedby="fx-link-h" value={link} onChange={e => { setLink(e.target.value); forget() }} />
            <button type="button" className="btn" aria-disabled={!!busy || undefined} onClick={() => void read()}>{t(busy === 'read' ? S.reading : S.read)}</button>
          </div>
          <p id="fx-link-h" className="text-muted">{d.link_host && fill(S.keep, d.link_host) + ' '}{t(S.linkH)}</p>
        </div>
        {found && <>
          <label className="grid gap-1 text-sm"><span>{t(S.pick)}</span>
            <select className="input max-w-full" value={field} onChange={e => setField(e.target.value)}><option value="">{t(S.choose)}</option>
              {found.numbers.map(n => <option key={n.field} value={n.field}>{n.field.replaceAll('/', ' > ')} = {Number(n.value)}</option>)}</select></label>
          <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 shrink-0" checked={flip} onChange={e => setFlip(e.target.checked)} />{fill(S.flip, c)}</label>
          {chosen > 0 && <p role="status" className="text-sm font-semibold">{fill(S.becomes, c, String(Number((flip ? 1 / chosen : chosen).toFixed(6))))}</p>}
        </>}
      </div>}
      {live && <div className="grid gap-1 border-t border-hairline pt-3 text-sm">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <p role="status"><span className="font-semibold">{fill(S.now, c, String(Number(d.rate)))}</span>{d.on && d.checked_at && <span className="text-muted"> ({fill(S.dated, day(d.on), `${day(d.checked_at)}, ${new Date(d.checked_at).toLocaleTimeString(locale(lang), { hour: '2-digit', minute: '2-digit' })}`)})</span>}</p>
          <button type="button" className="btn btn-sm" aria-disabled={!!busy || undefined} onClick={() => void update()}>{t(busy === 'update' ? S.updating : S.update)}</button>
        </div>
        {d.error && <p className="card border-warn bg-warn-bg text-warn">{WHY[d.error] ? t(WHY[d.error]) : d.error} {t(S.kept)}</p>}
      </div>}
      {err && <p role="alert" className="card border-warn bg-warn-bg text-sm text-warn">{err}</p>}
      <div><button type="submit" className="btn btn-primary" aria-disabled={!!busy || undefined}>{t(S.save)}</button></div>
    </form>
  )
}
