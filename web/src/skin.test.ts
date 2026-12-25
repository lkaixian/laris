// Any business colour must stay readable: what replaces a standard colour is exactly as light as it was (skin.ts).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { brandVars, lightness, tone } from './skin.ts'

const hex = (c: number[]) => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('')
const css = (v: string) => hex(v.match(/\d+/g)!.map(Number))
const contrast = (a: string, b: string) => { const [lo, hi] = [lightness(a), lightness(b)].sort((x, y) => x - y); return (hi + 0.05) / (lo + 0.05) }
const COLOURS = ['#000000', '#ffffff', '#ffd400', '#e4002b', '#0f5c47', '#7a1fa2', '#808080', '#00ff00', '#0000ff']

test('a tone has the lightness that was asked for, whatever the colour', () => {
  for (const c of COLOURS) for (const l of [0.0075, 0.044, 0.127, 0.38, 0.61]) assert.ok(Math.abs(lightness(hex(tone(c, l))) - l) < 0.01, `${c} ${l}`)
})

test('text reads on every brand button, on the open page in the menu, and on the dark menu', () => {
  for (const c of COLOURS) {
    const v = brandVars(c)
    assert.ok(contrast(v['--brand'], v['--on-brand']) >= 4.5, `button ${c}`)
    assert.ok(contrast(css(v['--brand-lit']), v['--on-brand-lit']) >= 4.5, `open page ${c}`)
    assert.ok(contrast(css(v['--brand-chrome']), '#eaf6ff') >= 7, `menu ${c}`)
    assert.ok(contrast(css(v['--brand-chrome']), css(v['--brand-lit'])) >= 2, `the open page stands out ${c}`)
  }
})
