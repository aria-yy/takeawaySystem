import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// ariayy.site 将静态资源挂在 /takeaway/；API 仍在站点根 /api、/health。
// 本地开发请打开 http://localhost:5173/takeaway/
// 若需根路径部署：VITE_BASE=/ npm run build
const base = process.env.VITE_BASE || '/takeaway/'

// https://vite.dev/config/
export default defineConfig({
  base,
  plugins: [react()],
  optimizeDeps: {
    include: ['lucide-react', '@astryxdesign/core/TextInput'],
  },
  server: {
    // 监听所有网卡：同一 Wi-Fi 下手机/其他设备可通过 http://<本机IP>:5173/takeaway/ 访问
    host: true,
    proxy: {
      // 开发：前端 npm run dev → FastAPI（Compose 或本机 uvicorn）
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
