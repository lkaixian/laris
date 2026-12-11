import assert from 'node:assert'
import { test } from 'node:test'
import { guardFetch, toServer } from './sandbox.ts'

test('practice mode never lets an API call reach the server', async () => {
  assert.ok(['/api/me', '/api', 'https://laris.test/api/documents?x=1', '/webhooks/telegram'].every(toServer))
  assert.ok(!['/health', '/assets/a.js', '/apiary'].some(toServer))
  const sent: string[] = []
  const w = { fetch: (async (u: string) => { sent.push(u); return new Response() }) as typeof fetch }
  guardFetch(w)
  await assert.rejects(w.fetch('/api/jobs', { method: 'POST' }))
  await w.fetch('/health')
  assert.deepEqual(sent, ['/health'])
})
