import { useState } from 'react'
import { api, can } from './api'
import { Async, msg, rm, useFetch, PageSetup } from './ui'
import { svgSrc } from './payPng'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's side of the supplier portal (src/api/portal.py): the link of one supplier, and the price updates waiting for approval.
const S = {
  h: { en: 'Supplier link', ms: 'Pautan pembekal', zh: '供应商链接', ta: 'சப்ளையர் இணைப்பு' },
  hint: { en: 'The supplier sees the orders you sent them, confirms them and proposes new prices. Copy the link and send it yourself; it is shown once. If they use LARIS too, they can paste it into their own and take your orders without typing.', ms: 'Pembekal melihat pesanan yang anda hantar, mengesahkannya dan mencadangkan harga baharu. Salin pautan dan hantar sendiri; ia dipaparkan sekali sahaja. Jika mereka juga guna LARIS, mereka boleh menampalnya di LARIS sendiri dan mengambil pesanan anda tanpa menaip.', zh: '供应商可查看您发出的订单、确认订单并提出新价格。请复制链接自行发送；仅显示一次。如果对方也使用 LARIS，可粘贴到自己的系统，直接接收您的订单，无需输入。', ta: 'சப்ளையர் நீங்கள் அனுப்பிய ஆர்டர்களைப் பார்த்து உறுதிசெய்து புதிய விலைகளை முன்மொழியலாம். இணைப்பை நகலெடுத்து நீங்களே அனுப்புங்கள்; ஒருமுறை மட்டுமே காட்டப்படும். அவர்களும் LARIS பயன்படுத்தினால், அதைத் தங்கள் LARIS இல் ஒட்டி உங்கள் ஆர்டர்களைத் தட்டச்சு இல்லாமல் எடுத்துக்கொள்ளலாம்.' },
  make: { en: 'Create new link', ms: 'Cipta pautan baharu', zh: '生成新链接', ta: 'புதிய இணைப்பு' }, revoke: { en: 'Revoke link', ms: 'Batalkan pautan', zh: '撤销链接', ta: 'இணைப்பை ரத்துசெய்' },
  active: { en: 'A link is active until', ms: 'Pautan aktif sehingga', zh: '链接有效期至', ta: 'இணைப்பு செல்லுபடியாகும் வரை' }, none: { en: 'No active link.', ms: 'Tiada pautan aktif.', zh: '没有有效链接。', ta: 'செயலில் இணைப்பு இல்லை.' },
  updates: { en: 'Price updates from suppliers', ms: 'Kemas kini harga daripada pembekal', zh: '供应商提交的价格更新', ta: 'சப்ளையர் விலைப் புதுப்பிப்புகள்' },
  after: { en: 'Approving changes the offer. To price new quotes with it, write the offer to the cost book.', ms: 'Kelulusan mengubah tawaran. Untuk menggunakannya dalam sebut harga baharu, tulis tawaran itu ke buku kos.', zh: '批准后更新报价。要用于新报价单，请将该报价写入成本簿。', ta: 'ஒப்புதல் சலுகையை மாற்றும். புதிய மேற்கோள்களுக்கு, சலுகையைச் செலவுப் புத்தகத்தில் எழுதவும்.' },
  qr: { en: 'QR code of this link', ms: 'Kod QR pautan ini', zh: '此链接的二维码', ta: 'இந்த இணைப்பின் QR குறியீடு' }, qrHow: { en: 'They can scan it with their phone\'s camera.', ms: 'Mereka boleh mengimbasnya dengan kamera telefon.', zh: '对方可用手机相机扫描。', ta: 'அவர்கள் தங்கள் தொலைபேசி கேமராவால் ஸ்கேன் செய்யலாம்.' },
  approve: { en: 'Approve', ms: 'Lulus', zh: '批准', ta: 'ஒப்புக்கொள்' }, reject: { en: 'Reject', ms: 'Tolak', zh: '拒绝', ta: 'நிராகரி' },
} satisfies Record<string, Text>

// One secret link: whether one is active, make a new one (shown once), revoke. `path` is its API, e.g. /suppliers/<id>/portal-link.
export function LinkCard({ path, title, hint, option }: { path: string; title: Text; hint: Text; option?: { label: Text; query: string } }) {
  useLang()
  const s = useFetch<{ link: { expires_at: string } | null }>(path)
  const toast = useToast()
  const [url, setUrl] = useState('')
  const [qr, setQr] = useState<string | null>()
  const [opt, setOpt] = useState(false)
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  return (
    <PageSetup title={t(title)} icon="key"><p className="text-muted text-sm">{t(hint)}</p>
      <Async s={s}><p className="text-sm">{s.data?.link ? `${t(S.active)} ${new Date(s.data.link.expires_at).toLocaleDateString(locale())}` : t(S.none)}</p></Async>
      {url && <input className="input" readOnly value={url} aria-label={t(title)} onFocus={e => e.target.select()} />}
      {url && qr && <figure className="grid justify-items-start gap-1"><img className="size-48 bg-white p-2" alt={t(S.qr)} src={svgSrc(qr)} /><figcaption className="text-sm text-muted">{t(S.qrHow)}</figcaption></figure>}
      {option && <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={opt} onChange={e => setOpt(e.target.checked)} />{t(option.label)}</label>}
      <div className="flex gap-2">
        <button type="button" className="btn" onClick={() => void go(api<{ path: string; qr?: string | null }>('POST', opt && option ? `${path}?${option.query}` : path).then(x => { setUrl(location.origin + x.path); setQr(x.qr) }))}>{t(S.make)}</button>
        {s.data?.link && <button type="button" className="btn" onClick={() => void go(api('DELETE', path).then(() => setUrl('')))}>{t(S.revoke)}</button>}
      </div>
    </PageSetup>
  )
}

export const PortalLink = ({ sid }: { sid: string }) => <LinkCard path={`/suppliers/${sid}/portal-link`} title={S.h} hint={S.hint} />

function Updates({ owner }: { owner: boolean }) {
  const s = useFetch<{ id: string; vendor: string; product: string; pack_label: string; min_packs: number; price: string; old_price: string | null; note: string | null }[]>('/portal-updates')
  const toast = useToast()
  const decide = (id: string, approve: boolean) => void api('POST', `/portal-updates/${id}/decide`, { approve }).then(s.reload).catch(e => toast.error(msg(e)))
  if (!s.data?.length) return null
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(S.updates)}>
      <h2 className="text-lg font-semibold">{t(S.updates)}</h2><p className="text-muted text-sm">{t(S.after)}</p>
      <ul className="grid gap-2">{s.data.map(u => <li key={u.id} className="flex flex-wrap items-center gap-3 text-sm">
        <span className="font-semibold">{u.vendor}</span><span>{u.product} ({u.pack_label}, {u.min_packs}+)</span><span className="tabular-nums">{rm(u.old_price)} → {rm(u.price)}</span>
        {u.note && <span className="text-muted">{u.note}</span>}
        {owner && <><button type="button" className="btn" onClick={() => decide(u.id, true)}>{t(S.approve)}</button><button type="button" className="btn" onClick={() => decide(u.id, false)}>{t(S.reject)}</button></>}</li>)}</ul>
    </section>
  )
}

export const PriceUpdates = ({ owner }: { owner: boolean }) => (can('view_costs') ? <Updates owner={owner} /> : null)
