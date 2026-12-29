import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const api = { '/api/voice/live': { target: 'http://127.0.0.1:8010', ws: true }, '/api': 'http://127.0.0.1:8010' }
export default defineConfig({
  plugins: [react()],
  worker: { format: 'es' },
  server: { port: 5180, strictPort: true, proxy: api },
  // `npm run preview` serves the production build (fast); `-- --host` also opens it to phones on the same Wi-Fi
  preview: { port: 4180, strictPort: true, proxy: api, allowedHosts: ['.trycloudflare.com'] },
})

