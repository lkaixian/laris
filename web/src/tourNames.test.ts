import assert from 'node:assert'
import { readdirSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { buildSteps } from './tours.ts'

// The tour names buttons and pages in “quotes”: in every language that must be what the reader sees on them.
test('the tour names only buttons that exist, in the language of the reader', () => {
  const dir = new URL('.', import.meta.url)
  const pages = readdirSync(dir).filter(f => /\.tsx?$/.test(f) && !/^tour|\.test\./i.test(f)).map(f => readFileSync(new URL(f, dir), 'utf8')).join('\n')
  const steps = (['owner', 'staff'] as const).flatMap(k => buildSteps(k, { can: () => true, canOpen: () => true, bot: true }))
  let n = 0
  for (const s of steps) for (const [lang, text] of Object.entries(s.body))
    for (const [, name] of text.matchAll(/“([^”]+)”/g)) {
      if (/PLA/.test(name)) continue  // an example message, not a button
      n++
      assert.ok(pages.includes(`'${name}'`), `${s.id} ${lang}: no button or page is called “${name}”`)
    }
  assert.ok(n > 40)
  for (const s of steps) for (const lang of ['ms', 'zh', 'ta'] as const)
    assert.ok(!/\b(Settings|Upload quote|Catalog photos|Follow-ups|Jobs|Decision|Approve|Link my|Sent)\b/.test(s.body[lang]), `${s.id} ${lang}: an English name is left`)
})
