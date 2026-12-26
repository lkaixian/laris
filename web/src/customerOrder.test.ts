import assert from 'node:assert/strict'
import { test } from 'node:test'
import { stepsOf } from './orderSteps.ts'

const at = (v: Parameters<typeof stepsOf>[0]) => stepsOf(v).map(s => `${s.key}:${s.at}`).join(' ')
const base = { status: 'todo' as const, stages: [], deliveries: [], documents: [], pay: null, balance: '300' }
const pf = [{ kind: 'proforma' }], inv = [...pf, { kind: 'invoice' }]

test('an order moves through its steps one at a time', () => {
  assert.equal(at(base), 'ok:done make:now go:next paid:next')
  assert.equal(at({ ...base, documents: pf, pay: { what: 'deposit' } }), 'ok:done dep:now make:next go:next paid:next')
  assert.equal(at({ ...base, documents: pf, status: 'doing', balance: '150' }), 'ok:done dep:done make:now go:next paid:next')
  assert.equal(at({ ...base, documents: pf, status: 'done', deliveries: [{ status: 'issued' }], balance: '150' }), 'ok:done dep:done make:done go:now paid:next')
  assert.equal(at({ ...base, documents: inv, status: 'done', deliveries: [{ status: 'signed' }], pay: { what: 'balance' }, balance: '150' }), 'ok:done dep:done make:done go:done paid:now')
  assert.equal(at({ ...base, documents: inv, status: 'done', deliveries: [{ status: 'signed' }], balance: '0' }), 'ok:done dep:done make:done go:done paid:done')
})
test('a tracking link without prices has no payment steps', () => assert.equal(at({ ...base, documents: undefined, balance: undefined }), 'ok:done make:now go:next'))
