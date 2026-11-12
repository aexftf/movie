import { allowApp, access } from '../utils/access'
import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import { MEMBER_CONFIG, type MemberLevel } from '../utils/constants'

export interface WatchHistoryItem {
  dramaId: string
  title: string
  cover: string
  episode: number
  watchedAt: string
}

export interface RechargeRecord {
  id: string
  level: MemberLevel
  amount: number
  method: string
  status: 'success' | 'pending'
  createdAt: string
}

export interface WithdrawalRecord {
  id: string
  amount: number
  method: string
  status: 'processing' | 'success'
  createdAt: string
  qrCodeUrl?: string
  payoutType?: 'image' | 'usdt'
}

export interface UserNotification {
  id: string
  title: string
  content: string
  createdAt: string
  read: boolean
}

export interface AccountRecord {
  id: string
  username: string
  phone: string
  password: string
  nickname: string
  createdAt: string
  enabled: boolean
}

// v3 resets the demo account to the requested baseline: every new/existing
// local account starts as an ordinary member and only becomes paid after recharge.
const STORAGE_KEY = 'shortmax:user:v3'

export const useUserStore = defineStore('user', () => {
  const saved = (uni.getStorageSync(STORAGE_KEY) || {}) as Record<string, any>
  const legacyToken = String(saved.token || '')
  const token = ref(legacyToken && !legacyToken.startsWith('mock-token') && !legacyToken.startsWith('token-U') ? legacyToken : '')
  const username = ref(saved.username ?? '')
  const phone = ref(saved.phone ?? '')
  const nickname = ref(saved.nickname ?? '剧享用户')
  const inviteCode = ref(saved.inviteCode ?? '')
  const avatar = ref(saved.avatar ?? '/static/images/avatar.jpg')
  const memberLevel = ref<MemberLevel>(saved.memberLevel ?? 'none')
  const memberExpire = ref(saved.memberExpire ?? '')
  const balance = ref(saved.balance ?? 0)
  const totalEarnings = ref(saved.totalEarnings ?? 0)
  const watchEarnings = ref(saved.watchEarnings ?? 0)
  const todayEarnings = ref(saved.todayEarnings ?? 0)
  const weekEarnings = ref(saved.weekEarnings ?? 0)
  const monthEarnings = ref(saved.monthEarnings ?? 0)
  const earningsDay = ref(saved.earningsDay ?? new Date().toISOString().slice(0, 10))
  const favorites = ref<string[]>(saved.favorites ?? [])
  const history = ref<WatchHistoryItem[]>(saved.history ?? [])
  const rechargeRecords = ref<RechargeRecord[]>(saved.rechargeRecords ?? [])
  const withdrawalRecords = ref<WithdrawalRecord[]>(saved.withdrawalRecords ?? [])
  const notifications = ref<UserNotification[]>(saved.notifications ?? [
    { id: 'honor-recharge-announcement', title: '充值公告', content: '恭喜 ID65*** 充值荣耀会员', createdAt: '系统公告', read: false },
    { id: 'welcome', title: '欢迎来到剧享 ShortMax', content: '当前为普通会员，充值后即可升级并获得更高收益上限。', createdAt: '今天 09:41', read: false },
    { id: 'referral-announcement', title: '一级邀请补贴公告', content: '一级直属好友使用你的邀请码注册，并升级为付费会员后，只要其会员在有效期内，每天按档位给你发放补贴：黄金会员 20 元/天、钻石会员 40 元/天、荣耀会员 100 元/天、至尊会员 300 元/天、无双会员 600 元/天，多位好友的补贴可叠加，自动到账。好友降级、退款或会员到期后，补贴从次日起停发，已发放的部分不追回。体验版会员不参与邀请收益，升级为黄金、钻石、荣耀、至尊或无双会员后次日起恢复。', createdAt: '活动公告', read: false }
  ])
  const settings = ref(saved.settings ?? { autoplay: true, notifications: true, cellularPlay: false })
  const member = computed(() => MEMBER_CONFIG[memberLevel.value])
  const unreadCount = computed(() => notifications.value.filter(item => !item.read).length)
  const isLoggedIn = computed(() => Boolean(token.value))

  function ensureReferralAnnouncement() {
    const content = `一级直属好友使用你的邀请码注册，并升级为付费会员后，只要其会员在有效期内，每天按档位给你发放补贴：黄金会员 20 元/天、钻石会员 40 元/天、荣耀会员 100 元/天、至尊会员 300 元/天、无双会员 600 元/天，多位好友的补贴可叠加，自动到账。好友降级、退款或会员到期后，补贴从次日起停发，已发放的部分不追回。体验版会员不参与邀请收益，升级为黄金、钻石、荣耀、至尊或无双会员后次日起恢复。`
    const existing = notifications.value.find(item => item.id === 'referral-announcement')
    if (existing) {
      existing.title = '一级邀请补贴公告'
      existing.content = content
      return
    }
    notifications.value.unshift({
      id: 'referral-announcement',
      title: '一级邀请补贴公告',
      content,
      createdAt: '活动公告',
      read: false
    })
  }

  function applyServerUser(value: Record<string, any>, exact = true) {
    if (Array.isArray(value.rechargeRecords)) rechargeRecords.value = [...value.rechargeRecords].reverse()
    access.appPermissions = value.permissions || []
    username.value = value.username ?? username.value
    phone.value = value.phone ?? phone.value
    nickname.value = value.nickname ?? nickname.value
    inviteCode.value = value.inviteCode ?? inviteCode.value
    memberLevel.value = value.memberLevel ?? memberLevel.value
    memberExpire.value = value.memberExpire ?? memberExpire.value
    if (exact) {
      balance.value = Number(value.balance ?? balance.value)
      totalEarnings.value = Number(value.totalEarnings ?? totalEarnings.value)
      watchEarnings.value = Number(value.watchEarnings ?? watchEarnings.value)
      todayEarnings.value = Number(value.todayEarnings ?? todayEarnings.value)
      earningsDay.value = value.earningsDay ?? earningsDay.value
    } else {
      balance.value = Math.max(balance.value, Number(value.balance ?? 0))
      totalEarnings.value = Math.max(totalEarnings.value, Number(value.totalEarnings ?? 0))
      watchEarnings.value = Math.max(watchEarnings.value, Number(value.watchEarnings ?? 0))
      todayEarnings.value = Math.max(todayEarnings.value, Number(value.todayEarnings ?? 0))
    }
  }

  async function syncProfile() {
    if (!token.value) return false
    try {
      const response = await fetch('/api/profile', { headers: { Authorization: `Bearer ${token.value}` }, cache: 'no-store' })
      const data = await response.json()
      if (!response.ok) { if (response.status === 401 || response.status === 403) token.value = ''; return false }
      applyServerUser(data.user)
      const recordsResponse = await fetch('/api/withdrawals', { headers: { Authorization: `Bearer ${token.value}` }, cache: 'no-store' })
      if (recordsResponse.ok) withdrawalRecords.value = (await recordsResponse.json()).withdrawals
      return true
    } catch { return false }
  }

  async function addEarning(amount: number) {
    if (!token.value) return 0
    try {
      const response = await fetch('/api/earning', { method:'POST', headers:{'Content-Type':'application/json',Authorization:`Bearer ${token.value}`}, body:JSON.stringify({amount}) })
      const data=await response.json()
      if(!response.ok){await syncProfile();return 0}
      applyServerUser(data.user)
      const actual=Number(data.actual||0)
      weekEarnings.value+=actual; monthEarnings.value+=actual
      return actual
    } catch { return 0 }
  }

  async function activate(level: MemberLevel, method = '微信支付') {
    try {
      const response=await fetch('/api/member',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token.value}`},body:JSON.stringify({level})})
      const data=await response.json()
      if(!response.ok){uni.showToast({title:data.error||'开通失败',icon:'none'});return false}
      applyServerUser(data.user)
    } catch {uni.showToast({title:'网络异常，请稍后重试',icon:'none'});return false}
    memberLevel.value = level
    const expire = new Date()
    expire.setFullYear(expire.getFullYear() + 1)
    memberExpire.value = expire.toISOString().slice(0, 10)
    rechargeRecords.value.unshift({
      id: `R${Date.now()}`,
      level,
      amount: MEMBER_CONFIG[level].price,
      method,
      status: 'success',
      createdAt: new Date().toLocaleString('zh-CN', { hour12: false })
    })
    notifications.value.unshift({
      id: `N${Date.now()}`,
      title: `${MEMBER_CONFIG[level].name}开通成功`,
      content: `会员有效期至 ${memberExpire.value}，每日收益上限 ${MEMBER_CONFIG[level].dailyCap} 元。`,
      createdAt: '刚刚',
      read: false
    })
    return true
  }

  async function toggleFavorite(dramaId: string) {
    if(!await allowApp('app.favorite',token.value))return false
    favorites.value = favorites.value.includes(dramaId)
      ? favorites.value.filter(id => id !== dramaId)
      : [dramaId, ...favorites.value]
    return true
  }

  async function addHistory(item: WatchHistoryItem) {
    if(!await allowApp('app.history',token.value,false))return
    history.value = [item, ...history.value.filter(entry => entry.dramaId !== item.dramaId)].slice(0, 50)
  }

  // payout = 收款信息，两种形态：已上传二维码图片路径，或 USDT（TRC20）地址文本。
  // 线上字段名仍沿用 qrCodeUrl（后端 /api/withdraw 读这个 key），不要改。
  async function withdraw(amount: number, method: string, payout?: string) {
    if(!token.value||!payout)return false
    if (amount <= 0 || amount > balance.value) return false
    if (token.value && payout) {
      try {
        const response = await fetch('/api/withdraw', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token.value}` }, body: JSON.stringify({ amount, method, qrCodeUrl: payout }) })
        const data = await response.json()
        if (!response.ok) return false
        applyServerUser(data.user)
        withdrawalRecords.value.unshift(data.withdrawal)
        notifications.value.unshift({ id: `N${Date.now()}`, title: '提现申请已提交', content: `${amount.toFixed(2)} 元正在处理，预计 2 小时到账。`, createdAt: '刚刚', read: false })
        return true
      } catch { return false }
    }
    return false
  }

  async function markNotificationsRead() { if(await allowApp('app.notifications',token.value))notifications.value.forEach(item => { item.read = true }) }
  async function clearNotifications() { if(await allowApp('app.notifications',token.value))notifications.value = [] }

  async function registerAccount(name: string, mobile: string, pass: string, referralCode = '') {
    if (!/^1\d{10}$/.test(mobile)) return { ok: false, message: '请输入正确的11位手机号' }
    if (pass.length < 6) return { ok: false, message: '密码至少需要6位' }
    try {
      const response = await fetch('/api/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: name, phone: mobile, password: pass, inviteCode: referralCode.trim().toUpperCase() }) })
      const data = await response.json()
      if (!response.ok) return { ok: false, message: data.error || '注册失败' }
      token.value = data.token; applyServerUser(data.user); uni.removeStorageSync('shortmax:accounts:v1')
      return { ok: true }
    } catch { return { ok: false, message: '网络连接失败，请稍后重试' } }
  }
  async function loginWithCredentials(name: string, pass: string) {
    try {
      const response = await fetch('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ account: name, password: pass }) })
      const data = await response.json()
      if (!response.ok) return { ok: false, message: data.error || '登录失败' }
      token.value = data.token; applyServerUser(data.user); uni.removeStorageSync('shortmax:accounts:v1')
      return { ok: true }
    } catch { return { ok: false, message: '网络连接失败，请稍后重试' } }
  }
  function logout() {
    const oldToken=token.value
    token.value='';access.appPermissions=[]
    if(oldToken)void fetch('/api/access/app-logout',{method:'POST',headers:{Authorization:`Bearer ${oldToken}`}})
  }
  async function updateSettings(value: Partial<typeof settings.value>) { if(!await allowApp('app.settings',token.value))return; settings.value = { ...settings.value, ...value } }

  async function migrateLegacyAccount() {
    if (token.value) { await syncProfile(); return }
    const accounts = (uni.getStorageSync('shortmax:accounts:v1') || []) as AccountRecord[]
    const account = accounts.find(item => item.username === saved.username || item.phone === saved.phone) || (accounts.length === 1 ? accounts[0] : undefined)
    if (!account) return
    const registered = await registerAccount(account.username, account.phone, account.password)
    if (!registered.ok && registered.message?.includes('已注册')) await loginWithCredentials(account.username, account.password)
  }
  setTimeout(() => void migrateLegacyAccount(), 0)

  watch([token, username, phone, nickname, inviteCode, avatar, memberLevel, memberExpire, balance, totalEarnings, watchEarnings, todayEarnings, weekEarnings, monthEarnings, earningsDay, favorites, history, rechargeRecords, withdrawalRecords, notifications, settings], () => {
    uni.setStorageSync(STORAGE_KEY, {
      token: token.value, username: username.value, phone: phone.value, nickname: nickname.value, inviteCode: inviteCode.value, avatar: avatar.value, memberLevel: memberLevel.value,
      memberExpire: memberExpire.value, balance: balance.value, totalEarnings: totalEarnings.value, watchEarnings: watchEarnings.value,
      todayEarnings: todayEarnings.value, weekEarnings: weekEarnings.value, monthEarnings: monthEarnings.value,
      favorites: favorites.value, history: history.value, rechargeRecords: rechargeRecords.value,
      withdrawalRecords: withdrawalRecords.value, notifications: notifications.value, settings: settings.value,
      earningsDay: earningsDay.value
    })
  }, { deep: true })

  return {
    token, username, phone, nickname, inviteCode, avatar, memberLevel, memberExpire, balance, totalEarnings, watchEarnings, todayEarnings, weekEarnings, monthEarnings,
    earningsDay, favorites, history, rechargeRecords, withdrawalRecords, notifications, settings, member, unreadCount, isLoggedIn,
    addEarning, activate, toggleFavorite, addHistory, withdraw, markNotificationsRead, clearNotifications, ensureReferralAnnouncement, registerAccount, loginWithCredentials, syncProfile, logout, updateSettings
  }
})




