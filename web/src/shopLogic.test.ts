import assert from 'node:assert/strict'
import { test } from 'node:test'
import { blockItems, canReach, stopsSave, cleanSlug, contrast, inLanguage, LEAST, matching, missing, moved, readable, slugOk, waNumber } from './shopLogic.ts'
import type { ShopBlock } from './shopLogic.ts'

const item = (id: string, description: string, category: string | null, sizes: string[] = []) => ({ id, description, category, sizes })
const items = [item('1', 'Red mug', 'Mugs'), item('2', 'Banner', 'Signs', ['3x6 ft']), item('3', 'Blue mug', 'Mugs')]

test('any colour can be made readable, and a readable one is left alone', () => {
  assert.ok(Math.abs(contrast('#000000', '#ffffff') - 21) < 0.01)
  assert.equal(readable('#0b6b4a', '#ffffff'), '#0b6b4a')
  for (const bg of ['#ffffff', '#777777', '#14181b', '#ffee00', '#b3246b']) for (const c of ['#ffff00', '#808080', '#0b6b4a', '#ffffff', '#000000'])
    assert.ok(contrast(readable(c, bg), bg) >= LEAST, `${c} on ${bg}`)
})

test('hand-picked products keep their order and a removed one is skipped', () => {
  assert.deepEqual(blockItems(items, { category: 'Signs', items: ['3', 'gone', '1'] }).map(x => x.id), ['3', '1'])
  assert.deepEqual(blockItems(items, { category: 'Mugs', items: [] }).map(x => x.id), ['1', '3'])
  assert.equal(blockItems(items, { category: null }).length, 3)
  assert.deepEqual(matching(items, ' 3X6', '').map(x => x.id), ['2'])
  assert.deepEqual(matching(items, 'mug', 'Signs'), [])
})

test('an unfinished section is named, and only a real gap stops the save', () => {
  const has = { banner: false, form: false }
  const contact: ShopBlock = { type: 'contact', phone: '012-345 6789', email: '', address: '', hours: '' }
  const chat: ShopBlock = { type: 'button', text: 'Chat', action: 'whatsapp' }
  assert.equal(missing(chat, [chat], has), 'phone')
  assert.equal(missing(chat, [chat, contact], has), null)
  assert.equal(missing({ type: 'text', text: '  ' }, [], has), 'text')
  assert.equal(missing({ type: 'gallery', title: '', pictures: [] }, [], has), 'pictures')
  assert.equal(missing({ type: 'faq', title: '', items: [{ q: 'Open on Sunday?', a: '' }] }, [], has), 'answers')
  const form = missing({ type: 'button', text: 'Ask', action: 'enquire' }, [], has)
  assert.equal(form, 'form')
  assert.equal(stopsSave(form), false)
  assert.equal(stopsSave('text'), true)
})

test('a shop nobody can ask anything is noticed', () => {
  const c = { type: 'contact', phone: '', email: '', address: '', hours: '9 to 5' } as ShopBlock
  assert.deepEqual([canReach(false, []), canReach(false, [c]), canReach(true, []), canReach(false, [{ ...c, phone: '012-345 6789' } as ShopBlock])], [false, false, true, true])
})

test('moving, addresses, phone numbers and starter texts', () => {
  assert.deepEqual(moved(['a', 'b', 'c'], 0, 2), ['b', 'c', 'a'])
  assert.equal(cleanSlug('Ali Printing@gmail.com'), 'ali-printing')
  assert.deepEqual(['', 'ali-printing', 'ab', 'a--'].map(slugOk), [true, true, false, false])
  assert.equal(waNumber('012-345 6789'), '60123456789')
  for (const n of ['+60 12-345 6789', '+60 (0)12-345 6789', '0060 12-345 6789', '60123456789']) assert.equal(waNumber(n), '60123456789')
  assert.equal(waNumber('+65 8123 4567'), '6581234567')
  assert.deepEqual(inLanguage([{ type: 'heading', text: { en: 'About us', ms: 'Tentang kami' } }, { items: [{ q: '' }] }], x => x.ms), [{ type: 'heading', text: 'Tentang kami' }, { items: [{ q: '' }] }])
})
