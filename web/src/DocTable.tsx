import type { ReactNode } from 'react'

/** A comparison table for reading. On a phone each row becomes a small card with the column names in it; the roles keep it a table for a screen reader (theme.css .help-table). */
export const DocTable = ({ head, rows }: { head: string[]; rows: ReactNode[][] }) => (
  <table role="table" className="help-table">
    <thead role="rowgroup"><tr role="row">{head.map((h, i) => <th key={i} role="columnheader" scope="col">{h}</th>)}</tr></thead>
    <tbody role="rowgroup">{rows.map((r, i) => <tr key={i} role="row">{r.map((c, j) => j ? <td key={j} role="cell" data-head={head[j]}><div>{c}</div></td> : <th key={j} role="rowheader" scope="row">{c}</th>)}</tr>)}</tbody>
  </table>
)
