// The guides must name exactly the words the server fills in.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { WORDS } from './templateWords.ts'

test('the template words are the ones of src/doc_template.py', () => {
  const py = readFileSync(new URL('../../src/doc_template.py', import.meta.url), 'utf8')
  const plain = [...py.slice(py.indexOf('FIELDS = {'), py.indexOf('**{f"line.')).matchAll(/"([a-z_]+)": "/g)].map(m => m[1])
  const line = [...py.match(/LINE_FIELDS = \((.*?)\)/)![1].matchAll(/"([a-z_]+)"/g)].map(m => 'line.' + m[1])
  assert.deepEqual(WORDS.map(w => w[0]), [...plain, ...line])
})
