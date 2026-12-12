import assert from 'node:assert/strict'
import { test } from 'node:test'
import { linePoints, since, type Snap } from './readinessHistory.ts'

const s = (week_of: string, score: number): Snap => ({ week_of, taken_on: week_of, score, done: 0, total: 10, median_quote_minutes: null, on_time_pct: null, chain_pct: null })

test('there is nothing to compare before the second week', () => {
  assert.equal(since([]), null)
  assert.equal(since([s('2026-01-05', 20)]), null)
  const r = since([s('2026-01-05', 20), s('2026-01-12', 30), s('2026-01-19', 50)])
  assert.deepEqual([r?.first.score, r?.last.score], [20, 50])
})

test('the chart scale is fixed to 0..100 and the x follows the dates', () => {
  const p = linePoints([s('2026-01-05', 0), s('2026-01-12', 50), s('2026-01-26', 100)], 106, 106, 3)
  assert.deepEqual(p.map(q => q.y), [103, 53, 3])
  assert.deepEqual(p.map(q => Math.round(q.x)), [3, 36, 103])  // the missing week shows as a gap
  assert.deepEqual(linePoints([s('2026-01-05', 40)], 100, 50).map(q => q.x), [50])
  assert.deepEqual(linePoints([], 100, 50), [])
})
