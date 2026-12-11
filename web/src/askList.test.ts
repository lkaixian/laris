// Run with: npm test (Node's built-in test runner). Excluded from the app's type check, see tsconfig.json.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { askList } from './askList.ts'

test('turns what the owner types into the names the API accepts', () => {
  assert.deepEqual(askList('Colour, Delivery date'), ['colour', 'delivery_date'])
  assert.deepEqual(askList('colour\nmaterial'), ['colour', 'material'])
  assert.deepEqual(askList('  Finish (matt / gloss) '), ['finish_matt_gloss'])
})

test('drops empties and repeats, keeps at most five', () => {
  assert.deepEqual(askList(', ,colour,Colour, COLOUR'), ['colour'])
  assert.deepEqual(askList('a,b,c,d,e,f,g'), ['a', 'b', 'c', 'd', 'e'])
  assert.deepEqual(askList(''), [])
})

test('never produces a name the API would refuse', () => {
  const ok = /^[a-z][a-z0-9_]{0,29}$/
  for (const s of ['3d model', '__x', '123', 'x'.repeat(45), 'a very long detail name that goes on and on', '颜色', 'size!!']) {
    for (const n of askList(s)) assert.match(n, ok, s)
  }
  assert.deepEqual(askList('3d model'), ['d_model'])
  assert.deepEqual(askList('颜色'), [])
})
