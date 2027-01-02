// A business's website at /shop/<name>/<page> (web/site.html): the page customers open, without the app. The server writes the title and the words for search engines into it (src/api/websites.py, shell).
import { createRoot } from 'react-dom/client'
import '../theme.css'
import { ErrorBoundary } from '../ErrorBoundary'
import { ShopPage } from '../ShopView'

const part = (s = '') => { try { return decodeURIComponent(s) } catch { return s } }
const [, , token, ...page] = location.pathname.split('/')
createRoot(document.getElementById('root')!, { onCaughtError: () => undefined }).render(<ErrorBoundary level="root"><ShopPage token={part(token)} address={part(page.join('/')).replace(/\/$/, '')} /></ErrorBoundary>)
