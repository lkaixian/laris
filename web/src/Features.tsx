import { api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Settings > Advanced (owner): switch parts of LARIS off for this business (src/features.py). The menu updates at once; the desktop app at its next refresh.
export const NAME: Record<string, Text> = {
  enquiries: { en: 'Enquiries inbox', ms: 'Peti pertanyaan', zh: '询价收件箱', ta: 'விசாரணைப் பெட்டி' }, jobs: { en: 'Jobs and delays', ms: 'Kerja dan kelewatan', zh: '工单与进度', ta: 'வேலைகளும் தாமதங்களும்' },
  bookings: { en: 'Bookings and capacity', ms: 'Tempahan dan kapasiti', zh: '预约与产能', ta: 'முன்பதிவுகளும் திறனும்' }, readiness: { en: 'JS-SEZ readiness and ESG', ms: 'Kesediaan JS-SEZ dan ESG', zh: 'JS-SEZ 准备度与 ESG', ta: 'JS-SEZ தயார்நிலையும் ESG யும்' },
  finance: { en: 'Money, revenue and reports', ms: 'Wang, hasil dan laporan', zh: '资金、收入与报表', ta: 'பணம், வருவாய், அறிக்கைகள்' }, suppliers: { en: 'Suppliers and buying', ms: 'Pembekal dan pembelian', zh: '供应商与采购', ta: 'சப்ளையர்களும் கொள்முதலும்' },
  stock: { en: 'Stock', ms: 'Stok', zh: '库存', ta: 'இருப்பு' }, print3d: { en: '3D print quotes', ms: 'Sebut harga cetakan 3D', zh: '3D 打印报价', ta: '3D அச்சு மேற்கோள்கள்' },
  assistant: { en: 'Ask Laris assistant', ms: 'Pembantu Ask Laris', zh: 'Ask Laris 助手', ta: 'Laris உதவியாளர்' },
}

export function FeaturesCard() {
  useLang()
  const s = useFetch<{ all: string[]; off: string[]; locked?: string[] }>('/settings/features')
  const toast = useToast()
  const set = async (off: string[]) => {
    try {
      await api('PUT', '/settings/features', { off })
      toast(t({ en: 'Saved. The menu is updated.', ms: 'Disimpan. Menu dikemas kini.', zh: '已保存。菜单已更新。', ta: 'சேமிக்கப்பட்டது. மெனு புதுப்பிக்கப்பட்டது.' }))
      s.reload(); dispatchEvent(new Event('laris:perms'))
    } catch (e) { toast.error(msg(e)) }
  }
  return (
    <section className="card max-w-xl" aria-labelledby="ft">
      <h2 id="ft" className="text-lg font-semibold">{t({ en: 'Which parts you use', ms: 'Bahagian yang anda guna', zh: '使用哪些功能', ta: 'நீங்கள் பயன்படுத்தும் பகுதிகள்' })}</h2>
      <p className="mt-1 text-sm text-muted">{t({ en: 'Untick what your business does not need. It is hidden for everyone; nothing already saved is deleted.', ms: 'Nyahtanda yang perniagaan anda tidak perlukan. Ia disembunyikan untuk semua; tiada data dipadam.', zh: '取消勾选不需要的功能。所有人都将看不到它；已保存的数据不会删除。', ta: 'உங்கள் வணிகத்திற்குத் தேவையில்லாதவற்றின் குறியை நீக்குங்கள். அவை அனைவருக்கும் மறைக்கப்படும்; ஏற்கெனவே சேமித்த எதுவும் அழிக்கப்படாது.' })}</p>
      <Async s={s} empty={false} rows={4}>
        <ul className="mt-2 grid sm:grid-cols-2">
          {s.data?.all.map(k => (
            <li key={k}><label className="flex min-h-11 items-center gap-2 text-sm font-semibold">
              <input type="checkbox" className="size-4" disabled={s.data!.locked?.includes(k)} checked={!s.data!.off.includes(k) && !s.data!.locked?.includes(k)} onChange={e => void set(e.target.checked ? s.data!.off.filter(x => x !== k) : [...s.data!.off, k])} />
              {NAME[k] ? t(NAME[k]) : k}{s.data!.locked?.includes(k) && <span className="font-normal text-muted">{t({ en: 'not in your licence', ms: 'tiada dalam lesen anda', zh: '许可证未包含', ta: 'உங்கள் உரிமத்தில் இல்லை' })}</span>}
            </label></li>
          ))}
        </ul>
      </Async>
    </section>
  )
}
