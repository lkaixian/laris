import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { Role } from './api'
import { t, useLang } from './i18n'

const ROLES: { id: Role; name: string; en: string; ms: string; zh: string; ta: string }[] = [
  { id: 'owner', name: 'Owner', en: 'Sees everything: costs, prices, team and settings', ms: 'Nampak semua: kos, harga, pasukan dan tetapan', zh: '可查看全部：成本、价格、团队与设置', ta: 'எல்லாவற்றையும் காணலாம்: செலவு, விலை, குழு, அமைப்புகள்' },
  { id: 'staff', name: 'Staff', en: 'Only what the owner allows: no costs unless given', ms: 'Hanya yang dibenarkan pemilik: tiada kos melainkan diberi', zh: '仅限老板允许的内容：未授权则看不到成本', ta: 'உரிமையாளர் அனுமதித்தவை மட்டும்: அனுமதியின்றி செலவு இல்லை' },
]
const LABEL = { en: 'Role (simulated)', ms: 'Peranan (simulasi)', zh: '角色（模拟）', ta: 'பங்கு (பாவனை)' }

// The "Role (simulated)" switch in the top bar: a pill that opens a small glass menu with each role, what it can see, and a tick on the current one.
export function RoleMenu({ role, onRole }: { role: Role; onRole: (r: Role) => void }) {
  useLang()
  const [open, setOpen] = useState(false)
  const [at, setAt] = useState(0)
  const wrap = useRef<HTMLDivElement>(null)
  const btn = useRef<HTMLButtonElement>(null)
  const items = useRef<(HTMLButtonElement | null)[]>([])
  const cur = ROLES.find(r => r.id === role) ?? ROLES[0]
  useEffect(() => {
    if (!open) return
    const down = (e: MouseEvent) => { if (!wrap.current?.contains(e.target as Node)) setOpen(false) }
    addEventListener('mousedown', down); return () => removeEventListener('mousedown', down)
  }, [open])
  useEffect(() => { if (open) items.current[at]?.focus() }, [open, at])
  const choose = (r: Role) => { onRole(r); setOpen(false); btn.current?.focus() }
  const key = (e: KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); setOpen(false); btn.current?.focus() }
    else if (e.key === 'ArrowDown') { e.preventDefault(); setAt(a => (a + 1) % ROLES.length) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setAt(a => (a + ROLES.length - 1) % ROLES.length) }
    else if (e.key === 'Tab') setOpen(false)
  }
  return (
    <div ref={wrap} className="rm-wrap" onKeyDown={open ? key : undefined}>
      <span className="rm-label">{t(LABEL)}</span>
      <button ref={btn} type="button" className="rm-btn" aria-haspopup="menu" aria-expanded={open} aria-label={`${t(LABEL)}: ${cur.name}`}
        onClick={() => { setAt(Math.max(0, ROLES.findIndex(r => r.id === role))); setOpen(o => !o) }}>
        <span className="rm-dot" data-role={cur.id} aria-hidden="true" />{cur.name}
        <svg className="rm-caret" data-open={open} viewBox="0 0 12 8" width="11" height="8" aria-hidden="true"><path d="M1 1.5l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
      </button>
      {open && (
        <div className="rm-menu" role="menu" aria-label={t(LABEL)}>
          {ROLES.map((r, i) => (
            <button key={r.id} ref={el => { items.current[i] = el }} type="button" role="menuitemradio" aria-checked={r.id === role} tabIndex={i === at ? 0 : -1} className="rm-item" onClick={() => choose(r.id)}>
              <span className="rm-dot rm-dot-lg" data-role={r.id} aria-hidden="true" />
              <span className="rm-text"><strong>{r.name}</strong><small>{t(r)}</small></span>
              <span className="rm-tick" aria-hidden="true">{r.id === role && <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="#06283a" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12l5 5 9-10" /></svg>}</span>
            </button>))}
        </div>
      )}
    </div>
  )
}
