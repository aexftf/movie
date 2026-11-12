import { defineConfig } from 'vite'
import uni from '@dcloudio/vite-plugin-uni'

// 本地联调：把 /api 代理到本地支付后端（payment-integration/local-server.py）。
// 前端全部使用相对路径 /api/...，因此只需在此转发，无需改动任何业务代码。
const API_TARGET = process.env.SHORTMAX_API_TARGET || 'http://127.0.0.1:3180'

export default defineConfig({
  plugins: [uni()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': {
        target: API_TARGET,
        changeOrigin: true,
        // 该网关响应慢（实测 5~40 秒），避免代理提前断开支付下单请求。
        timeout: 120000,
        proxyTimeout: 120000,
      },
    },
  },
})
