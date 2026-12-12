// The business address and bank details are each one text field on the server (printed on quotes). These split it into boxes and join it back.
// Joined with commas, so text typed before these boxes existed still prints and reads the same.
export const STATES = ['Johor', 'Kedah', 'Kelantan', 'Melaka', 'Negeri Sembilan', 'Pahang', 'Perak', 'Perlis', 'Pulau Pinang', 'Sabah', 'Sarawak', 'Selangor', 'Terengganu', 'Kuala Lumpur', 'Labuan', 'Putrajaya', 'Singapore']
export interface Address { street: string; postcode: string; city: string; state: string }
export interface Bank { bank: string; holder: string; account: string }

export function parseAddress(s: string): Address {
  const parts = s.split(/[,\n]/).map(x => x.trim()).filter(Boolean)
  const state = STATES.find(x => x.toLowerCase() === parts.at(-1)?.toLowerCase()) ?? ''
  if (state) parts.pop()
  const m = parts.at(-1)?.match(/^(\d{5,6})\b\s*(.*)$/)
  if (m) parts.pop()
  return { street: parts.join(', '), postcode: m?.[1] ?? '', city: m?.[2] ?? '', state }
}
// While typing, the street keeps what was typed (a trailing comma or space must not vanish under the cursor).
export const joinAddress = (a: Address) => [a.street, [a.postcode, a.city].filter(x => x.trim()).join(' '), a.state].filter(x => x.trim()).join(', ')

const HOLDER = 'Account name: ', ACCOUNT = 'Account no: '
export function parseBank(s: string): Bank {
  const out: Bank = { bank: '', holder: '', account: '' }
  const rest: string[] = []
  for (const part of s.split(/[,\n]/).map(x => x.trim()).filter(Boolean)) {
    if (part.startsWith(HOLDER.trim())) out.holder = part.slice(HOLDER.length - 1).trim()
    else if (part.startsWith(ACCOUNT.trim())) out.account = part.slice(ACCOUNT.length - 1).trim()
    else rest.push(part)
  }
  return { ...out, bank: rest.join(', ') }
}
export const joinBank = (b: Bank) => [b.bank, b.holder.trim() && HOLDER + b.holder, b.account.trim() && ACCOUNT + b.account].filter(Boolean).join(', ')
