import { test } from 'node:test'
import assert from 'node:assert/strict'
import { answer, type Kept } from './tabs.ts'

const tab = (k: Kept | null) => {
  const t = { k, seen: 0, said: [] as unknown[] }
  const hear = (m: Parameters<typeof answer>[0]) => answer(m, { kept: () => t.k, take: x => { t.k = x }, out: () => { t.k = null }, seen: () => { t.seen++ } }, m => t.said.push(m))
  return { t, hear }
}
const ali = { token: 'a', acct: 'ali' }, mei = { token: 'm', acct: 'mei' }

test('a new tab gets the sign-in of an open one, and a signed-in tab keeps its own', () => {
  const open = tab(ali), fresh = tab(null), other = tab(mei)
  open.hear({ ask: true }); fresh.hear({ ask: true })
  assert.deepEqual([open.t.said, fresh.t.said], [[{ give: ali }], []])
  for (const x of [fresh, other]) x.hear({ give: ali })
  assert.deepEqual([fresh.t.k, other.t.k], [ali, mei])
})

test('signing out ends that account in every tab, and only that one', () => {
  const a = tab(ali), b = tab(mei)
  for (const x of [a, b]) { x.hear({ busy: 'a' }); x.hear({ out: 'a' }) }
  assert.deepEqual([a.t.k, b.t.k, a.t.seen, b.t.seen], [null, mei, 1, 0])
})
