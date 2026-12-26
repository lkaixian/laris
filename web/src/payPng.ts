import { rm } from './ui'

export const svgSrc = (svg: string) => 'data:image/svg+xml;utf8,' + encodeURIComponent(svg)
/** A payment QR as a PNG with the amount and reference under it: chat apps take no SVG, and a customer paying on the same phone opens the picture from the bank app. */
export async function savePng(q: { svg: string; amount: string; merchant: string | null; bank: string; reference: string }) {
  const im = new Image(); im.src = svgSrc(q.svg); await im.decode()
  const c = Object.assign(document.createElement('canvas'), { width: 720, height: 860 }), g = c.getContext('2d')!
  g.fillStyle = '#fff'; g.fillRect(0, 0, 720, 860); g.drawImage(im, 40, 20, 640, 640)
  g.fillStyle = '#000'; g.textAlign = 'center'
  g.font = 'bold 44px sans-serif'; g.fillText(rm(q.amount), 360, 720)
  g.font = '28px sans-serif'; g.fillText(q.merchant || q.bank, 360, 770); g.fillText(q.reference, 360, 815)
  Object.assign(document.createElement('a'), { href: c.toDataURL('image/png'), download: `payment-qr-${q.reference}.png` }).click()
}
