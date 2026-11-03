import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, /api is proxied to the FastAPI backend so the app and API share an origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.VITE_PROXY_TARGET || 'http://localhost:8000', changeOrigin: true } },
  },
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
