import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // In development, /api is proxied to FastAPI so no CORS setup is needed.
  server: { port: 5173, proxy: { '/api': process.env.API_PROXY ?? 'http://localhost:8000' } },
  build: {
    rolldownOptions: {
      output: { codeSplitting: { groups: [{ name: 'charts', test: /node_modules[\\/](recharts|d3-)/ }] } },
    },
  },
})
