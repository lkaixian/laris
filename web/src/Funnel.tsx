import { useFetch } from './ui'
import { t, useLang } from './i18n'
import { T, fill } from './Finance'

const K = {
  signup: T('Create your account', 'Cipta akaun anda', '创建账号', 'கணக்கை உருவாக்கு'), price_rule: T('Save your price rules', 'Simpan peraturan harga', '保存价格规则', 'விலை விதிகளைச் சேமி'),
  enquiry: T('Receive your first enquiry', 'Terima pertanyaan pertama', '收到第一个询价', 'முதல் விசாரணையைப் பெறு'), quote: T('Send your first quote', 'Hantar sebut harga pertama', '发出第一张报价', 'முதல் மேற்கோளை அனுப்பு'),
  order: T('Win your first order', 'Dapatkan pesanan pertama', '拿下第一张订单', 'முதல் ஆர்டரைப் பெறு'), invoice: T('Issue your first invoice', 'Keluarkan invois pertama', '开出第一张发票', 'முதல் இன்வாய்ஸை வழங்கு'),
  payment: T('Record your first payment', 'Rekod bayaran pertama', '记录第一笔付款', 'முதல் பணத்தைப் பதிவு செய்'),
}
const HREF: Record<string, string> = { price_rule: '#/settings/pricing', enquiry: '#/inbox', quote: '#/tracker/new', order: '#/jobs', invoice: '#/jobs', payment: '#/jobs' }
const N = { next: T('Next:', 'Seterusnya:', '下一步：', 'அடுத்து:'), h: T('Getting started across all businesses', 'Permulaan merentas semua perniagaan', '全平台新用户进度', 'அனைத்து வணிகங்களிலும் தொடக்கம்'), of: T('{0} reached', '{0} sampai', '{0} 已完成', '{0} அடைந்தனர்'), biz: T('Businesses', 'Perniagaan', '企业数', 'வணிகங்கள்'), few: T('A number under 5 is hidden.', 'Nombor di bawah 5 disembunyikan.', '少于 5 的数字不显示。', '5 க்குக் குறைவான எண் மறைக்கப்படும்.') }

/** One line on the owner's Home: the first thing not done yet. Nothing when all seven are done (or for anyone who is not the owner). */
export function NextStep({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<{ next: string | null }>(owner ? '/onboarding/next' : null)
  const k = s.data?.next
  if (!k || !(k in K)) return null
  const label = t(K[k as keyof typeof K])
  return <p className="oc-card mt-4 text-sm"><strong>{t(N.next)}</strong> {HREF[k] ? <a className="link" href={HREF[k]}>{label}</a> : label}</p>
}

/** Platform admin only (the endpoint answers 404 to anyone else, and then nothing is shown). */
export function FunnelCard() {
  useLang()
  const s = useFetch<{ businesses: number | string; steps: { key: string; reached: number | string }[] }>('/admin/funnel')
  if (!s.data) return null
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(N.h)}>
      <h2 className="text-lg font-semibold">{t(N.h)}</h2>
      <p className="text-sm text-muted">{t(N.biz)}: <strong>{s.data.businesses}</strong>. {t(N.few)}</p>
      <ul className="text-sm">{s.data.steps.map(x => <li key={x.key}>{t(K[x.key as keyof typeof K])}: <strong className="tabular-nums">{fill(N.of, String(x.reached))}</strong></li>)}</ul>
    </section>
  )
}
