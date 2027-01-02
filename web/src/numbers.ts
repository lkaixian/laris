// How a shop writes the number of a paper. The same rules as src/numbering.py, so the example is right while they type; the server checks again.
const PART = /\{(YYYY|YY|MM|DD|0{1,8})\}/g
export const MAX = 25
export type Restart = 'year' | 'month' | 'never'
export type Bad = 'bad_format' | 'no_counter' | 'needs_year' | 'needs_month' | 'too_long'

/** `day` is a date like 2026-12-28, on the shop's own clock. */
export const render = (format: string, n: number, day: string) => format.trim().replace(/\s+/g, ' ').replace(PART, (_, p: string) =>
  p[0] === '0' ? String(n).padStart(p.length, '0') : p === 'YYYY' ? day.slice(0, 4) : p === 'YY' ? day.slice(2, 4) : p === 'MM' ? day.slice(5, 7) : day.slice(8, 10))

export function wrong(format: string, restart: Restart, day: string): Bad | undefined {
  const f = format.trim().replace(/\s+/g, ' '), parts = [...f.matchAll(PART)].map(m => m[1])
  if (!/^[A-Za-z0-9 /._#()-]*$/.test(f.replace(PART, '')) || !/^[A-Za-z0-9#({]/.test(f)) return 'bad_format'
  if (parts.filter(p => p[0] === '0').length !== 1) return 'no_counter'
  if (restart !== 'never' && !parts.some(p => p[0] === 'Y')) return 'needs_year'
  if (restart === 'month' && !parts.includes('MM')) return 'needs_month'
  if (render(f, 1, day).length > MAX) return 'too_long'
}
