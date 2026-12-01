import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Build with VITE_BASE_PATH=/benote/ when mounted below an existing site.
const base = process.env.VITE_BASE_PATH || '/'
if (!/^\/(?:[A-Za-z0-9_-]+\/)*$/.test(base)) throw new Error('VITE_BASE_PATH must be an absolute path ending in /, for example /benote/')
export default defineConfig({
  base,
  plugins: [vue()],
  server: { proxy: { [`${base}api`]: { target: process.env.BENOTE_API_PROXY || 'http://127.0.0.1:8000', rewrite: path => path.replace(new RegExp(`^${base}api`), '/api') } } },
})
