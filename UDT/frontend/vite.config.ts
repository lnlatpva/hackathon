import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// Все запросы к API идут через Vite: на другом устройстве localhost бэкенда не нужен.
const apiTarget = process.env.VITE_API_PROXY || 'http://127.0.0.1:8000'
const apiProxy = { target: apiTarget, changeOrigin: true }

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': apiProxy,
      '/docs': apiProxy,
      '/openapi.json': apiProxy,
      '/health': apiProxy,
    },
  },
  // Для демонстрации готовой сборки сохраняем тот же прокси.
  preview: { host: '127.0.0.1', port: 4173, strictPort: true, proxy: {
    '/api': apiProxy, '/docs': apiProxy, '/openapi.json': apiProxy, '/health': apiProxy,
  } },
  test: { environment: 'node', include: ['src/tests/**/*.test.ts'] },
})
