import type { Drama } from '../stores/drama'
import { uploadedSeries } from './uploadedManifest'

// 本次批量上传的真实视频，直接接入 App 播放列表。
// 服务器与 H5 使用同源部署，因此保留 /uploads/... 相对地址即可正常播放。
const uploadedDramas: Drama[] = uploadedSeries.map(item => ({
  id: item.id,
  title: item.title,
  category: item.category,
  cover: item.cover,
  views: '0',
  baseEarning: 0.5,
  isVipOnly: false,
  isPublished: true,
  description: '正版短剧内容，持续更新中。',
  tags: [item.category],
  episodes: item.episodes
}))

// 短剧列表只使用已上传的真实内容，不再混入演示短剧或假播放地址。
export const importedDramasWithUploads: Drama[] = uploadedDramas

export const mockRecords = Array.from({ length: 10 }, (_, i) => ({
  id: String(i + 1), dramaTitle: uploadedSeries[i % uploadedSeries.length].title, cover: uploadedSeries[i % uploadedSeries.length].cover,
  amount: [0.5, 0.6, 0.4][i % 3], multiplier: 1.5, createTime: `06-${String(10 - i).padStart(2, '0')} ${18 - i}:45`
}))

export const makeTrend = (days: number) => Array.from({ length: days }, (_, i) => ({
  date: `${String(Math.floor(i / 30) + 5).padStart(2, '0')}/${String(i % 30 + 1).padStart(2, '0')}`,
  amount: Math.round(300 + i * 42 + Math.sin(i * 1.4) * 180)
}))
