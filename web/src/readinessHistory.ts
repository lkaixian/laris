// Readiness history (GET /api/insights/readiness/history): the weekly snapshots, oldest first. Pure helpers; the page draws them.
export interface Snap {
  week_of: string; taken_on: string; score: number; done: number; total: number
  median_quote_minutes: number | null; on_time_pct: number | null; chain_pct: number | null
}

// First snapshot against the latest, or null until there are two weeks to compare.
export const since = (rows: Snap[]) => rows.length >= 2 ? { first: rows[0], last: rows[rows.length - 1] } : null

// The line's points, "x,y x,y": the x spread by calendar date, the y fixed to 0..100 so a small gain does not look like a jump.
export function linePoints(rows: Snap[], w: number, h: number, pad = 6): { x: number; y: number }[] {
  if (!rows.length) return []
  const day = (s: string) => Date.parse(s + 'T00:00:00Z')
  const t0 = day(rows[0].week_of), span = day(rows[rows.length - 1].week_of) - t0
  return rows.map(r => ({
    x: span ? pad + ((day(r.week_of) - t0) / span) * (w - 2 * pad) : w / 2,
    y: h - pad - (Math.min(100, Math.max(0, r.score)) / 100) * (h - 2 * pad),
  }))
}
