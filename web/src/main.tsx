import { createRoot } from 'react-dom/client'
import './theme.css'
import './glass.css'
import './ocean.css'
import { Suspense } from 'react'
import { lazyNamed } from './lazyPage'
import { ErrorBoundary } from './ErrorBoundary'
import { initSkin } from './skin'
import { guardFetch, sandboxOn } from './sandbox'
import { PublicRoot, isPublicPage } from './PublicPages'
import { HOME } from './own'
import { getToken } from './api'
import { askTabs } from './tabs'

const App = lazyNamed(() => import('./App').then(m => ({ App: m.default })), 'App')

if (!sandboxOn()) await askTabs(() => !!getToken())

const goHome = HOME && !getToken() && ['', '#', '#/', '#/welcome'].includes(location.hash)
if (goHome) location.replace(HOME)

initSkin()
if (sandboxOn()) guardFetch(window)

// Installable app with an offline shell (public/sw.js). Not in development, where it would serve stale files.
if (import.meta.env.PROD && 'serviceWorker' in navigator) void navigator.serviceWorker.register('/sw.js').catch(() => undefined)

// onCaughtError: the boundary logs the error itself (once), so React's duplicate log is off.
if (!goHome) createRoot(document.getElementById('root')!, { onCaughtError: () => undefined }).render(<ErrorBoundary level="root">{isPublicPage(location.hash) ? <PublicRoot /> : <Suspense fallback={null}><App /></Suspense>}</ErrorBoundary>)
