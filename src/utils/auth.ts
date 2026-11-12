import { useUserStore } from '../stores/user'

export function ensureLogin(): Promise<boolean> {
  const user = useUserStore()
  if (user.isLoggedIn) return Promise.resolve(true)
  return new Promise(resolve => {
    uni.showModal({
      title: '需要登录',
      content: '登录后可继续使用会员、收益和账户功能。',
      confirmText: '去登录',
      success(result) {
        if (result.confirm) {
          uni.navigateTo({ url: '/pages/account/account' })
          resolve(false)
        } else resolve(false)
      },
      fail: () => resolve(false)
    })
  })
}
