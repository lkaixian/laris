import { createRoot } from 'react-dom/client'
import './theme.css'
import './glass.css'
import './ocean.css'
import App from './App'
import { ErrorBoundary } from './ErrorBoundary'
import { initSkin } from './skin'
import { guardFetch, sandboxOn } from './sandbox'

initSkin()
if (sandboxOn()) guardFetch(window)

// Installable app with an offline shell (public/sw.js). Not in development, where it would serve stale files.
if (import.meta.env.PROD && 'serviceWorker' in navigator) void navigator.serviceWorker.register('/sw.js').catch(() => undefined)

// onCaughtError: the boundary logs the error itself (once), so React's duplicate log is off.
createRoot(document.getElementById('root')!, { onCaughtError: () => undefined }).render(<ErrorBoundary level="root"><App /></ErrorBoundary>)
