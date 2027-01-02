// The clock of the business on screen (GET /api/me, or the public page's own data), as on the server: src/db.py tz(). Malaysia unless it chose another.
export const HOME_ZONE = 'Asia/Kuala_Lumpur'
let zone = HOME_ZONE
export const tz = () => zone
export const setZone = (z?: string | null) => {
  try { new Intl.DateTimeFormat('en', { timeZone: z || HOME_ZONE }); zone = z || HOME_ZONE } catch { zone = HOME_ZONE }  // a zone this browser does not know
}
/** The date (2027-01-31) there, now or at a moment. */
export const dayThere = (at: string | number | Date = new Date()) => new Date(at).toLocaleDateString('en-CA', { timeZone: zone })
/** What this computer's clock says: offered at sign-up. */
export const ownZone = () => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone } catch { return undefined } }
export const zones = (now: string) => { const all = typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone').filter(z => z.includes('/')) : []; return [...new Set([HOME_ZONE, now, ...all])].sort() }
/** "Asia/Kuala_Lumpur (GMT+8)" */
export const zoneName = (z: string) => { try { return `${z.replace(/_/g, ' ')} (${new Intl.DateTimeFormat('en', { timeZone: z, timeZoneName: 'shortOffset' }).formatToParts().find(p => p.type === 'timeZoneName')?.value})` } catch { return z } }
/** A public page has no sign-in: its data carries the zone when it is not Malaysia's. */
export interface Zoned { time_zone?: string; shop?: { time_zone?: string } }
export const zoned = (v: Zoned | null) => setZone(v?.time_zone ?? v?.shop?.time_zone)
