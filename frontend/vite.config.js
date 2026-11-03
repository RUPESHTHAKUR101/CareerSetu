import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, /api is proxied to the FastAPI backend so the app and API share an origin. 127.0.0.1 rather than
// "localhost": on Windows, Node may resolve localhost to ::1 while uvicorn listens on IPv4 only.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: { '/api': { target: process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000', changeOrigin: true } },
  },
  preview: { host: '127.0.0.1', port: 4173 },
  build: {
    chunkSizeWarningLimit: 700,
    rollupOptions: {
      output: {
        // Vendor chunks: cached separately from app code and loaded in parallel.
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom', 'i18next', 'react-i18next'],
          charts: ['recharts'],
          motion: ['framer-motion', 'lucide-react'],
        },
      },
    },
  },
})
