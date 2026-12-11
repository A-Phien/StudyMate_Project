import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    // Chuyển các yêu cầu /api sang Python để giao diện và API hoạt động cùng nhau khi chạy local.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
