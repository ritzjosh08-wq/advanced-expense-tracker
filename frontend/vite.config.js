import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    // The dashboard file includes Recharts (~140 kB gzipped). It only loads after login,
    // so the login page stays small; allow it without the default 500 kB warning.
    chunkSizeWarningLimit: 600,
  },
})
