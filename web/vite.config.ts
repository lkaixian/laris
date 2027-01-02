import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Real mode: /api and /webhooks are proxied to the backend (override with VITE_API_PROXY).
const target = process.env.VITE_API_PROXY || 'http://localhost:5000'
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': target } },
  // the app, LARIS Builder (/builder, src/builder/), a business's website (/shop/<name>/, src/site/), and two small pages that talk to Google and to Meta (they alone get a looser Content-Security-Policy, see src/app.py)
  build: { rollupOptions: { input: { main: 'index.html', google: 'google.html', whatsapp: 'whatsapp.html', telegram: 'telegram.html', builder: 'builder.html', site: 'site.html' } } },
})
