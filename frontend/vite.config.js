import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, /api is proxied to the FastAPI backend so the app and API share an origin.
export default defineConfig({
  plugins: [react()],
  // A public demo link (Cloudflare Tunnel or ngrok) reaches the preview server under its own address.
  preview: { allowedHosts: ['.trycloudflare.com', '.ngrok-free.app', '.ngrok.app'] },
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.VITE_PROXY_TARGET || 'http://localhost:8000', changeOrigin: true } },
  },
})
