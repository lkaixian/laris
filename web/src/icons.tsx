// Small inline SVG icons (no icon library, nothing fetched). Decorative: always aria-hidden, the text next to them carries the meaning.
// Add one: put its path data in P below and add the name to IconName.
const P = {
  globe: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3 12h18 M12 3c5 5 5 13 0 18 M12 3c-5 5-5 13 0 18',
  store: 'M4 10v10h16V10 M3 10l2-6h14l2 6z M9 20v-5h6v5',
  monitor: 'M3 5h18v11H3z M9 20h6 M12 16v4',
  phone: 'M7 3h10v18H7z M11 18h2',
  server: 'M4 4h16v7H4z M4 13h16v7H4z M8 7.5h.01 M8 16.5h.01',
  home: 'M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z',
  tracker: 'M9 4h6v3H9z M7 5H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-1 M9 12h6 M9 16h6',
  jobs: 'M3 8h18v12H3z M9 8V5h6v3 M3 13h18',
  contacts: 'M16 20v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 18.5V20 M10 12a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M17 5.2a3.5 3.5 0 0 1 0 6.6 M20 20v-1.5a3.5 3.5 0 0 0-2.5-3.3',
  quote: 'M6 3h8l4 4v4 M14 3v4h4 M6 3v18h5 M9 9h3 M9 13h2 M14 18h7 M18 15l3 3-3 3',
  ask: 'M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z',
  camera: 'M4 8h3l2-3h6l2 3h3v11H4z M12 17a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z',
  alerts: 'M3 17l6-6 4 4 8-8 M15 7h6v6',
  activity: 'M3 12h4l3-8 4 16 3-8h4',
  assistant: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z M19 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z',
  team: 'M15 20v-1.5a3.5 3.5 0 0 0-3.5-3.5h-4A3.5 3.5 0 0 0 4 18.5V20 M9.5 12a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M19 8v6 M16 11h6',
  roles: 'M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z',
  settings: 'M4 7h10 M18 7h2 M4 17h2 M10 17h10 M16 5v4 M8 15v4',
  menu: 'M4 6h16 M4 12h16 M4 18h16',
  close: 'M6 6l12 12 M18 6L6 18',
  search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-4.3-4.3',
  sun: 'M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M12 2v2 M12 20v2 M4.9 4.9l1.4 1.4 M17.7 17.7l1.4 1.4 M2 12h2 M20 12h2 M4.9 19.1l1.4-1.4 M17.7 6.3l1.4-1.4',
  bell: 'M6 9a6 6 0 0 1 12 0c0 6 2 7 2 7H4s2-1 2-7 M10 20a2 2 0 0 0 4 0',
  moon: 'M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z',
  left: 'M15 6l-6 6 6 6',
  right: 'M9 6l6 6-6 6',
  down: 'M6 9l6 6 6-6',
  back: 'M19 12H5 M11 6l-6 6 6 6',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0',
  logout: 'M10 4H5v16h5 M15 8l4 4-4 4 M19 12H9',
  check: 'M5 12.5l4.5 4.5L19 7',
  gauge: 'M4 18a8 8 0 1 1 16 0 M12 18l4-6',
  grip: 'M9 6h.01 M15 6h.01 M9 12h.01 M15 12h.01 M9 18h.01 M15 18h.01',
  pencil: 'M4 20l1-4 11-11 3 3-11 11z M14 7l3 3',
  truck: 'M2 6h12v10H2z M14 10h4l4 3v3h-8z M6.5 19a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z M17.5 19a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z',
  box: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M4 7.5l8 4.5 8-4.5 M12 12v9',
  book: 'M5 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H5z M21 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z',
  lock: 'M6 11h12v9H6z M8 11V8a4 4 0 0 1 8 0v3',
  plug: 'M9 3v5 M15 3v5 M7 8h10v3a5 5 0 0 1-10 0z M12 16v5',
  plus: 'M12 5v14 M5 12h14',
  undo: 'M9 14 4 9l5-5 M4 9h10.5a5.5 5.5 0 0 1 0 11H11',
  redo: 'M15 14l5-5-5-5 M20 9H9.5a5.5 5.5 0 0 0 0 11H13',
  upload: 'M12 16V4 M7 9l5-5 5 5 M4 20h16',
  key: 'M14 10a4 4 0 1 1-3.9 3L3 20v-3l2-1v-2l2-1 3.1-3.1A4 4 0 0 1 14 10z M16 8h.01',
  warn: 'M12 3l10 18H2z M12 10v5 M12 18h.01',
  info: 'M12 11v7 M12 6h.01',
  clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2',
  pipeline: 'M4 5h4v14H4z M10 5h4v9h-4z M16 5h4v6h-4z',
  inbox: 'M3 13l3-8h12l3 8v6H3z M3 13h5l1 3h6l1-3h5',
  revenue: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M14.6 9.3c-.5-.8-1.4-1.3-2.6-1.3-1.5 0-2.6.8-2.6 1.9 0 2.7 5.2 1.3 5.2 4 0 1.2-1.2 2-2.7 2-1.2 0-2.2-.5-2.8-1.4 M12 6.4V8 M12 16v1.6',
} as const

export type IconName = keyof typeof P

export function Icon({ name, className = 'size-5' }: { name: IconName; className?: string }) {
  return (
    <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={`shrink-0 ${className}`}>
      <path d={P[name]} />
    </svg>
  )
}
