import { Suspense, useEffect, useState } from 'react'
import { lazyNamed } from './lazyPage'
import { ToastProvider } from './Toast'

// The pages a customer, driver, supplier or partner opens from a link: outside the shell, no sign-in. main.tsx starts these without the staff app
// (App.tsx), so somebody opening a shop on a phone does not download it.
const PartnerRoute = lazyNamed(() => import('./Partner').then(m => ({ PartnerRoute: m.PartnerRoute })), 'PartnerRoute')
const Accept = lazyNamed(() => import('./Accept').then(m => ({ Accept: m.default })), 'Accept')
const DeliverySign = lazyNamed(() => import('./DeliverySign').then(m => ({ DeliverySign: m.default })), 'DeliverySign')
const SupplierPortal = lazyNamed(() => import('./SupplierPortal').then(m => ({ SupplierPortal: m.default })), 'SupplierPortal')
const ScanPage = lazyNamed(() => import('./ScanPage').then(m => ({ ScanPage: m.default })), 'ScanPage')
const DevicePage = lazyNamed(() => import('./DevicePage').then(m => ({ DevicePage: m.default })), 'DevicePage')
const BookingPage = lazyNamed(() => import('./CustomerPages'), 'BookingPage')
const CustomerAccount = lazyNamed(() => import('./CustomerPages'), 'CustomerAccount')
const OrderTrack = lazyNamed(() => import('./CustomerOrder'), 'OrderTrack')
const PaidPage = lazyNamed(() => import('./CustomerOrder'), 'PaidPage')
const ShopPage = lazyNamed(() => import('./ShopView'), 'ShopPage')
const BuyerProfile = lazyNamed(() => import('./Passport').then(m => ({ BuyerProfile: m.default })), 'BuyerProfile')

const LinkMiss = lazyNamed(() => import('./CustomerFrame'), 'LinkMiss')

const PAGES = { q: Accept, d: DeliverySign, s: SupplierPortal, o: OrderTrack, c: CustomerAccount, b: BookingPage, p: BuyerProfile, passport: BuyerProfile, shop: ShopPage, scan: ScanPage, device: DevicePage, paid: PaidPage }
const part = (hash: string, n: number) => hash.split('/')[n]?.split('?')[0] ?? ''
export const isPublicPage = (hash: string) => part(hash, 1) in PAGES || ['partner', 'partner-invite'].includes(part(hash, 1))

export function PublicPage({ hash }: { hash: string }) {
  const Page = PAGES[part(hash, 1) as keyof typeof PAGES]
  if (!Page) return <PartnerRoute hash={hash} />
  const token = part(hash, 2)
  const bare = Page === ScanPage || Page === PaidPage  // these two have no link of their own in the address
  if (!token && !bare) return <LinkMiss shop={Page === ShopPage} />
  return <Page key={bare ? hash : token} token={token} />  // another code is another page: nothing of the last one stays
}

export function PublicRoot() {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const h = () => { if (isPublicPage(location.hash)) setHash(location.hash); else location.reload() }  // on to the app itself: start that
    addEventListener('hashchange', h); return () => removeEventListener('hashchange', h)
  }, [])
  return <ToastProvider><Suspense fallback={null}><PublicPage hash={hash} /></Suspense></ToastProvider>
}
