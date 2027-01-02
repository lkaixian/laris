// A business's own server (LARIS Enterprise): src/app.py marks the page, so nothing of our website shows even for a moment.
export const OWN = document.documentElement.hasAttribute('data-own')
// A business with a database and an address of its own at LARIS Cloud (src/stores.py): its sign-in page is its own too, but plans and prices stay.
export const STORE = document.documentElement.hasAttribute('data-store')
// The business made its own home page for this server (src/homepage.py): people who are not signed in start there.
export const HOME = document.documentElement.hasAttribute('data-home') ? '/site/' : ''
export const HOUSE = OWN || STORE
// Pages that sell LARIS or open an account with us: on an own server their addresses lead to its sign-in page.
export const SALES = STORE ? ['welcome', 'enterprise', 'product', 'community', 'forum', 'security', 'register', 'open'] : ['welcome', 'pricing', 'enterprise', 'product', 'community', 'forum', 'security', 'register', 'start']
