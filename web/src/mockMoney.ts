// Mock mode for the money screens: receivables (src/api/receivables.py), DuitNow (payment_qr.py), accounting.py, einvoice.py. SAMPLE data only; the rules are tested against the real API.
import { ApiError } from './api'

const day = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10)
const INVOICES = [
  { job_id: 'job-2', invoice_no: 'INV-2026-0002', customer: 'SAMPLE Warung Ali', due_on: day(-40), days_overdue: 40, bucket: '31-60', balance: '250.00' },
  { job_id: 'job-1', invoice_no: 'INV-2026-0003', customer: 'SAMPLE Customer (synthetic)', due_on: day(10), days_overdue: 0, bucket: 'current', balance: '1200.00' },
]
let auto = false
const SAMPLE_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="#fff" stroke="#000"/><text x="50" y="54" font-size="11" text-anchor="middle">SAMPLE QR</text></svg>'  // not a scannable code: demo mode only marks where the server's QR goes
let payCodes: { id: string; as_is: boolean; [k: string]: unknown }[] = []
let einvoice: Record<string, unknown> = {}

export function mockMoney(method: string, p: string, _q: string, owner: boolean, body: Record<string, unknown>): unknown {
  const pay = () => { if (!owner) throw new ApiError(403, 'permission_required', 'You need the Record payments permission.') }
  const own = () => { if (!owner) throw new ApiError(403, 'owner_only', 'owner role required') }
  if (p === '/receivables/aging') {
    pay()
    const zero = { current: '0.00', '1-30': '0.00', '31-60': '0.00', '61-90': '0.00', '90+': '0.00' }
    return { as_of: day(0), buckets: Object.keys(zero), totals: { ...zero, current: '1200.00', '31-60': '250.00' }, outstanding: '1450.00', overdue: '250.00', invoices: INVOICES,
      customers: INVOICES.map(i => ({ customer: i.customer, total: i.balance, buckets: { ...zero, [i.bucket]: i.balance } })) }
  }
  if (p === '/receivables/aging.csv') { pay(); return new Blob(['Invoice,Customer,Due date,Days overdue,Bucket,Balance (RM)\r\n' + INVOICES.map(i => `${i.invoice_no},${i.customer},${i.due_on},${i.days_overdue},${i.bucket},${i.balance}`).join('\r\n')], { type: 'text/csv' }) }
  if (p === '/settings/payment-reminders') {
    if (method === 'PUT') { own(); auto = !!body.enabled }
    return { enabled: auto, ladder: { 1: -3, 2: 7, 3: 14, 4: 30 } }
  }
  if (p === '/receivables/reminders/run') {
    own()
    return { dry_run: !!body.dry_run, reminders: [{ invoice_no: 'INV-2026-0002', customer: 'SAMPLE Warung Ali', level: 4, days_overdue: 40, balance: '250.00', status: body.dry_run ? 'would_send' : 'sent', detail: null }] }
  }
  if (p.startsWith('/settings/duitnow')) {
    const id = p.split('/')[3]
    if (method === 'GET') pay(); else own()
    if (method === 'POST') { if (payCodes.length >= 5) throw new ApiError(409, 'too_many', '5 QR codes are saved already. Remove one first'); payCodes = [...payCodes, { id: `qr-${Date.now()}`, label: `SAMPLE QR ${payCodes.length + 1}`, merchant: 'SAMPLE Kedai Maju', bank: 'Maybank', duitnow: true, fixed: false, as_is: false, text: null, svg: SAMPLE_SVG }] }
    if (method === 'PUT') payCodes = payCodes.map(c => c.id === id ? { ...c, ...body } : c)
    if (method === 'DELETE') payCodes = payCodes.filter(c => c.id !== id)
    return { configured: payCodes.length > 0, max: 5, codes: payCodes }
  }
  if (/^\/jobs\/[^/]+\/pay-qr$/.test(p)) {
    pay()
    const q = new URLSearchParams(_q), code = payCodes.find(c => c.id === q.get('code')) ?? payCodes[0]
    if (!code) throw new ApiError(409, 'duitnow_off', 'No payment QR is saved. The owner can add one under Settings, Getting paid.')
    return { payload: 'SAMPLE', svg: SAMPLE_SVG, amount: q.get('amount') ?? '1200.00', balance: '1200.00', reference: 'INV-2026-0003', merchant: 'SAMPLE Kedai Maju', bank: 'Maybank', amount_in_qr: !code.as_is }
  }
  if (p === '/accounting/formats') {
    pay()
    return [{ key: 'generic', label: 'Generic CSV (map the columns in SQL Account, AutoCount or Bukku on first import)', mapped: true }, { key: 'xero', label: 'Xero: Sales Invoices import', mapped: false }, { key: 'quickbooks', label: 'QuickBooks Online: invoice import', mapped: false }]
  }
  if (p === '/accounting/export') { pay(); return new Blob([`SAMPLE ${new URLSearchParams(_q).get('kind')} export (mock mode)\r\n`], { type: 'text/csv' }) }
  // MyInvois: demo mode is never connected, so the screens show that state; nothing can be sent
  if (p === '/settings/einvoice') {
    own()
    if (method === 'PUT') einvoice = body
    return { ...einvoice, configured: !!einvoice.tin, connected: false }
  }
  if (p === '/einvoice') { own(); return [] }
  if (p === '/einvoice/consolidated' && body.dry_run) { own(); return { dry_run: true, doc_no: `CONS-${body.month}`, invoices: [], totals: { payable: '0.00' }, problems: ['SAMPLE: demo mode has no invoices to consolidate.'], ready: false } }
  if (/^\/deal-docs\/[^/]+\/einvoice$/.test(p)) { own(); return { ready: false, problems: ['SAMPLE: the customer has no TIN on file.'], submission: null, environment: 'sandbox' } }
  return undefined
}
