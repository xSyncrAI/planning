import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const target = process.env.SYNCRAI_DEV_API_TARGET || 'http://127.0.0.1:8000'
const headers = { 'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store' }
const proxy = { '/api': { target, changeOrigin: true } }

export default defineConfig({
  server: { proxy, headers },
  preview: { proxy, headers },
  plugins: [react()],
  test: { include: ['src/**/*.test.{ts,tsx}'], environment: 'jsdom', setupFiles: ['./src/test/setup.ts'] },
})
