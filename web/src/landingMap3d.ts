// The homepage map as a small 3D scene, drawn into one SVG (no WebGL, no library). Ground coordinates are the map's own pixels
// (x east, z south, from LandingMap.tsx); y is height. A perspective camera orbits the middle of the Straits.
// scene() returns the SVG's inner markup for one moment; the caller redraws it each frame while the map is on screen.
type Pt = [number, number]
export type Cam = { yaw: number; pitch: number; rise: number }  // degrees, degrees, 0..1 (the land grows up from the sea at the start)
export type MapData = {
  land: [string, string]; near: string
  towns: { n: string; p: Pt; to: Pt; d: number; l?: 'l' | 'b' | 'n' }[]
  hubs: { n: string; p: Pt }[]
  links: { n: string; a: Pt; b: Pt }[]
  words: { johor: string; sg: string; strait: string }
}

const W = 960, H = 600, CX = 520, CZ = 440, DIST = 1500, FOCAL = 1480
const LAND_H = 24, NEAR_H = 8
const rings = (d: string): Pt[][] => d.split('M').filter(Boolean).map(s => s.replace(/Z/g, '').split('L').map(p => p.trim().split(/\s+/).map(Number) as Pt))
const cache = new Map<string, Pt[][]>()
const ringsOf = (d: string) => { let r = cache.get(d); if (!r) cache.set(d, r = rings(d)); return r }
const esc = (s: string) => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]!))
const f1 = (n: number) => Math.round(n * 10) / 10

export function camera(c: Cam) {
  const a = c.yaw * Math.PI / 180, p = c.pitch * Math.PI / 180
  const ca = Math.cos(a), sa = Math.sin(a), cp = Math.cos(p), sp = Math.sin(p)
  // -> [screen x, screen y, distance from the camera]
  return (x: number, y: number, z: number): [number, number, number] => {
    const dx = x - CX, dz = z - CZ
    const rx = dx * ca - dz * sa, rz = dx * sa + dz * ca
    const vy = y * cp - rz * sp, vz = y * sp + rz * cp, d = DIST - vz, s = FOCAL / d
    return [W / 2 + rx * s, H * .56 - vy * s, d]
  }
}

export function scene(m: MapData, c: Cam, s: number): string {
  const P = camera(c), out: string[] = []
  const pt = (x: number, y: number, z: number) => { const q = P(x, y, z); return `${f1(q[0])} ${f1(q[1])}` }
  const poly = (ps: Pt[], y: number) => 'M' + ps.map(q => pt(q[0], y, q[1])).join('L') + 'Z'
  const h = LAND_H * c.rise, nh = NEAR_H * c.rise

  out.push(`<defs>
<linearGradient id="g3-top" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3f8f9c"/><stop offset=".5" stop-color="#23697d"/><stop offset="1" stop-color="#174d63"/></linearGradient>
<linearGradient id="g3-sg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f3d58a"/><stop offset="1" stop-color="#c98a2a"/></linearGradient>
<linearGradient id="g3-fog" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#06243a" stop-opacity=".95"/><stop offset=".3" stop-color="#06243a" stop-opacity="0"/></linearGradient>
<radialGradient id="g3-sea" cx=".55" cy=".75" r=".75"><stop offset="0" stop-color="#0f5e80"/><stop offset="1" stop-color="#062236"/></radialGradient>
<linearGradient id="g3-arc" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7fe3ff"/><stop offset="1" stop-color="#ffc44d"/></linearGradient>
<filter id="g3-glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter>
<filter id="g3-soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="9"/></filter>
</defs><rect width="${W}" height="${H}" fill="url(#g3-sea)"/>`)

  // the sea chart: a graticule every 0.25 degree (110 px), fading with distance
  let grid = ''
  for (let x = -440; x <= 1440; x += 110) grid += `M${pt(x, 0, -700)}L${pt(x, 0, 1000)}`
  for (let z = -700; z <= 1000; z += 110) grid += `M${pt(-440, 0, z)}L${pt(1440, 0, z)}`
  out.push(`<path d="${grid}" fill="none" stroke="#9fe8ff" stroke-opacity=".09" stroke-width="1"/>`)

  // land: shadow, side walls shaded by which way they face (a few paths, one per shade), then the top
  const solid = (d: string, y: number, top: string, edge: string, wallRgb: string) => {
    const rs = ringsOf(d)
    out.push(`<path d="${rs.map(r => poly(r, 0)).join('')}" transform="translate(10 14)" fill="#010d18" opacity="${f1(.55 * c.rise)}" filter="url(#g3-soft)"/>`)
    if (y > .5) {
      const buckets: string[] = Array(8).fill('')
      for (const r of rs) {
        let area = 0
        for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length]; area += a[0] * b[1] - b[0] * a[1] }
        const sign = area > 0 ? 1 : -1
        for (let i = 0; i < r.length; i++) {
          const a = r[i], b = r[(i + 1) % r.length], ex = b[0] - a[0], ez = b[1] - a[1], len = Math.hypot(ex, ez) || 1
          const nx = -ez / len * sign, nz = ex / len * sign  // outward
          const lit = Math.max(0, nx * -.45 + nz * .89)  // light from the south-west, low over the Straits
          buckets[Math.min(7, Math.floor(lit * 8))] += `M${pt(a[0], y, a[1])}L${pt(b[0], y, b[1])}L${pt(b[0], 0, b[1])}L${pt(a[0], 0, a[1])}Z`
        }
      }
      buckets.forEach((d, i) => { if (d) out.push(`<path d="${d}" fill="rgb(${wallRgb})" fill-opacity="${f1(.4 + i * .08)}" stroke="rgb(${wallRgb})" stroke-opacity="${f1(.4 + i * .08)}" stroke-width=".6"/>`) })
    }
    out.push(`<path d="${rs.map(r => poly(r, y)).join('')}" fill="${top}" stroke="${edge}" stroke-width="1.3" stroke-linejoin="round"/>`)
  }
  solid(m.near, nh, 'rgb(120 170 200 / .16)', 'rgb(255 255 255 / .22)', '40 80 110')
  solid(m.land[0], h, 'url(#g3-top)', '#8fe3f2', '10 44 62')
  // inland relief: the outline again, a little higher and inset in colour, so the top reads as a raised plateau, not a flat sticker
  out.push(`<path d="${ringsOf(m.land[0]).map(r => poly(r, h + 1.5)).join('')}" fill="none" stroke="#ffffff" stroke-opacity=".18" stroke-width="5" filter="url(#g3-glow)"/>`)
  solid(m.land[1], h, 'url(#g3-sg)', 'rgb(255 241 196 / .55)', '150 95 20')
  out.push(`<rect width="${W}" height="${H}" fill="url(#g3-fog)"/>`)

  const label = (x: number, y: number, z: number, text: string, cls: string, anchor = 'middle', dx = 0, dy = 0) => {
    const q = P(x, y, z); out.push(`<text x="${f1(q[0] + dx)}" y="${f1(q[1] + dy)}" text-anchor="${anchor}" class="${cls}">${esc(text)}</text>`)
  }
  label(760, h, 330, m.words.johor, 'lpm-jh-label')
  label(830, h, 700, m.words.sg, 'lpm-sg-label')
  label(330, 0, 640, m.words.strait, 'lpm-sea')

  // the two road crossings, as raised decks
  for (const l of m.links) {
    out.push(`<path d="M${pt(l.a[0], h, l.a[1])}L${pt(l.b[0], h, l.b[1])}" stroke="#fff" stroke-width="4" stroke-linecap="round"/>`)
    const first = l === m.links[0]  // the Causeway sits beside Iskandar Puteri's label: put its name on the other side
    label(l.a[0], h, l.a[1], l.n, 'lpm-link-t', first ? 'start' : 'end', first ? 12 : -10, first ? -8 : 20)
  }

  // routes: an arc rising over the Straits, its shadow on the ground, a parcel with a short glowing tail
  const N = 40
  for (const tw of m.towns) {
    const [ax, az] = tw.p, [bx, bz] = tw.to, top = 50 + Math.hypot(bx - ax, bz - az) * .3
    const at = (u: number) => P(ax + (bx - ax) * u, h + 4 * top * u * (1 - u) * c.rise, az + (bz - az) * u)
    const reveal = Math.max(0, Math.min(1, (s - 1.4 - tw.d * .5) / 1.3))
    if (reveal <= 0) continue
    const n = Math.max(2, Math.round(N * reveal)), line: string[] = [], shade: string[] = []
    for (let i = 0; i <= n; i++) { const u = i / N, q = at(u); line.push(`${f1(q[0])} ${f1(q[1])}`); shade.push(pt(ax + (bx - ax) * u, h, az + (bz - az) * u)) }
    out.push(`<path d="M${shade.join('L')}" fill="none" stroke="#000" stroke-opacity=".28" stroke-width="2" stroke-dasharray="2 5"/>`)
    out.push(`<path d="M${line.join('L')}" fill="none" stroke="url(#g3-arc)" stroke-opacity=".75" stroke-width="1.6"/>`)
    if (reveal < 1) continue
    const per = 3.6, u = ((s - 2.7 - tw.d) % (per + 1.2) + per + 1.2) % (per + 1.2) / per
    if (s < 2.7 + tw.d || u > 1) continue
    const e = u < .5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2  // ease in and out along the route
    const tail = (from: number, to: number) => { const q: string[] = []; for (let i = 0; i <= 8; i++) { const r = at(from + (to - from) * i / 8); q.push(`${f1(r[0])} ${f1(r[1])}`) } return 'M' + q.join('L') }
    out.push(`<path d="${tail(Math.max(0, e - .2), e)}" fill="none" stroke="#ffd56b" stroke-width="5" stroke-linecap="round" opacity=".45" filter="url(#g3-glow)"/>`)
    out.push(`<path d="${tail(Math.max(0, e - .12), e)}" fill="none" stroke="#fff3cf" stroke-width="2" stroke-linecap="round"/>`)
    const hd = at(e)
    out.push(`<circle cx="${f1(hd[0])}" cy="${f1(hd[1])}" r="7" fill="#ffc44d" opacity=".6" filter="url(#g3-glow)"/><circle cx="${f1(hd[0])}" cy="${f1(hd[1])}" r="3.4" fill="#fff"/>`)
  }

  // a ring on the ground, growing and fading
  const ring = (x: number, z: number, y: number, r: number, color: string, op: number) => {
    const q: string[] = []; for (let i = 0; i < 24; i++) { const a = i / 24 * Math.PI * 2; q.push(pt(x + Math.cos(a) * r, y, z + Math.sin(a) * r)) }
    out.push(`<path d="M${q.join('L')}Z" fill="none" stroke="${color}" stroke-width="1.6" opacity="${f1(op)}"/>`)
  }
  const pillar = (x: number, z: number, tall: number, color: string) => {
    const a = P(x, h, z), b = P(x, h + tall * c.rise, z)
    out.push(`<path d="M${f1(a[0])} ${f1(a[1])}L${f1(b[0])} ${f1(b[1])}" stroke="${color}" stroke-width="6" opacity=".35" filter="url(#g3-glow)"/>`)
    out.push(`<path d="M${f1(a[0])} ${f1(a[1])}L${f1(b[0])} ${f1(b[1])}" stroke="${color}" stroke-width="1.6"/>`)
    out.push(`<circle cx="${f1(b[0])}" cy="${f1(b[1])}" r="4.2" fill="${color}" stroke="#06243a" stroke-width="1.5"/>`)
    return b
  }
  for (const x of m.hubs) {
    const f = ((s + x.p[0] / 97) % 2.4) / 2.4
    ring(x.p[0], x.p[1], h, 5 + 16 * f, '#ffc44d', (1 - f) * .9 * c.rise)
    pillar(x.p[0], x.p[1], 20, '#ffc44d')
  }
  for (const tw of m.towns) {
    const f = ((s + tw.d) % 2.6) / 2.6
    ring(tw.p[0], tw.p[1], h, 5 + 18 * f, '#7fe3ff', (1 - f) * .9 * c.rise)
    const b = pillar(tw.p[0], tw.p[1], 30, '#7fe3ff')
    if (tw.l !== 'n') out.push(`<text x="${f1(b[0] + (tw.l === 'l' ? -9 : 9))}" y="${f1(b[1] + 5)}" text-anchor="${tw.l === 'l' ? 'end' : 'start'}" opacity="${f1(c.rise)}">${esc(tw.n)}</text>`)
  }
  return out.join('')
}
