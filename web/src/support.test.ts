// Run with: npm test
import assert from 'node:assert/strict'
import { existsSync, readdirSync } from 'node:fs'
import { test } from 'node:test'
import { EVERY, SUPPORT, TOPICS, findAny } from './help/support.ts'
import { searchGuides } from './help/search.ts'
import { ARTICLES, words } from './help/articles.ts'
import { HELP_KEYS } from './guideOpen.ts'
import { PICTURES } from './help/pictures.ts'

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
    const texts = [a.title, a.summary, ...a.body.flatMap(words)]
    for (const x of texts) assert.ok(x.en && x.ms && x.zh && !/\u2014/.test(x.en + x.ms + x.zh), `${a.id}: ${x.en}`)
    assert.ok(a.keywords.en.length > 2, a.id)
    for (const b of a.body) if ('table' in b) for (const r of b.table.rows) assert.equal(r.length, b.table.head.length, a.id)
  }
})

test('every picture belongs to a step that exists, and its file is there', () => {
  for (const k of Object.keys(PICTURES)) {
    const [, id, i, j] = /^(.+?)-(\d+)(?:-(\d+))?$/.exec(k)!, b = findAny(id)?.body[+i]
    assert.ok(b && (j === undefined ? !('steps' in b) : 'steps' in b && b.steps[+j]), k)
    assert.ok(existsSync(new URL(`../public/help/${k}.webp`, import.meta.url)), `${k}.webp`)
  }
  assert.equal(readdirSync(new URL('../public/help/', import.meta.url)).length, Object.keys(PICTURES).length, 'a picture nobody shows')
})

test('a question in plain words finds the right guide first', () => {
  const first = (q: string) => searchGuides(EVERY, q)[0]?.id
  const asked: Record<string, string> = {
    'how do I invite staff': 'invite-your-team', 'forgot my password': 'sign-in-problems', 'how much does it cost': 'plans-and-limits', 'cancel subscription': 'pay-your-plan',
    'restore a backup': 'enterprise-backups', 'server down': 'cannot-reach-laris', 'email not coming': 'email-code-missing', 'how to install on linux': 'enterprise-linux',
    'import from China': 'buy-overseas', 'telefon hilang': 'lost-phone', 'macam mana nak jemput staf': 'invite-your-team', '手机丢失了怎么办': 'lost-phone', 'how do I accept alipay': 'get-paid-by-qr', 'kod qr': 'get-paid-by-qr', 'invoice': 'invoices-and-myinvois', 'how to send e-invoice to LHDN': 'invoices-and-myinvois', 'invois': 'invoices-and-myinvois', '电子发票': 'invoices-and-myinvois',
  }
  for (const [q, id] of Object.entries(asked)) assert.equal(first(q), id, q)
  assert.equal(searchGuides(EVERY, 'zzqx').length, 0)
  assert.equal(searchGuides(EVERY, '  ').length, 0)
  assert.ok(searchGuides(EVERY, 'laris').length > 0, 'a word we normally skip still works on its own')
})

test('the list of pages with a guide matches the guides', () => {
  const have = ARTICLES.filter(a => a.body.some(b => 'steps' in b && b.steps.length > 0)).flatMap(a => a.navKeys)
  assert.deepEqual([...HELP_KEYS].sort(), [...new Set(have)].sort())
})
