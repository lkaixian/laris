import { ColorSelect, PlanBadge } from './PlanBadge'
import { NAME } from './Features'
import { t } from './i18n'
import type { Text } from './i18n'
import type { Custom } from './licenseSign'

// The fields of a licence outside the catalogue (src/license.py CUSTOM). Numbers are text while they are typed; blank = no limit.
export interface CustomForm { name: string; color: string; own_server: boolean; off: string[]; ai: string; photos: string; quotes: string; gb: string }
const txt = (n: number | null | undefined) => n == null ? '' : String(n)
export const formOf = (c?: Custom | null): CustomForm => ({ name: c?.name ?? '', color: c?.color ?? 'blue', own_server: c?.own_server ?? false, off: c?.off ?? [],
  ai: txt(c?.ai_month), photos: txt(c?.photos_month), quotes: txt(c?.quotes_month), gb: c?.storage_mb == null ? '' : String(c.storage_mb / 1024) })

// ponytail: a key for their own server gets one colour, because LARIS Enterprise up to 2026.0.3 refuses a key with a gradient in it. Allow it once nobody runs those.
const signedColor = (f: CustomForm) => f.own_server ? f.color.split('-')[0] : f.color

/** The signed part, or null when something is not a proper number or the name is missing. */
export function customOf(f: CustomForm): Custom | null {
  const n = (s: string, x = 1) => s.trim() === '' ? null : Math.round(Number(s) * x)
  const nums = { ai_month: n(f.ai), photos_month: n(f.photos), quotes_month: n(f.quotes), storage_mb: n(f.gb, 1024) }
  return f.name.trim() && Object.values(nums).every(v => v === null || (v >= 0 && v <= 1e8)) ? { name: f.name.trim(), color: signedColor(f), own_server: f.own_server, off: f.off, ...nums } : null
}

const LIMITS: [keyof CustomForm & ('ai' | 'photos' | 'quotes' | 'gb'), Text][] = [['ai', { en: 'AI messages a month', ms: 'Mesej AI sebulan', zh: '每月 AI 消息' }],
  ['photos', { en: 'Photo reads a month', ms: 'Bacaan foto sebulan', zh: '每月图片识别' }], ['quotes', { en: 'Quotes sent a month', ms: 'Sebut harga dihantar sebulan', zh: '每月发送报价' }],
  ['gb', { en: 'Storage, in GB', ms: 'Storan, dalam GB', zh: '存储空间（GB）' }]]

export function CustomFields({ f, set, features }: { f: CustomForm; set: (f: CustomForm) => void; features: string[] }) {
  return <>
    <label className="flex flex-col gap-1 text-sm font-semibold sm:col-span-2">{t({ en: 'Licence name, as the customer sees it', ms: 'Nama lesen, seperti dilihat pelanggan', zh: '许可证名称（客户可见）' })}
      <input className="input font-normal" maxLength={40} value={f.name} onChange={e => set({ ...f, name: e.target.value })} />
    </label>
    <div className="flex min-h-11 items-end pb-2.5">{f.name.trim() && <PlanBadge look={{ name: f.name.trim(), color: signedColor(f) }} />}</div>
    <ColorSelect value={signedColor(f)} onChange={color => set({ ...f, color })} solid={f.own_server} />
    <fieldset className="sm:col-span-3">
      <legend className="text-sm font-semibold">{t({ en: 'Limits', ms: 'Had', zh: '限额' })}</legend>
      <p className="text-sm text-muted">{t({ en: 'Leave blank for no limit. 0 means not included.', ms: 'Biarkan kosong untuk tiada had. 0 bermaksud tidak termasuk.', zh: '留空表示不限；0 表示不包含。' })}</p>
      <div className="mt-2 grid gap-3 sm:grid-cols-2">
        {LIMITS.map(([k, name]) => <label key={k} className="flex flex-col gap-1 text-sm font-semibold">{t(name)}
          <input className="input font-normal" type="number" inputMode="decimal" min={0} step={k === 'gb' ? 'any' : 1} value={f[k]} onChange={e => set({ ...f, [k]: e.target.value })} placeholder={t({ en: 'No limit', ms: 'Tiada had', zh: '不限' })} />
        </label>)}
      </div>
    </fieldset>
    <fieldset className="sm:col-span-3">
      <legend className="text-sm font-semibold">{t({ en: 'Parts of LARIS they may use', ms: 'Bahagian LARIS yang boleh digunakan', zh: '可使用的功能' })}</legend>
      <p className="text-sm text-muted">{t({ en: 'Unticked parts are hidden and closed for changes; the owner cannot switch them on. Quotes, customers and the catalogue are always included.', ms: 'Bahagian yang tidak ditanda disembunyikan dan ditutup untuk perubahan; pemilik tidak boleh menghidupkannya. Sebut harga, pelanggan dan katalog sentiasa termasuk.', zh: '未勾选的功能会被隐藏且不可更改，所有者无法自行开启。报价、客户和产品目录始终包含。' })}</p>
      <div className="grid sm:grid-cols-2">
        {features.map(k => <label key={k} className="flex min-h-11 items-center gap-2 text-sm">
          <input type="checkbox" className="size-4" checked={!f.off.includes(k)} onChange={e => set({ ...f, off: e.target.checked ? f.off.filter(x => x !== k) : [...f.off, k] })} />{NAME[k] ? t(NAME[k]) : k}
        </label>)}
      </div>
    </fieldset>
    <label className="flex min-h-11 items-center gap-2 text-sm sm:col-span-3">
      <input type="checkbox" className="size-4 shrink-0" checked={f.own_server} onChange={e => set({ ...f, own_server: e.target.checked })} />
      {t({ en: 'For their own server (LARIS Enterprise), not this website', ms: 'Untuk pelayan mereka sendiri (LARIS Enterprise), bukan laman web ini', zh: '用于其自己的服务器（LARIS Enterprise），而非本网站' })}
    </label>
  </>
}
