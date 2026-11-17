import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Proxy: when the React app requests "/api/monitors", the Vite dev
    // server forwards it to FastAPI as "http://localhost:8000/monitors".
    // To the browser everything comes from one address, so there are no
    // cross-origin (CORS) problems during development.
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
