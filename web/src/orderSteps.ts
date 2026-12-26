type St = 'todo' | 'doing' | 'done'
export interface StepsIn {
  status: St; stages: { status: St }[]; deliveries: { status: 'issued' | 'signed' }[]
  documents?: { kind: string }[]; pay?: { what: 'deposit' | 'balance' } | null; balance?: string | null
}
type Key = 'ok' | 'dep' | 'make' | 'go' | 'paid'
/** The steps a customer's order really has (no deposit step without a proforma, no payment steps on a link without prices), each done, now or next. */
export function stepsOf(v: StepsIn): { key: Key; at: 'done' | 'now' | 'next' }[] {
  const sent = v.deliveries.length > 0, got = sent && v.deliveries.every(d => d.status === 'signed')
  const list: { key: Key; done: boolean; now: boolean }[] = [
    { key: 'ok', done: true, now: false }, ...(v.documents?.some(d => d.kind === 'proforma') ? [{ key: 'dep' as const, done: v.pay?.what !== 'deposit', now: true }] : []),
    { key: 'make', done: v.status === 'done' || got, now: v.status === 'doing' || v.stages.some(s => s.status !== 'todo') }, { key: 'go', done: got && v.status === 'done', now: sent },
    ...(v.balance !== undefined ? [{ key: 'paid' as const, done: v.balance !== null && Number(v.balance) <= 0, now: v.pay?.what === 'balance' }] : [])]
  const first = list.findIndex(s => !s.done)
  return list.map((s, i) => ({ key: s.key, at: s.done ? 'done' : s.now || i === first ? 'now' : 'next' }))
}
