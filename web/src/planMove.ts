// Which way a plan is from the one the business has, and what the address of the checkout page says (#/purchase?plan=pro&per=year).
export const PLAN_ORDER = ['free', 'starter', 'standard', 'pro', 'enterprise']  // small to large, the keys of src/license.py
export type Move = 'now' | 'up' | 'down' | 'choose'
export const planMove = (cur: string | null | undefined, key: string): Move => {
  const a = PLAN_ORDER.indexOf(cur ?? ''), b = PLAN_ORDER.indexOf(key)
  return a < 0 ? 'choose' : a === b ? 'now' : b > a ? 'up' : 'down'  // no plan yet, or a custom one: neither up nor down
}
export type Per = 'month' | 'year'
// Prices and online payment are for Malaysia (Billplz takes ringgit only). Anywhere else the price is agreed with us.
export type Region = 'my' | 'sg' | 'global'
export const buyLink = (plan: string, per: Per, region: Region = 'my') => `#/purchase?plan=${plan}${per === 'year' ? '&per=year' : ''}${region === 'my' ? '' : `&for=${region}`}`
export const buying = (hash: string): { plan: string | null; per: Per; region: Region } => {
  const q = new URLSearchParams(hash.split('?')[1] ?? ''), plan = q.get('plan') ?? '', r = q.get('for')
  return { plan: PLAN_ORDER.includes(plan) ? plan : null, per: q.get('per') === 'year' ? 'year' : 'month', region: r === 'sg' || r === 'global' ? r : 'my' }
}
