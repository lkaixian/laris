import assert from 'node:assert/strict'
import { test } from 'node:test'
import { workStage } from './orderStage.ts'

const order = (o: object) => ({ stage: 'paid', job: { status: 'doing' }, invoice: null, delivery: { complete: false, lines: [1] }, ...o })
test('an order paid in full early still asks for delivery, then the invoice, then stops', () => {
  assert.equal(workStage(order({})), 'in_production')
  assert.equal(workStage(order({ delivery: { complete: true, lines: [1] } })), 'delivered')
  assert.equal(workStage(order({ delivery: { complete: true, lines: [1] }, invoice: { id: 'x' } })), 'paid')
  const went = (issued: string) => ({ delivery: { complete: false, lines: [{ ordered: '20', issued, signed: '0' }] } })
  assert.equal(workStage(order(went('20'))), 'in_production')
  assert.equal(workStage(order({ ...went('20'), invoice: { id: 'x' } })), 'paid')  // the customer never signed
  assert.equal(workStage(order({ ...went('5'), invoice: { id: 'x' } })), 'in_production')
  assert.equal(workStage(order({ job: { status: 'done' } })), 'paid')
  assert.equal(workStage(order({ stage: 'awaiting_deposit' })), 'awaiting_deposit')
})
