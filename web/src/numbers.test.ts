// The same examples as tests/test_numbering.py: what the page promises is what the server does.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { render, wrong, type Restart } from './numbers.ts'

const DAY = '2026-12-05'
test('a format becomes a number', () => {
  for (const [f, r, want] of [['INV/{YY}{MM}/{0000}', 'month', 'INV/2612/0007'], ['#{00000}', 'never', '#00007'], ['{0} (Kedai Ali) {YYYY}', 'year', '7 (Kedai Ali) 2026'],
    ['a.b_{DD}-{MM}-{YYYY}-{000}', 'month', 'a.b_05-12-2026-007'], ['  INV   {0000} ', 'never', 'INV 0007']] as [string, Restart, string][]) {
    assert.equal(wrong(f, r, DAY), undefined, f); assert.equal(render(f, 7, DAY), want)
  }
  assert.equal(render('{00}', 12345, DAY), '12345')
})
test('what cannot be a number is named', () => {
  for (const [f, r, code] of [['INV-{YYYY}', 'year', 'no_counter'], ['{00}{0}', 'never', 'no_counter'], ['INV-{0000}', 'year', 'needs_year'], ['{YYYY}-{0000}', 'month', 'needs_month'],
    ['-{0000}', 'never', 'bad_format'], ['={0000}', 'never', 'bad_format'], ['A&{0000}', 'never', 'bad_format'], ['{year}{0000}', 'never', 'bad_format'], ['发票{0000}', 'never', 'bad_format'],
    ['X'.repeat(22) + '{0000}', 'never', 'too_long'], ['', 'never', 'bad_format']] as [string, Restart, string][]) assert.equal(wrong(f, r, DAY), code, f)
})
