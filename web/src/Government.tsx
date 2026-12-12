import { PageHeader } from './ui'
import { GOV, t, useLang } from './i18n'
import { SstWorksheet } from './SstWorksheet'

// The "Government" page: what LARIS checks against LHDN and what it only prepares for you to file yourself.
export function GovernmentView() {
  useLang()
  return <div className="grid gap-4"><PageHeader title={t(GOV.govTitle)} description={t(GOV.govDesc)} /><SstWorksheet /></div>
}
