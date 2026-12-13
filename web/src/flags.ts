import { useFetch } from './ui'

// Which JS-SEZ 2.0 modules the server has switched on (GET /api/jssez/flags). While loading or on failure every module reads as off, so a hidden screen never flashes.
export interface Flags { chatcheck: boolean; verify: boolean; cohort: boolean; opportunities: boolean; finpack: boolean; crossborder_guide: boolean; crossborder_shipping: boolean }
const OFF: Flags = { chatcheck: false, verify: false, cohort: false, opportunities: false, finpack: false, crossborder_guide: false, crossborder_shipping: false }
export const useFlags = (): Flags => useFetch<Flags>('/jssez/flags').data ?? OFF
