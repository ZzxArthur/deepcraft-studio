import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const proxy = {
  '/api': 'http://127.0.0.1:8100',
  '/outputs': 'http://127.0.0.1:8100',
}

export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5174, proxy },
  preview: { proxy },
})
