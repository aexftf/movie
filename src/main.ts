import { createSSRApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { installAccessTransport, appPages, appToken, allowApp } from './utils/access'

// ★ 2026-09-29：H5 端多入口降级的"启动成功"标记。
//   index.html 里 inline 的降级脚本会轮询 window.__SM_BOOTED__：
//   - 0 / 未定义 = main.ts 还没加载或卡住 → 15 秒后自动跳下一入口
//   - 2 = main.ts 已执行（当前位置）→ 取消自动跳转
//   在 import 完成、createApp 返回之前设置（最坏情况下保住这条命）
//   —— 比依赖所有资源加载完的 load 事件更可靠（图片/CDN 慢也不会被误判）。
;(window as any).__SM_BOOTED__ = 2

export function createApp() {
  installAccessTransport()
  const app = createSSRApp(App)
  app.use(createPinia())
  app.mixin({ onShow() {
    const pages=getCurrentPages();const route=pages[pages.length-1]?.route||''
    if(route.includes('/admin/'))return
    let permission=appPages[route.split('/').pop()||'']
    if(route.endsWith('/records')){
      const type=(pages[pages.length-1] as any)?.options?.type||'history'
      permission=type==='history'?'app.history':type==='favorite'?'app.favorite':'app.wallet'
    }
    if(permission&&appToken())void allowApp(permission).then(ok=>{if(!ok)uni.reLaunch({url:'/pages/profile/profile'})})
  } })
  return { app }
}
