import assert from 'node:assert'
import { test } from 'node:test'
import { buildSteps } from './tours.ts'

test('every tour step has Chinese and Tamil text', () => {
  for (const kind of ['owner', 'staff'] as const)
    for (const s of buildSteps(kind, { can: () => true, canOpen: () => true, bot: false }))
      for (const x of [s.title, s.body, s.link?.label]) if (x) { assert.ok(/[一-鿿]/.test(x.zh ?? ''), `${kind}/${s.id}: ${x.en}`); assert.ok(/[஀-௿]/.test(x.ta ?? ''), `${kind}/${s.id} ta: ${x.en}`) }
})
