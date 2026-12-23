// Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { EVERY, SUPPORT, TOPICS, findAny } from './help/support.ts'
import { searchGuides } from './help/search.ts'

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

test('a question in plain words finds the right guide first', () => {
  const first = (q: string) => searchGuides(EVERY, q)[0]?.id
  const asked: Record<string, string> = {
    'how do I invite staff': 'invite-your-team', 'forgot my password': 'sign-in-problems', 'how much does it cost': 'plans-and-limits', 'cancel subscription': 'plans-and-limits',
    'restore a backup': 'enterprise-backups', 'server down': 'cannot-reach-laris', 'email not coming': 'email-code-missing', 'how to install on linux': 'enterprise-linux',
    'import from China': 'buy-overseas', 'telefon hilang': 'lost-phone', 'macam mana nak jemput staf': 'invite-your-team', '手机丢失了怎么办': 'lost-phone', 'invoice': 'invoices-and-myinvois', 'how to send e-invoice to LHDN': 'invoices-and-myinvois', 'invois': 'invoices-and-myinvois', '电子发票': 'invoices-and-myinvois',
  }
  for (const [q, id] of Object.entries(asked)) assert.equal(first(q), id, q)
  assert.equal(searchGuides(EVERY, 'zzqx').length, 0)
  assert.equal(searchGuides(EVERY, '  ').length, 0)
  assert.ok(searchGuides(EVERY, 'laris').length > 0, 'a word we normally skip still works on its own')
})
