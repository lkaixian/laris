import { ARTICLES } from './help/articles'
import type { GUIDES } from './guides'

// What the sidebar, headings and banners need to open a "?" guide. The panel and its step texts are a separate chunk (Guide.tsx).
export const GUIDE_EVENT = 'laris:guide'
// The pages with a guide of their own. The type makes the build fail if guides*.ts and this list differ.
const OWN: Record<keyof typeof GUIDES, 1> = { home: 1, jobs: 1, followups: 1, track: 1, customers: 1, catalog: 1, activity: 1, team: 1, roles: 1, settings: 1, privacy: 1, 'api-access': 1, 'ai-settings': 1, status: 1, licence: 1, issuer: 1, tracker: 1, contacts: 1, ask: 1, alerts: 1 }
export const openGuide = (navKey: string) => dispatchEvent(new CustomEvent(GUIDE_EVENT, { detail: navKey }))
export const hasGuide = (navKey: string) => navKey in OWN || ARTICLES.some(a => a.navKeys.includes(navKey) && a.body.some(b => 'steps' in b && b.steps.length > 0))

// Open the page first (if needed), then the guide once it has drawn.
export function startGuide(navKey: string) {
  if ((location.hash.split('/')[1] || 'home').split('?')[0] !== navKey) location.hash = `#/${navKey}`
  setTimeout(() => openGuide(navKey), 350)
}
