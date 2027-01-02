import { useState } from 'react'
import { api } from './api'
import { msg } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

export type PlanLook = { name: string; color: string; to?: string }  // color: one name, or two joined ("blue-purple") for a gradient; /me sends the second as `to`
// Solid colours with their own text, so the badge reads the same (4.5 to 1 or more) on every theme. The names are COLORS in src/license.py.
const PAINT: Record<string, [bg: string, ink: string, name: Text]> = {
  gray: ['#5f6773', '#fff', { en: 'Grey', ms: 'Kelabu', zh: '灰色' }], yellow: ['#facc15', '#3b2a00', { en: 'Yellow', ms: 'Kuning', zh: '黄色' }],
  red: ['#b91c1c', '#fff', { en: 'Red', ms: 'Merah', zh: '红色' }], purple: ['#6d28d9', '#fff', { en: 'Purple', ms: 'Ungu', zh: '紫色' }],
  blue: ['#1d4ed8', '#fff', { en: 'Blue', ms: 'Biru', zh: '蓝色' }], green: ['#166534', '#fff', { en: 'Green', ms: 'Hijau', zh: '绿色' }],
  amber: ['#f59e0b', '#3b2a00', { en: 'Amber', ms: 'Ambar', zh: '琥珀色' }], orange: ['#b23a0a', '#fff', { en: 'Orange', ms: 'Jingga', zh: '橙色' }], pink: ['#be185d', '#fff', { en: 'Pink', ms: 'Merah jambu', zh: '粉色' }],
  teal: ['#0f6b64', '#fff', { en: 'Teal', ms: 'Hijau kebiruan', zh: '蓝绿色' }],
}
export const NAMES: Record<string, string> = { free: 'Free', starter: 'Lite', standard: 'Standard', pro: 'Pro', enterprise: 'Enterprise', custom: 'Custom' }  // src/license.py PLANS
const ownName = (k: string) => k.startsWith('custom:') ? k.slice(7) : NAMES[k]  // src/license.py look_key
export const planName = (plan: string, custom?: { name: string } | null) => custom?.name ?? NAMES[plan] ?? plan

export function PlanBadge({ look }: { look?: PlanLook | null }) {
  const [a, b] = look ? `${look.color}-${look.to ?? ''}`.split('-').map(k => PAINT[k]) : []
  const p = a && [b ? `linear-gradient(90deg, ${a[0]}, ${b[0]})` : a[0], a[1]]
  return p && look ? <span className="inline-block max-w-40 shrink-0 truncate rounded-xs px-1.5 py-0.5 align-middle text-xs font-semibold" style={{ background: p[0], color: p[1] }}>{look.name}</span> : null
}

// Two fields: the colour, and the one it blends into (only those that take the same text colour, see src/license.py). `solid`: no blend offered.
export function ColorSelect({ value, onChange, of, solid }: { value: string; onChange: (v: string) => void; of?: string; solid?: boolean }) {
  const [a, b = ''] = value.split('-')
  const same = (k: string) => PAINT[k]?.[1] === PAINT[a]?.[1]
  const pick = (label: Text, v: string, none: Text, keys: string[], set: (v: string) => void, noneKey: string) => (
    <label className="flex flex-col gap-1 text-sm font-semibold">{t(label)}
      <select className="input font-normal" value={v} onChange={e => set(e.target.value)} aria-label={of && `${of}: ${t(label)}`}>
        <option value={noneKey}>{t(none)}</option>
        {keys.map(k => <option key={k} value={k}>{t(PAINT[k][2])}</option>)}
      </select>
    </label>)
  return <>
    {pick({ en: 'Badge colour', ms: 'Warna lencana', zh: '徽章颜色' }, a, { en: 'No badge', ms: 'Tiada lencana', zh: '不显示' }, Object.keys(PAINT), k => onChange(b && k !== b && PAINT[k]?.[1] === PAINT[b][1] ? `${k}-${b}` : k), 'none')}
    {a !== 'none' && !solid && pick({ en: 'Blends into', ms: 'Beralih ke', zh: '渐变至' }, b, { en: 'No gradient', ms: 'Tiada gradien', zh: '无渐变' }, Object.keys(PAINT).filter(k => k !== a && same(k)), k => onChange(k ? `${a}-${k}` : a), '')}
  </>
}

// Operator page: the look of each plan's badge and of each custom licence's, for everyone on this server.
export function BadgeSettings({ saved }: { saved: Record<string, PlanLook> }) {
  useLang()
  const [looks, setLooks] = useState(saved)
  const [busy, setBusy] = useState(false)
  const toast = useToast()
  const set = (k: string, v: Partial<PlanLook>) => setLooks({ ...looks, [k]: { ...looks[k], ...v } })
  const save = async () => {
    setBusy(true)
    try {
      await api('PUT', '/license/admin/badges', looks)
      toast(t({ en: 'Badges saved.', ms: 'Lencana disimpan.', zh: '徽章已保存。' })); dispatchEvent(new Event('laris:perms'))
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  return (
    <details className="card mt-6">
      <summary className="cursor-pointer text-lg font-semibold">{t({ en: 'Plan badges', ms: 'Lencana pelan', zh: '套餐徽章' })}</summary>
      <p className="mt-1 text-sm text-muted">{t({ en: 'Shown beside the account name for everyone on this server. Changing a name is not recommended: the Pricing page, bills and emails keep the plan\'s own name.', ms: 'Ditunjukkan di sebelah nama akaun untuk semua pada pelayan ini. Menukar nama tidak digalakkan: halaman Harga, bil dan e-mel mengekalkan nama asal pelan.', zh: '显示在此服务器所有用户的账户名旁。不建议更改名称：定价页面、账单和邮件仍使用套餐原名。' })}</p>
      <form className="mt-3 grid gap-4" onSubmit={e => { e.preventDefault(); if (!busy) void save() }}>
        {Object.keys(looks).map(k => ({ k, own: ownName(k) })).map(({ k, own }) => (
          <fieldset key={k} className="grid items-end gap-x-3 gap-y-2 sm:grid-cols-[9rem_1fr_1fr] lg:grid-cols-[11rem_1fr_1fr_1fr]">
            <legend className="sr-only">{own}</legend>
            <div className="flex min-h-11 flex-wrap items-center gap-2 text-sm font-semibold">{looks[k].color === 'none' ? <>{own} <span className="font-normal text-muted">{t({ en: 'no badge', ms: 'tiada lencana', zh: '不显示' })}</span></> : <PlanBadge look={{ ...looks[k], name: looks[k].name || own }} />}</div>
            <ColorSelect value={looks[k].color} onChange={color => set(k, { color })} of={own} />
            <label className="flex flex-col gap-1 text-sm font-semibold sm:col-start-2 lg:col-start-4">{t({ en: 'Name', ms: 'Nama', zh: '名称' })}<input className="input font-normal" maxLength={own === NAMES[k] ? 20 : 40} placeholder={own} value={looks[k].name} onChange={e => set(k, { name: e.target.value })} aria-label={`${own}: ${t({ en: 'Name', ms: 'Nama', zh: '名称' })}`} /></label>
          </fieldset>
        ))}
        <div><button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{t({ en: 'Save badges', ms: 'Simpan lencana', zh: '保存徽章' })}</button></div>
      </form>
    </details>
  )
}
