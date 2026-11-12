export type MemberLevel = 'none' | 'silver' | 'gold' | 'diamond' | 'experience' | 'honor' | 'supreme' | 'wushuang'

// 会员卡上「拉满 3 人奖励」那一行。★ 只是展示文案：服务端没有自动发奖逻辑，
// 实际仍由人工处理。改这一处，黄金/钻石/荣耀三张卡同时生效。
// 注意：卡片可用宽度只有 103px（375px 屏）且 nowrap，这行文字要短，超了会被顶出卡片。
const PULL3_BENEFIT = '3 人送 1 个月会员'

// 黄金 / 钻石 / 荣耀三档的会员期限（体验版是 3 天，写在 experience 里）。
// ★ 同样只是展示文案，服务端不按这个算到期。
const MEMBER_TERM_2M = '会员有效期 2 个月'

export const MEMBER_CONFIG = {
  none: { name: '普通会员', multiplier: 1, price: 0, dailyCap: 0.5, totalCap: 0.5, color: '#74747b', benefits: ['账号累计最多收益 0.5 元', '可观看非 VIP 短剧'] },
  // 付费会员只限制每日观看收益，不设累计观看收益上限。
  silver: { name: '黄金会员', multiplier: 1, price: 3000, dailyCap: 100, totalCap: null, color: '#c8c9cc', benefits: [MEMBER_TERM_2M, '每日收益上限 100 元', '会员专属短剧', '优先客服', PULL3_BENEFIT] },
  gold: { name: '黄金会员', multiplier: 1, price: 3000, dailyCap: 100, totalCap: null, color: '#e5b73b', benefits: [MEMBER_TERM_2M, '每日收益上限 100 元', '会员专属短剧', '优先客服', PULL3_BENEFIT] },
  diamond: { name: '钻石会员', multiplier: 1, price: 6000, dailyCap: 200, totalCap: null, color: '#a456d7', benefits: [MEMBER_TERM_2M, '每日收益上限 200 元', '钻石专属短剧', '1 对 1 专属客服', '优先提现', PULL3_BENEFIT] },
  experience: { name: '体验版会员', multiplier: 1, price: 300, dailyCap: 15, totalCap: null, color: '#4eb6c9', benefits: ['会员有效期 3 天', '充值 300 元', '每日返 15 元', '会员专属短剧'] },
  // ★ 原来那一行「每10秒收益5元，约17分钟达上限」太长，在 375px 宽的手机上会被 nowrap
  //   顶出卡片（实测 w=148 > 可用 103px）。拆成两行，信息一字不少。
  honor: { name: '荣耀会员', multiplier: 5, price: 15000, dailyCap: 500, totalCap: null, color: '#f08b3e', benefits: [MEMBER_TERM_2M, '充值 15000 元', '每日收益上限 500 元', '每 10 秒收益 5 元', '约 17 分钟达上限', '优先客服与提现', PULL3_BENEFIT] },
  // ★ 2026-10-15 新增最高档「至尊会员」¥45000。上一级拉到一个至尊会员 → 每天多 ¥300 收益
  //   （见服务端 DAILY_REFERRAL_REWARDS['supreme']）。
  //   dailyCap 1500 / multiplier 15 是按荣耀档（15000→500→5x）等比推的，用户未指定，
  //   要改只需动这一行。benefits 行数与荣耀一致（7 行），卡片高度不用再调。
  supreme: { name: '至尊会员', multiplier: 15, price: 45000, dailyCap: 1500, totalCap: null, color: '#d9364a', benefits: [MEMBER_TERM_2M, '充值 45000 元', '每日收益上限 1500 元', '每 10 秒收益 15 元', '约 17 分钟达上限', '优先客服与提现', PULL3_BENEFIT] },
  // ★ 2026-10-16 新增最高档「无双会员」¥90000（用户指定价格）。上一级拉到一个无双会员 →
  //   每天多 ¥600 收益（见服务端 DAILY_REFERRAL_REWARDS['wushuang']）。
  //   dailyCap 3000 / multiplier 30 是至尊档（45000→1500→15x）等比推的，用户未指定，
  //   要改只需动这一行。benefits 行数与至尊一致（7 行），卡片高度不用再调。
  wushuang: { name: '无双会员', multiplier: 30, price: 90000, dailyCap: 3000, totalCap: null, color: '#e0117a', benefits: [MEMBER_TERM_2M, '充值 90000 元', '每日收益上限 3000 元', '每 10 秒收益 30 元', '约 17 分钟达上限', '优先客服与提现', PULL3_BENEFIT] }
} as const

// 本地联调覆盖：测试通道 P0000 的金额范围是 ¥1.00 ~ ¥2000.00，生产档位最低 ¥300。
// 设 VITE_TEST_EXPERIENCE_YUAN=1 可把「体验版会员」的展示价临时压到 ¥1，
// 与本地服务的 SHORTMAX_TEST_PRICE_FEN=100 对应。不设时保持生产价 ¥300。
const _testExperienceYuan = Number(import.meta.env?.VITE_TEST_EXPERIENCE_YUAN)
export const EFFECTIVE_MEMBER_CONFIG =
  Number.isFinite(_testExperienceYuan) && _testExperienceYuan > 0
    ? { ...MEMBER_CONFIG, experience: { ...MEMBER_CONFIG.experience, price: _testExperienceYuan } }
    : MEMBER_CONFIG

// 只展示当前真实短剧中实际存在的题材，避免出现空分类或与内容不匹配。
export const CATEGORIES = ['热门', '都市', '古装', '甜宠', '重生', '情感', '奇幻']
