import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// MAIL_ADMIN_API_URL lets the dev server proxy to an API that is not on the default port
// (the screenshot/demo environment uses it).
const api = process.env.MAIL_ADMIN_API_URL || 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  base: '/admin/',
  server: {
    proxy: {
      '/api': api
    }
  }
})
