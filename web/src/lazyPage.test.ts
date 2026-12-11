import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mayReload } from './lazyPage.ts'

test('a missing chunk reloads the page once, never in a loop or offline', () => {
  const now = 1_000_000
  assert.equal(mayReload(null, now, true), true)
  assert.equal(mayReload(String(now - 5_000), now, true), false)
  assert.equal(mayReload(String(now - 120_000), now, true), true)
  assert.equal(mayReload(null, now, false), false)
})
