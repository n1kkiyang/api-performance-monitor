import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Proxy: during development, requests to /api/... are forwarded to
    // FastAPI on port 8000 (which serves its API under /api too).
    // To the browser everything comes from one address, so there are no
    // cross-origin (CORS) problems.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  // Settings for "npm test" (Vitest)
  test: {
    environment: 'jsdom', // a fake browser, so components can render in tests
    setupFiles: './src/test/setup.js',
  },
})
