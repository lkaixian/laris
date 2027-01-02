import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { fits, REASONS, reasonOf, slug, TOPIC, WORDS } from './fixes.ts'

const rows = readFileSync(new URL('../../src/error_words.tsv', import.meta.url), 'utf8').split(/\r?\n/).slice(1).filter(Boolean).map(l => l.split('\t'))
const en = rows.map(r => r[0]).filter(m => !WORDS.test(m))

test('every message LARIS can show has a cause and a fix (#/problems), and no cause is empty', () => {
  assert.deepEqual(en.filter(m => !reasonOf(m)), [], 'add these to the `m` of a reason in fixes.ts')
  assert.ok(en.length > 850)
  for (const x of REASONS) {
    assert.ok(en.some(m => reasonOf(m) === x), x.id)
    assert.ok(TOPIC.some(([k]) => k === x.topic) && x.steps.length > 0 && [x.h, x.why, ...x.steps].every(s => s.en && s.ms && s.zh), x.id)
  }
  const guides = readFileSync(new URL('./help/support.ts', import.meta.url), 'utf8')
  for (const x of REASONS) assert.ok(!x.guide || guides.includes(`art('${x.guide}'`), x.guide)
})

test('messages land under the right cause', () => {
  for (const [m, id] of [['Wrong username or password.', 'wrong-password'], ['That code is not right.', 'code-not-right'], ['photo over 8 MB', 'file-too-big'], ['customer not found', 'not-found'], ['LHDN MyInvois could not be reached. Try again in a few minutes.', 'lhdn-busy'],
    ['Too many {}. Try again in an hour.', 'too-many-tries'], ['The website is not finished. The editor shows which part.', 'form-cannot-publish'], ['Billplz needs an email or phone number for the payer. Add one to the customer, or a verified email to the owner.', 'billplz-stripe']])
    assert.equal(reasonOf(m)?.id, id, m)
})

test('a message with its values filled in is recognised, in any language', () => {
  const r = rows.find(r => r[0].startsWith("This month's {} allowance on your plan"))!
  for (const shape of r) assert.ok(fits(shape, shape.split('{}').join('AI 12')), shape)
  assert.ok(!fits('customer not found', 'supplier not found') && fits('only RM{} is still owed on this order', 'only RM12.50 is still owed on this order'))
  assert.equal(slug('at most {} files and 15 MB together'), 'at-most-files-and-15-mb-together')
})
