import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

const STORAGE_KEY = 'shortmax:admin:v1'

export const useAdminStore = defineStore('admin', () => {
  const saved = (uni.getStorageSync(STORAGE_KEY) || {}) as { wechatId?: string }
  const wechatId = ref(saved.wechatId || 'shortmax_service')

  async function loadConfig() {
    try {
      const response = await fetch('/api/config', { cache: 'no-store' })
      const data = await response.json()
      if (response.ok && String(data.wechatId || '').trim()) wechatId.value = String(data.wechatId).trim()
      return response.ok
    } catch { return false }
  }

  async function setWechatId(value: string) {
    const normalized = value.trim()
    if (!normalized) return false
    try {
      const response = await fetch('/api/admin/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ wechatId: normalized }) })
      const data = await response.json()
      if (!response.ok) return false
      wechatId.value = data.wechatId
      return true
    } catch { return false }
  }

  watch(wechatId, value => uni.setStorageSync(STORAGE_KEY, { wechatId: value }))

  return { wechatId, setWechatId, loadConfig }
})
