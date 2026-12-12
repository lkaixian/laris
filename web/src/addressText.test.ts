import { test } from 'node:test'
import assert from 'node:assert/strict'
import { joinAddress, joinBank, parseAddress, parseBank } from './addressText.ts'

test('address splits and joins back', () => {
  const s = '12 Jalan Maju, Taman Daya, 81100 Johor Bahru, Johor'
  assert.deepEqual(parseAddress(s), { street: '12 Jalan Maju, Taman Daya', postcode: '81100', city: 'Johor Bahru', state: 'Johor' })
  assert.equal(joinAddress(parseAddress(s)), s)
  assert.equal(parseAddress('Lot 5 somewhere').street, 'Lot 5 somewhere')
})
test('bank details split and join back, old free text is kept', () => {
  const s = 'Maybank, Account name: ABC Sdn Bhd, Account no: 5140 1234 5678'
  assert.equal(parseBank(s).account, '5140 1234 5678')
  assert.equal(joinBank(parseBank(s)), s)
  assert.equal(parseBank('CIMB 8001234567').bank, 'CIMB 8001234567')
})
