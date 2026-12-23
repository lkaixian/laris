// Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { EVERY, SUPPORT, TOPICS, findAny } from './help/support.ts'

test('every article is in exactly one topic, and no address means two things', () => {
  const placed = TOPICS.flatMap(x => x.ids)
  assert.deepEqual([...placed].sort(), EVERY.map(a => a.id).sort())
  assert.equal(new Set([...placed, ...TOPICS.map(x => x.id)]).size, placed.length + TOPICS.length)
})

test('related articles exist and are not the article itself', () => {
  for (const a of EVERY) for (const r of a.related) assert.ok(findAny(r) && r !== a.id, `${a.id} -> ${r}`)
})

test('support articles are complete in three languages and hold no em dash', () => {
  for (const a of SUPPORT) {
    const texts = [a.title, a.summary, ...a.body.flatMap(b => 'steps' in b ? b.steps : ['note' in b ? b.note : b.p])]
    for (const x of texts) assert.ok(x.en && x.ms && x.zh && !/\u2014/.test(x.en + x.ms + x.zh), `${a.id}: ${x.en}`)
    assert.ok(a.keywords.en.length > 2, a.id)
  }
})
