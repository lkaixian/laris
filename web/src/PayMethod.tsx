import { t, useLang } from './i18n'
import type { Text } from './i18n'

// How money reached the shop outside LARIS. The shop's form (Order.tsx) and the customer's (CustomerOrder.tsx) share the names and the picker.
export const METHOD = {
  duitnow: { en: 'QR (DuitNow)', ms: 'QR (DuitNow)', zh: '二维码（DuitNow）', ta: 'QR (DuitNow)' },
  transfer: { en: 'Bank transfer', ms: 'Pindahan bank', zh: '银行转账', ta: 'வங்கிப் பரிமாற்றம்' },
  ewallet: { en: "Touch 'n Go or other e-wallet", ms: "Touch 'n Go atau e-dompet lain", zh: "Touch 'n Go 或其他电子钱包", ta: "Touch 'n Go அல்லது வேறு மின்-பணப்பை" },
  cash: { en: 'Cash', ms: 'Tunai', zh: '现金', ta: 'ரொக்கம்' }, cheque: { en: 'Cheque', ms: 'Cek', zh: '支票', ta: 'காசோலை' },
  card: { en: 'Card', ms: 'Kad', zh: '银行卡', ta: 'அட்டை' }, other: { en: 'Other', ms: 'Lain-lain', zh: '其他', ta: 'மற்றவை' },
} satisfies Record<string, Text>
export type Method = keyof typeof METHOD
export const methodName = (m: string) => m in METHOD ? t(METHOD[m as Method]) : m
// Today in Malaysia, where the money is received: the UTC date is still yesterday until 8 in the morning.
export const todayMY = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kuala_Lumpur' })

export function MethodPick({ label, name, value, set, only }: { label: string; name: string; value: string; set: (m: Method) => void; only?: Method[] }) {
  useLang()
  return (
    <div role="radiogroup" aria-label={label} className="grid gap-2"><span aria-hidden="true">{label}</span>
      <div className="flex flex-wrap gap-2">{(only ?? Object.keys(METHOD) as Method[]).map(m => (
        <label key={m} className="pick"><input type="radio" name={name} value={m} checked={value === m} onChange={() => set(m)} /><span>{t(METHOD[m])}</span></label>))}</div>
    </div>
  )
}
