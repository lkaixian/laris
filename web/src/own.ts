// A business's own server (LARIS Enterprise): src/app.py marks the page, so nothing of our website shows even for a moment.
export const OWN = document.documentElement.hasAttribute('data-own')
// Pages that sell LARIS or open an account with us: on an own server their addresses lead to its sign-in page.
export const SALES = ['welcome', 'pricing', 'enterprise', 'register', 'start']
