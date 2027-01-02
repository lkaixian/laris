// What the editors hold and have not sent yet lives here, not in a screen: going to another page and back loses nothing.
import type { Autosave } from './logic'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export interface Held { save: Autosave<any> }
export const kept = new Map<string, Held>()
addEventListener('beforeunload', e => { if ([...kept.values()].some(k => k.save.dirty())) e.preventDefault() })
export const drop = (id: string) => { kept.get(id)?.save.stop(); kept.delete(id) }
export const forgetUnsaved = () => [...kept.keys()].forEach(drop)
export const sendUnsaved = () => kept.forEach(k => { if (k.save.dirty()) void k.save.flush() })
addEventListener('laris:online', sendUnsaved)
