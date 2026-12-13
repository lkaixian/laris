import { useState } from 'react'
import { api } from './api'
import { getLang, t, useLang } from './i18n'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'

// Buying from overseas (CROSSBORDER_GUIDE): the supplier's country, currency and default Incoterm, the PO's terms, and the Incoterm card.
// LARIS gives guidance only; it does not ship, clear customs or give legal or tax advice.
export const TERMS = ['EXW', 'FCA', 'FOB', 'CFR', 'CIF', 'CPT', 'CIP', 'DAP', 'DPU', 'DDP'] as const
const O = {
  title: { en: 'Buying from overseas', ms: 'Membeli dari luar negara', zh: '海外采购', ta: 'வெளிநாட்டிலிருந்து வாங்குதல்' },
  country: { en: 'Country (2 letters, e.g. CN, SG)', ms: 'Negara (2 huruf, cth. CN, SG)', zh: '国家（2 位代码，如 CN、SG）', ta: 'நாடு (2 எழுத்து, எ.கா. CN, SG)' },
  currency: { en: 'Currency', ms: 'Mata wang', zh: '货币', ta: 'நாணயம்' },
  taxId: { en: 'Their tax ID', ms: 'ID cukai mereka', zh: '对方税号', ta: 'அவர்களின் வரி எண்' },
  term: { en: 'Incoterm', ms: 'Incoterm', zh: '贸易术语 (Incoterm)', ta: 'இன்கோடெர்ம்' },
  place: { en: 'Named place (e.g. Shenzhen)', ms: 'Tempat dinamakan (cth. Shenzhen)', zh: '指定地点（如深圳）', ta: 'பெயரிட்ட இடம் (எ.கா. Shenzhen)' },
  langs: { en: 'Languages (en, ms, zh)', ms: 'Bahasa (en, ms, zh)', zh: '语言（en、ms、zh）', ta: 'மொழிகள் (en, ms, zh)' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
  foreign: { en: 'Overseas supplier', ms: 'Pembekal luar negara', zh: '海外供应商', ta: 'வெளிநாட்டு சப்ளையர்' },
  free: { en: 'Choose a term', ms: 'Pilih terma', zh: '选择术语', ta: 'விதியைத் தேர்ந்தெடு' },
  foot: { en: 'Guidance, not legal or tax advice. Confirm with Royal Malaysian Customs, LHDN or a licensed customs agent. LARIS does not ship goods, clear customs or classify goods.',
    ms: 'Panduan, bukan nasihat undang-undang atau cukai. Sahkan dengan Jabatan Kastam Diraja Malaysia, LHDN atau ejen kastam berlesen. LARIS tidak menghantar barang, mengurus kastam atau mengelaskan barang.',
    zh: '仅供指引，并非法律或税务意见。请向马来西亚皇家海关、LHDN 或持牌报关代理确认。LARIS 不运输货物、不办理清关、不为货物归类。',
    ta: 'வழிகாட்டுதல் மட்டுமே; சட்ட அல்லது வரி ஆலோசனை அல்ல. மலேசிய சுங்கத் துறை, LHDN அல்லது உரிமம் பெற்ற சுங்க முகவரிடம் உறுதிசெய்யவும். LARIS பொருட்களை அனுப்பாது, சுங்கம் செய்யாது, வகைப்படுத்தாது.' },
  who: { en: 'Who pays / does it', ms: 'Siapa bayar / uruskan', zh: '谁承担 / 办理', ta: 'யார் செலுத்துவது / செய்வது' },
  s: { en: 'Seller', ms: 'Penjual', zh: '卖方', ta: 'விற்பவர்' }, b: { en: 'You (buyer)', ms: 'Anda (pembeli)', zh: '您（买方）', ta: 'நீங்கள் (வாங்குபவர்)' }, n: { en: 'n/a', ms: 'tiada', zh: '不适用', ta: 'இல்லை' },
  rows: { export_clearance: { en: 'Export clearance', ms: 'Kelulusan eksport', zh: '出口清关', ta: 'ஏற்றுமதி அனுமதி' }, main_freight: { en: 'Main freight', ms: 'Tambang utama', zh: '主运费', ta: 'முக்கிய சரக்குக் கட்டணம்' },
    insurance: { en: 'Insurance', ms: 'Insurans', zh: '保险', ta: 'காப்பீடு' }, import_clearance: { en: 'Import clearance', ms: 'Kelulusan import', zh: '进口清关', ta: 'இறக்குமதி அனுமதி' },
    duties_and_taxes: { en: 'Duties and taxes', ms: 'Duti dan cukai', zh: '关税和税款', ta: 'வரிகள்' } },
  risk: { en: 'Risk passes', ms: 'Risiko berpindah', zh: '风险转移', ta: 'அபாயம் மாறும் இடம்' },
} satisfies Record<string, unknown>
const rowKeys = ['export_clearance', 'main_freight', 'insurance', 'import_clearance', 'duties_and_taxes'] as const

const NC = { en: 'Not fully confirmed: rules are still being checked against official sources, and any shipping companies shown may be demo data.', ms: 'Belum disahkan sepenuhnya: peraturan masih disemak dengan sumber rasmi, dan syarikat penghantaran yang dipaparkan mungkin data demo.', zh: '尚未完全确认：规则仍在对照官方来源核实，所示货运公司可能是演示数据。', ta: 'முழுமையாக உறுதிப்படுத்தப்படவில்லை: விதிகள் அதிகாரப்பூர்வ ஆதாரங்களுடன் சரிபார்க்கப்படுகின்றன; காட்டப்படும் நிறுவனங்கள் டெமோ தரவாக இருக்கலாம்.' }
export const Footer = () => { useLang(); return <p className="mt-2 text-xs text-muted">{t(O.foot)} {t(NC)}</p> }

interface Card { term: string; name: string; who: Record<string, 's' | 'b' | 'n'>; risk_passes: Record<string, string> | string; warning: Record<string, string> | string | null; status: string; checked_on: string; source: string }
const say = (v: Record<string, string> | string | null) => (v == null ? '' : typeof v === 'string' ? v : (v[getLang()] ?? v.en))

export function IncotermCard({ term, place }: { term: string; place?: string }) {
  useLang()
  const c = useFetch<Card>(term ? `/incoterms/${term}${place ? `?place=${encodeURIComponent(place)}` : ''}` : null).data
  if (!c) return null
  return (
    <section className="card text-sm" aria-label={`${t(O.term)} ${c.term}`}>
      <h3 className="font-semibold">{c.term} · {c.name}{place ? ` ${place}` : ''}</h3>
      <table className="mt-2 w-full"><caption className="sr-only">{t(O.who)}</caption><tbody>
        {rowKeys.map(k => <tr key={k}><th scope="row" className="py-1 pr-3 text-left font-normal text-muted">{t(O.rows[k])}</th><td>{t(O[c.who[k] ?? 'n'])}</td></tr>)}
      </tbody></table>
      <p className="mt-2"><b>{t(O.risk)}:</b> {say(c.risk_passes)}</p>
      {c.warning && <p role="note" className="mt-2 font-semibold">{say(c.warning)}</p>}
      <p className="mt-2 text-xs text-muted">{c.status} · {c.checked_on} · <a href={c.source} target="_blank" rel="noreferrer noopener">ICC</a></p>
      <Footer />
    </section>
  )
}

// The PO form's overseas terms: shown only when the chosen supplier is overseas.
export function PoTerms({ supplier, onChange }: { supplier: string; onChange: (v: { incoterm?: string; incoterm_place?: string; currency?: string }) => void }) {
  useLang()
  const s = useFetch<{ is_foreign?: boolean; currency?: string; default_incoterm?: string; loading_place?: string }>(supplier ? `/suppliers/${supplier}` : null).data
  const [term, setTerm] = useState<string | null>(null), [place, setPlace] = useState<string | null>(null)
  if (!s?.is_foreign) return null
  const tm = term ?? s.default_incoterm ?? '', pl = place ?? s.loading_place ?? ''
  const push = (a: string, b: string) => onChange({ incoterm: a || undefined, incoterm_place: b || undefined, currency: s.currency })
  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap gap-3">
        <span className="text-sm">{t(O.currency)}: <b>{s.currency}</b></span>
        <label className="grid gap-1 text-sm"><span>{t(O.term)}</span>
          <select className="input" value={tm} onChange={e => { setTerm(e.target.value); push(e.target.value, pl) }}><option value="">{t(O.free)}</option>{TERMS.map(x => <option key={x}>{x}</option>)}</select></label>
        <label className="grid gap-1 text-sm"><span>{t(O.place)}</span><input className="input" value={pl} maxLength={80} onChange={e => { setPlace(e.target.value); push(tm, e.target.value) }} /></label>
      </div>
      {tm && <IncotermCard term={tm} place={pl} />}
    </div>
  )
}

// On the supplier page: edit the overseas fields.
export function SupplierOverseas({ id, onSaved }: { id: string; onSaved: () => void }) {
  useLang()
  const toast = useToast()
  const s = useFetch<Record<string, string | string[] | null>>(`/suppliers/${id}`)
  const [f, setF] = useState<Record<string, string>>({})
  const d = s.data
  if (!d) return null
  const v = (k: string) => f[k] ?? (Array.isArray(d[k]) ? (d[k] as string[]).join(',') : ((d[k] as string | null) ?? ''))
  const set = (k: string) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const save = async () => {
    try {
      await api('PUT', `/suppliers/${id}/profile`, { country: v('country').toUpperCase() || undefined, currency: v('currency').toUpperCase() || undefined, foreign_tax_id: v('foreign_tax_id') || null,
        default_incoterm: v('default_incoterm') || null, loading_place: v('loading_place') || null, languages: v('languages').split(',').map(x => x.trim().toLowerCase()).filter(Boolean) })
      toast(t(O.saved)); setF({}); s.reload(); onSaved()
    } catch (e) { toast.error(msg(e)) }
  }
  return (
    <section className="card grid gap-2" aria-label={t(O.title)}>
      <h2 className="font-semibold">{t(O.title)}</h2>
      <div className="grid gap-2 sm:grid-cols-3">
        <label className="grid gap-1 text-sm"><span>{t(O.country)}</span><input className="input" maxLength={2} value={v('country')} onChange={set('country')} /></label>
        <label className="grid gap-1 text-sm"><span>{t(O.currency)}</span><input className="input" maxLength={3} value={v('currency')} onChange={set('currency')} /></label>
        <label className="grid gap-1 text-sm"><span>{t(O.taxId)}</span><input className="input" maxLength={40} value={v('foreign_tax_id')} onChange={set('foreign_tax_id')} /></label>
        <label className="grid gap-1 text-sm"><span>{t(O.term)}</span><select className="input" value={v('default_incoterm')} onChange={set('default_incoterm')}><option value="">-</option>{TERMS.map(x => <option key={x}>{x}</option>)}</select></label>
        <label className="grid gap-1 text-sm"><span>{t(O.place)}</span><input className="input" maxLength={80} value={v('loading_place')} onChange={set('loading_place')} /></label>
        <label className="grid gap-1 text-sm"><span>{t(O.langs)}</span><input className="input" value={v('languages')} onChange={set('languages')} /></label>
      </div>
      <button type="button" className="btn btn-primary justify-self-start" onClick={() => void save()}>{t(O.save)}</button>
      <Footer />
    </section>
  )
}
