// What an order still needs. Paid in full does not mean finished: the goods still have to go out and the invoice still has to be issued.
// An invoice made without a signature, for goods that all went out, settles the delivery too: nobody waits for that signature any more.
const out = (c: Work) => c.delivery.complete || (!!c.invoice && c.delivery.lines.every(l => { const x = l as { issued?: string; ordered?: string }; return Number(x.issued) >= Number(x.ordered) }))
type Work = { stage: string; job: { status: string }; invoice: unknown; delivery: { complete: boolean; lines: unknown[] } }
export const workStage = <T extends Work>(c: T): T['stage'] =>
  c.stage !== 'paid' || c.job.status === 'done' || !c.delivery.lines.length ? c.stage : !out(c) ? 'in_production' : c.invoice ? 'paid' : 'delivered'

// Where an order stands, in words: the order page and the job cards say the same.
export const STAGE_NAME = {
  awaiting_deposit: { en: 'Waiting for the deposit', ms: 'Menunggu deposit', zh: '等待订金', ta: 'முன்பணத்திற்காகக் காத்திருக்கிறது' },
  in_production: { en: 'In production', ms: 'Dalam pengeluaran', zh: '制作中', ta: 'தயாரிப்பில்' },
  delivered: { en: 'Delivered', ms: 'Telah dihantar', zh: '已送达', ta: 'வழங்கப்பட்டது' },
  awaiting_payment: { en: 'Waiting for payment', ms: 'Menunggu bayaran', zh: '等待付款', ta: 'பணத்திற்காகக் காத்திருக்கிறது' },
  paid: { en: 'Paid', ms: 'Dibayar', zh: '已付款', ta: 'செலுத்தப்பட்டது' },
}
