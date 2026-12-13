import { useEffect, useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Settings, Business tab: the sectors the business aims at (config/sector_packs.yaml, at most three). Readiness then shows one pack per sector.
const S = {
  h: { en: 'Target sectors', ms: 'Sektor sasaran', zh: '目标行业', ta: 'இலக்குத் துறைகள்' },
  hint: { en: 'Pick up to three buyer sectors. The Readiness page then shows how ready you are for each, and your Supplier Passport shows the same list to buyers.', ms: 'Pilih sehingga tiga sektor pembeli. Halaman Kesediaan menunjukkan tahap kesediaan anda bagi setiap satu, dan Pasport Pembekal anda menunjukkan senarai yang sama kepada pembeli.', zh: '最多选择三个买家行业。就绪度页面会显示您对每个行业的准备情况，供应商护照也会向买家展示同样的清单。', ta: 'மூன்று வாங்குநர் துறைகள் வரை தேர்வு செய்யுங்கள்.' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
  max: { en: 'Three is the most. Untick one to pick another.', ms: 'Tiga ialah maksimum. Nyahtanda satu untuk memilih yang lain.', zh: '最多三个。取消一个才能再选。', ta: 'மூன்று மட்டுமே.' },
  checks: { en: 'checks', ms: 'semakan', zh: '项检查', ta: 'சோதனைகள்' },
} satisfies Record<string, Text>
interface Info { max: number; targets: string[]; packs: { id: string; name: { en: string; ms: string }; sector: { en: string; ms: string }; checks: number }[] }

export function SectorsCard() {
  const [lang] = useLang()
  const s = useFetch<Info>(MOCK ? null : '/sectors')
  const toast = useToast()
  const [pick, setPick] = useState<string[]>([])
  useEffect(() => { if (s.data) setPick(s.data.targets) }, [s.data])
  if (MOCK) return null
  const full = !!s.data && pick.length >= s.data.max
  const L = lang === 'ms' ? 'ms' : 'en'
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="sect-h">
      <h2 id="sect-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s}>{s.data && <fieldset className="grid gap-2"><legend className="sr-only">{t(S.h)}</legend>
        {s.data.packs.map(p => <label key={p.id} className="flex min-h-11 items-start gap-3 text-sm">
          <input type="checkbox" className="mt-0.5 size-5 accent-(--accent)" checked={pick.includes(p.id)} disabled={full && !pick.includes(p.id)}
            onChange={e => setPick(e.target.checked ? [...pick, p.id] : pick.filter(x => x !== p.id))} />
          <span><span className="block font-semibold">{p.name[L]}</span><span className="block text-muted">{p.sector[L]} · {p.checks} {t(S.checks)}</span></span></label>)}
        {full && <p className="text-xs text-muted">{t(S.max)}</p>}
        <p><button type="button" className="btn" onClick={() => void api('PUT', '/settings/target-sectors', { sectors: pick }).then(() => { toast(t(S.saved)); s.reload() }, e => toast.error(msg(e)))}>{t(S.save)}</button></p>
      </fieldset>}</Async>
    </section>
  )
}
