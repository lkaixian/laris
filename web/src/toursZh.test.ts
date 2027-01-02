import assert from 'node:assert'
import { test } from 'node:test'
import { ofBrowser } from './i18n.ts'
import { buildSteps } from './tours.ts'

test('every tour step has Chinese and Tamil text', () => {
  for (const kind of ['owner', 'staff'] as const)
    for (const s of buildSteps(kind, { can: () => true, canOpen: () => true, bot: false }))
      for (const x of [s.title, s.body, s.link?.label]) if (x) { assert.ok(/[一-鿿]/.test(x.zh ?? ''), `${kind}/${s.id}: ${x.en}`); assert.ok(/[஀-௿]/.test(x.ta ?? ''), `${kind}/${s.id} ta: ${x.en}`) }
})

test('the first visit speaks the first language of the browser that LARIS has', () => {
  assert.equal(ofBrowser(['ms-MY', 'en-US']), 'ms')
  assert.equal(ofBrowser(['fr-FR', 'zh-CN', 'en']), 'zh')
  assert.equal(ofBrowser(['fr-FR']), 'en')
  assert.equal(ofBrowser(), 'en')
})
