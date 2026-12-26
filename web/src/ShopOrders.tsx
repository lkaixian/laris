import { useState } from 'react'
import { api, can } from './api'
import { ConfirmDialog } from './kit'
import { Async, PageSetup, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { todayMY } from './PayMethod'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// LARIS Connect (src/api/connect.py): orders from other shops that use LARIS, read from their supplier page and taken with one press.
const S = {
  h: { en: 'Orders from other LARIS shops', ms: 'Pesanan daripada kedai LARIS lain', zh: '来自其他 LARIS 商店的订单', ta: 'மற்ற LARIS கடைகளின் ஆர்டர்கள்' },
  hint: { en: 'A customer who uses LARIS can send you their supplier link. Paste it once, and their orders appear here with nothing to type. They see only your delivery date and note.', ms: 'Pelanggan yang menggunakan LARIS boleh menghantar pautan pembekal mereka. Tampal sekali, dan pesanan mereka muncul di sini tanpa perlu menaip. Mereka hanya nampak tarikh hantar dan nota anda.', zh: '使用 LARIS 的客户可以把供应商链接发给您。粘贴一次，他们的订单就会显示在这里，无需重新输入。对方只会看到您的交货日期和备注。', ta: 'LARIS பயன்படுத்தும் வாடிக்கையாளர் தங்கள் சப்ளையர் இணைப்பை உங்களுக்கு அனுப்பலாம். ஒருமுறை ஒட்டினால் போதும்; அவர்களின் ஆர்டர்கள் இங்கே தோன்றும். உங்கள் வழங்கல் தேதியும் குறிப்பும் மட்டுமே அவர்களுக்குத் தெரியும்.' },
  link: { en: 'Their supplier link', ms: 'Pautan pembekal mereka', zh: '对方的供应商链接', ta: 'அவர்களின் சப்ளையர் இணைப்பு' },
  add: { en: 'Connect this shop', ms: 'Sambung kedai ini', zh: '连接此商店', ta: 'இந்தக் கடையை இணை' },
  added: { en: 'Connected to {0}', ms: 'Disambung dengan {0}', zh: '已连接 {0}', ta: '{0} உடன் இணைக்கப்பட்டது' },
  see: { en: 'See their orders', ms: 'Lihat pesanan mereka', zh: '查看他们的订单', ta: 'அவர்களின் ஆர்டர்களைப் பார்' }, hide: { en: 'Hide orders', ms: 'Sembunyikan pesanan', zh: '收起订单', ta: 'ஆர்டர்களை மறை' },
  dropAsk: { en: 'Orders you have taken stay. To connect again you need their link once more.', ms: 'Pesanan yang sudah diambil kekal. Untuk menyambung semula anda perlukan pautan mereka sekali lagi.', zh: '已接收的订单会保留。若要重新连接，需要再次取得对方的链接。', ta: 'எடுத்த ஆர்டர்கள் அப்படியே இருக்கும். மீண்டும் இணைக்க அவர்களின் இணைப்பு மறுபடியும் தேவை.' },
  drop: { en: 'Disconnect', ms: 'Putuskan sambungan', zh: '断开连接', ta: 'இணைப்பைத் துண்டி' },
  none: { en: 'They have no open orders for you.', ms: 'Tiada pesanan terbuka untuk anda.', zh: '他们目前没有给您的未完成订单。', ta: 'உங்களுக்கான திறந்த ஆர்டர்கள் இல்லை.' },
  want: { en: 'They want it by {0}', ms: 'Mereka mahu sebelum {0}', zh: '对方希望在 {0} 前收到', ta: '{0} க்குள் வேண்டும்' }, total: { en: 'Total', ms: 'Jumlah', zh: '合计', ta: 'மொத்தம்' },
  date: { en: 'Delivery date you promise', ms: 'Tarikh hantar yang anda janjikan', zh: '您承诺的交货日期', ta: 'நீங்கள் உறுதியளிக்கும் வழங்கல் தேதி' }, note: { en: 'Note to them (optional)', ms: 'Nota kepada mereka (pilihan)', zh: '给对方的备注（可选）', ta: 'அவர்களுக்கான குறிப்பு (விருப்பம்)' },
  take: { en: 'Add to my orders and confirm', ms: 'Tambah ke pesanan saya dan sahkan', zh: '加入我的订单并确认', ta: 'என் ஆர்டர்களில் சேர்த்து உறுதிசெய்' },
  taken: { en: 'In your orders as {0}', ms: 'Dalam pesanan anda sebagai {0}', zh: '已在您的订单中：{0}', ta: 'உங்கள் ஆர்டர்களில் {0}' },
  done: { en: '{0} added. They have been told.', ms: '{0} ditambah. Mereka telah dimaklumkan.', zh: '已添加 {0}，并已通知对方。', ta: '{0} சேர்க்கப்பட்டது. அவர்களுக்குத் தெரிவிக்கப்பட்டது.' },
  differs: { en: 'Your total and theirs are not the same. Check the order.', ms: 'Jumlah anda dan jumlah mereka tidak sama. Semak pesanan itu.', zh: '您的合计与对方的不一致，请检查订单。', ta: 'உங்கள் மொத்தமும் அவர்களுடையதும் ஒன்றல்ல. ஆர்டரைச் சரிபார்க்கவும்.' },
} satisfies Record<string, Text>

interface Shop { id: string; name: string; host: string }
interface Order { id: string; doc_no: string; status: string; total: string; expected_on: string | null; lines: { description: string; qty: string; uom: string | null; unit_price: string }[]; taken: { doc_no: string; job_id: string | null } | null }
const day = (d: string) => new Date(d + 'T00:00:00').toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' })

function Orders({ shop, owner, onTaken }: { shop: Shop; owner: boolean; onTaken: () => void }) {
  const s = useFetch<Order[]>(`/shops/${shop.id}/orders`)
  const toast = useToast()
  const [busy, setBusy] = useState('')
  const take = async (o: Order, f: FormData) => {
    setBusy(o.id)
    try {
      const r = await api<{ doc_no: string; same_total: boolean }>('POST', `/shops/${shop.id}/orders/${o.id}/take`, { delivery_date: f.get('date') || null, note: f.get('note') || null })
      toast(t(S.done).replace('{0}', r.doc_no)); if (!r.same_total) toast.error(t(S.differs))
      s.reload(); onTaken()
    } catch (e) { toast.error(msg(e)) } finally { setBusy('') }
  }
  return (
    <Async s={s} empty={s.data?.length === 0} emptyText={t(S.none)}>
      <ul className="grid gap-3">{(s.data ?? []).map(o => <li key={o.id} className="grid gap-2 border-t border-hairline pt-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2"><h3 className="font-semibold">{o.doc_no}</h3><span className="font-semibold tabular-nums">{t(S.total)}: {rm(o.total)}</span></div>
        <ul className="grid gap-1 text-sm">{o.lines.map((l, i) => <li key={i}>{l.description}: {Number(l.qty)} {l.uom} × {rm(l.unit_price)}</li>)}</ul>
        {o.expected_on && <p className="text-sm text-muted">{t(S.want).replace('{0}', day(o.expected_on))}</p>}
        {o.taken ? <p className="text-sm">{o.taken.job_id ? <a className="link" href={`#/deals/${o.taken.job_id}`}>{t(S.taken).replace('{0}', o.taken.doc_no)}</a> : t(S.taken).replace('{0}', o.taken.doc_no)}</p>
          : owner && o.status !== 'received' && <form className="flex flex-wrap items-end gap-3" onSubmit={e => { e.preventDefault(); void take(o, new FormData(e.currentTarget)) }}>
            <label className="grid gap-1 text-sm"><span>{t(S.date)}</span><input className="input" type="date" name="date" min={todayMY()} defaultValue={o.expected_on && o.expected_on >= todayMY() ? o.expected_on : ''} required /></label>
            <label className="grid min-w-0 flex-1 gap-1 text-sm"><span>{t(S.note)}</span><input className="input" name="note" maxLength={300} /></label>
            <button className="btn btn-primary" disabled={!!busy}>{t(S.take)}</button>
          </form>}
      </li>)}</ul>
    </Async>
  )
}

function Shops({ owner, onTaken }: { owner: boolean; onTaken: () => void }) {
  useLang()
  const s = useFetch<Shop[]>('/shops')
  const toast = useToast()
  const [open, setOpen] = useState('')
  const [link, setLink] = useState('')
  const [busy, setBusy] = useState(false)
  const [drop, setDrop] = useState<Shop>()
  const run = async (f: () => Promise<void>) => { setBusy(true); try { await f(); s.reload() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) } }
  const add = () => run(async () => { const r = await api<Shop>('POST', '/shops', { supplier_link: link.trim() }); setLink(''); setOpen(r.id); toast(t(S.added).replace('{0}', r.name)) })
  if (!owner && !s.data?.length) return null  // only the owner can connect a shop
  return (
    <PageSetup key={s.data ? 'ready' : 'wait'} title={t(S.h)} icon="contacts" open={!!s.data?.length}>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      {(s.data ?? []).map(x => <section key={x.id} aria-label={x.name} className="grid gap-2">
        <div className="flex flex-wrap items-center gap-2"><span className="min-w-0 flex-1"><b>{x.name}</b> <span className="text-sm text-muted">{x.host}</span></span>
          <button type="button" className="btn" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? '' : x.id)}>{t(open === x.id ? S.hide : S.see)}</button>
          {owner && <button type="button" className="btn" disabled={busy} onClick={() => setDrop(x)}>{t(S.drop)}</button>}</div>
        {open === x.id && <Orders shop={x} owner={owner} onTaken={onTaken} />}
      </section>)}
      {owner && <form className="flex flex-wrap items-end gap-3" onSubmit={e => { e.preventDefault(); void add() }}>
        <label className="grid min-w-0 flex-1 gap-1 text-sm"><span>{t(S.link)}</span><input className="input" type="url" value={link} onChange={e => setLink(e.target.value)} placeholder="https://…/#/s/…" maxLength={600} autoComplete="off" required /></label>
        <button className="btn" disabled={busy || !link.trim()}>{t(S.add)}</button></form>}
    <ConfirmDialog open={!!drop} title={`${t(S.drop)}: ${drop?.name ?? ''}`} body={t(S.dropAsk)} confirmLabel={t(S.drop)} danger onCancel={() => setDrop(undefined)}
      onConfirm={() => { const id = drop?.id; setDrop(undefined); void run(async () => { await api('DELETE', `/shops/${id}`) }) }} />
    </PageSetup>
  )
}

export const ShopOrders = (p: { owner: boolean; onTaken: () => void }) => can('manage_contacts') ? <Shops {...p} /> : null
