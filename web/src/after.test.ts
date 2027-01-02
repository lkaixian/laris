import assert from 'node:assert/strict'
import { test } from 'node:test'
import { keepAfter, takeAfter } from './after.ts'

test('after signing in only our own two places are followed, and only once', () => {
  const box = new Map<string, string>()
  Object.assign(globalThis, { sessionStorage: { getItem: (k: string) => box.get(k) ?? null, setItem: (k: string, v: string) => box.set(k, v), removeItem: (k: string) => box.delete(k) } })
  for (const to of ['/builder', '#/forum/new', '#/forum/12']) { keepAfter(to); assert.equal(takeAfter(), to); assert.equal(takeAfter(), undefined) }
  for (const to of ['//evil.test', 'https://evil.test', '/builder//evil.test', 'javascript:alert(1)', '#/settings']) { keepAfter(to); assert.equal(takeAfter(), undefined); box.set('after', to); assert.equal(takeAfter(), undefined) }
})
