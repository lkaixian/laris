// What an order still needs. Paid in full does not mean finished: the goods still have to go out and the invoice still has to be issued.
type Work = { stage: string; job: { status: string }; invoice: unknown; delivery: { complete: boolean; lines: unknown[] } }
export const workStage = <T extends Work>(c: T): T['stage'] =>
  c.stage !== 'paid' || c.job.status === 'done' || !c.delivery.lines.length ? c.stage : !c.delivery.complete ? 'in_production' : c.invoice ? 'paid' : 'delivered'
