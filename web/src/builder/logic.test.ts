// Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { byCustomer, crossed, autosave, change, move, newId, parseOptions, question, redo, start, undo, unfinished, whichQuestion, dropAt } from './logic.ts'
import type { Answer, Draft } from './logic.ts'

test('typing in one box is one undo step; redo brings it back', () => {
  let h = start('')
  h = change(h, 'a', 'title', 1000)
  h = change(h, 'ab', 'title', 1500)
  h = change(h, 'abc', 'title', 4000)  // a pause starts a new step
  h = change(h, 'x', 'intro', 4100)
  assert.deepEqual(h.past, ['', 'ab', 'abc'])
  h = undo(undo(h))
  assert.equal(h.now, 'ab')
  assert.equal(redo(h).now, 'abc')
  assert.deepEqual(change(h, 'new', '', 5000).future, [], 'a change forgets what was undone')
  assert.equal(undo(start(1)).now, 1)
})

test('questions move, and a move off the end changes nothing', () => {
  const l = [1, 2, 3]
  assert.deepEqual(move(l, 0, 2), [2, 3, 1])
  assert.deepEqual(move(l, 2, 1), [1, 3, 2])
  assert.equal(move(l, 0, -1), l)
  assert.equal(move(l, 2, 3), l)
})

test('new ids are 4 to 12 of a-z0-9 and not taken', () => {
  const draws = [0.5, 0.123456789, 0.987654321]
  const taken = [{ id: (0.123456789).toString(36).slice(2, 8) }]
  const id = newId(taken, () => draws.shift()!)  // 0.5 is too short, the next one is taken
  assert.match(id, /^[a-z0-9]{4,12}$/)
  assert.equal(id, (0.987654321).toString(36).slice(2, 8))
})

test('options: one per line, no empty lines or doubles, at most 30 of 100 characters', () => {
  assert.deepEqual(parseOptions(' A4 \n\nA3\nA4\n'), ['A4', 'A3'])
  assert.equal(parseOptions(Array.from({ length: 40 }, (_, i) => i).join('\n')).length, 30)
  assert.equal(parseOptions('x'.repeat(200))[0].length, 100)
})

test('the question publishing would refuse, and the one a server error names', () => {
  const a = { ...question('short', [], 'Name of the shop'), id: 'aaaa11' }, b = { ...question('choice', [a], 'Size'), id: 'bbbb22' }
  const d = { questions: [a, b] } as Draft
  assert.equal(unfinished(d)?.id, 'bbbb22')
  assert.equal(whichQuestion({ message: 'Question bbbb22 has no options' }, d.questions), 'bbbb22')
  assert.equal(whichQuestion({ message: 'bad', fields: [{ field: 'draft.questions.1.label', message: 'x' }] }, d.questions), 'bbbb22')
  assert.equal(whichQuestion({ message: 'Question 1 asks for a password' }, d.questions), 'aaaa11')
  assert.equal(whichQuestion(new Error('Server error'), d.questions), undefined)
})

test('autosave sends one at a time, ends on the latest, and keeps what failed', async () => {
  const sent: number[] = []
  let fail = false, busy = 0, most = 0
  const s = autosave<number>(async v => {
    most = Math.max(most, ++busy)
    await new Promise(r => setTimeout(r, 5))
    busy--
    if (fail) throw new Error('offline')
    sent.push(v)
  }, 1)
  s.set(1); s.set(2)
  const first = s.flush()
  s.set(3)
  assert.equal(await first, true)
  assert.equal(await s.flush(), true)
  assert.equal(sent.at(-1), 3)
  assert.equal(most, 1)
  fail = true; s.set(4)
  assert.equal(await s.flush(), false)
  assert.equal(s.state, 'failed'); assert.equal(s.dirty(), true)
  fail = false
  assert.equal(await s.flush(), true)
  assert.equal(sent.at(-1), 4); assert.equal(s.state, 'saved'); assert.equal(s.dirty(), false)
})

test('a smallest number above the largest is not ready to publish', () => {
  const m = { id: 'bbbb', type: 'product' as const, label: 'What', help: '', required: false, many: true }
  assert.equal(unfinished({ questions: [m, { ...m, id: 'cccc' }] } as Draft)?.id, 'cccc', 'one question about amounts at most')
  const q = { id: 'aaaa', type: 'number' as const, label: 'How many', help: '', required: false }
  assert.equal(crossed({ ...q, min: 5, max: 1 }), true)
  assert.equal(crossed({ ...q, min: 0, max: 0 }), false)
  assert.equal(crossed({ ...q, min: 5 }), false)
})

test('answers of one customer stand together, where the newest of them was', () => {
  const a = (id: string, party_id: string | null) => ({ id, party_id }) as Answer
  assert.deepEqual(byCustomer([a('1', 'p'), a('2', null), a('3', 'q'), a('4', 'p'), a('5', null)]).map(g => g.map(x => x.id)), [['1', '4'], ['2'], ['3'], ['5']])
})

test('a dragged question lands where its middle is', () => {
  const mids = [50, 150, 300, 400]
  assert.equal(dropAt(mids, 50, 0), 0)
  assert.equal(dropAt(mids, 160, 0), 1)
  assert.equal(dropAt(mids, 999, 0), 3)
  assert.equal(dropAt(mids, -20, 3), 0)
  assert.deepEqual(move(['a', 'b', 'c', 'd'], 0, dropAt(mids, 310, 0)), ['b', 'c', 'a', 'd'])
  assert.deepEqual(move(['a', 'b', 'c', 'd'], 3, dropAt(mids, 60, 3)), ['a', 'd', 'b', 'c'])
})
