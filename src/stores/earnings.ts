import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { mockRecords } from '../utils/mock'

export interface EarningRecord { id: string; dramaTitle: string; cover: string; amount: number; multiplier: number; createTime: string }
export const useEarningsStore = defineStore('earnings', () => {
  const stored = uni.getStorageSync('shortmax:earnings:v2')
  // Remove legacy demo rows (numeric ids) so the earnings page only shows real viewing income.
  const initial = Array.isArray(stored) ? stored.filter((item: EarningRecord) => !/^\d+$/.test(String(item?.id || ''))) : []
  const records = ref<EarningRecord[]>(initial)
  const trends = ref({ 7: [], 30: [], 90: [] } as Record<number, { date: string; amount: number }[]>)
  function addRecord(record: EarningRecord) {
    records.value.unshift(record)
    records.value = records.value.filter((item, index, list) => list.findIndex(other => other.id === item.id) === index).slice(0, 100)
  }
  watch(records, value => uni.setStorageSync('shortmax:earnings:v2', value), { deep: true })
  return { records, trends, addRecord }
})
