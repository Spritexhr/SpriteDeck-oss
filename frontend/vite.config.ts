import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

const backendTarget = process.env.VITE_BACKEND_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    }
  },
  server: {
    port: 5173,
    host: '0.0.0.0',
    proxy: {
      '/api': {
        target: backendTarget,
        changeOrigin: true
      },
      '/media': {
        target: backendTarget,
        changeOrigin: true
      },
      '/admin': {
        target: backendTarget,
        changeOrigin: true
      },
      '/static': {
        target: backendTarget,
        changeOrigin: true
      }
    }
  }
})
