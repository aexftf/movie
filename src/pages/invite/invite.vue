<template>
  <view class="page invite">
    <AppHeader title="邀请好友" />
    <view class="hero">
      <text>邀请好友一起刷剧</text>
      <b>建立我的直属团队</b>
      <strong>{{ referralEligible ? '好友开通会员，每天都给你返补贴' : '体验版会员暂不参与邀请收益' }}</strong>
      <view class="code"><view><text>我的邀请码</text><b>{{ code || '生成中...' }}</b></view><button :disabled="!code" @click="copy">复制</button></view>
    </view>
    <view v-if="!referralEligible" class="no-rebate"><b>体验版会员不参与邀请收益</b><text>你名下好友开通会员后不会产生每日补贴。升级为黄金、钻石或荣耀会员后，从升级次日起恢复发放。</text></view>
    <view class="stats">
      <view><b>{{ directCount }}</b><text>直属下级</text></view>
      <view><b>{{ memberCount }}</b><text>付费会员</text></view>
      <view><b>¥{{ dailyIncome }}</b><text>每天可领</text></view>
      <view><b>¥{{ referralEarnings }}</b><text>累计已到账</text></view>
    </view>
    <view class="team">
      <view class="section-head"><view><b>一级直属团队</b><text>{{ referralEligible ? '好友在会员有效期内，每天按档位给你返补贴：黄金 20 元 · 钻石 40 元 · 荣耀 100 元 · 至尊 300 元 · 无双 600 元' : '体验版会员不参与邀请收益，升级正式会员后自动恢复' }}</text></view><small>{{ directCount }} / {{ maxDirect }}</small></view>
      <view v-if="loading" class="empty">正在同步团队数据...</view>
      <view v-else-if="!downlines.length" class="empty"><view>◎</view><b>暂时没有直属下级</b><text>分享邀请码给好友，好友注册后会显示在这里</text></view>
      <view v-for="item in downlines" :key="item.id" class="member-row">
        <view class="avatar">{{ item.nickname.slice(0,1) }}</view>
        <view class="member-info"><b>{{ item.nickname }}</b><text>{{ maskPhone(item.phone) }} · {{ item.createdAt }}</text></view>
        <view class="member-state"><small :class="item.memberLevel">{{ memberName(item.memberLevel) }}</small><em :class="{paid:item.dailyReward>0&&referralEligible}">{{ item.dailyReward>0 ? (referralEligible ? `每天 +¥${item.dailyReward}` : '不参与收益') : '未开通会员' }}</em></view>
      </view>
    </view>
    <view class="steps"><b>邀请步骤</b><view><i>1</i><text>复制邀请码</text><i>2</i><text>好友注册填写</text><i>3</i><text>好友升级会员</text><i>4</i><text>每天自动到账</text></view></view>
    <view class="rules"><b>活动规则</b><text>好友注册时填写你的邀请码并升级为付费会员后，只要其会员在有效期内，每天按档位给你发放补贴：黄金会员 20 元/天、钻石会员 40 元/天、荣耀会员 100 元/天、至尊会员 300 元/天、无双会员 600 元/天，多位好友的补贴可叠加，自动到账。好友降级、退款或会员到期后，补贴从次日起停发，已发放的部分不追回。体验版会员不参与邀请收益，升级为黄金、钻石、荣耀或至尊会员后次日起恢复。邀请码绑定后不可更改，每个账号最多拥有 100 位直属下级。</text></view>
    <view class="bottom safe-bottom"><GoldButton text="分享给好友" @click="share" /></view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import AppHeader from '../../components/AppHeader.vue'
import GoldButton from '../../components/GoldButton.vue'
import { useUserStore } from '../../stores/user'

type Downline = { id:string; nickname:string; phone:string; memberLevel:'none'|'gold'|'diamond'|'honor'|'supreme'|'wushuang'|'experience'; createdAt:string; memberExpire:string; dailyReward:number }
const user = useUserStore()
const code = ref('')
const directCount = ref(0)
const memberCount = ref(0)
const remaining = ref(10)
// 直属下级上限（服务端 /api/referrals 返回 maxDirect）。不写死，改服务端常量即可。
const maxDirect = ref(100)
const referralEarnings = ref(0)
// 每天可领的邀请补贴总额（服务端 /api/referrals 返回 dailyIncome）
const dailyIncome = ref(0)
// 体验版会员不参与邀请收益（服务端 /api/referrals 返回 referralEligible）
const referralEligible = ref(true)
const downlines = ref<Downline[]>([])
const loading = ref(false)

function memberName(level:string){return level==='wushuang'?'无双会员':level==='supreme'?'至尊会员':level==='honor'?'荣耀会员':level==='experience'?'体验版会员':level==='diamond'?'钻石会员':level==='gold'?'黄金会员':'普通会员'}
function maskPhone(phone:string){return phone?.replace(/^(\d{3})\d{4}(\d{4})$/,'$1****$2')||'未填写手机号'}
async function load(){
  if(!user.isLoggedIn){uni.redirectTo({url:'/pages/account/account'});return}
  loading.value=true
  try{
    const response=await fetch('/api/referrals',{headers:{Authorization:`Bearer ${user.token}`},cache:'no-store'})
    const data=await response.json()
    if(!response.ok)throw new Error(data.error||'团队数据读取失败')
    code.value=data.inviteCode||user.inviteCode
    directCount.value=Number(data.directCount||0)
    memberCount.value=Number(data.memberCount||0)
    remaining.value=Number(data.remaining??10)
    maxDirect.value=Number(data.maxDirect??100)
    referralEarnings.value=Number(data.referralEarnings||0)
    dailyIncome.value=Number(data.dailyIncome||0)
    referralEligible.value=data.referralEligible!==false
    downlines.value=data.users||[]
    user.ensureReferralAnnouncement()
    await user.syncProfile()
  }catch(e:any){uni.showToast({title:e.message||'团队数据读取失败',icon:'none'})}
  finally{loading.value=false}
}
function copy(){uni.setClipboardData({data:code.value,success:()=>uni.showToast({title:'邀请码已复制',icon:'success'})})}
function share(){
  // 优先取当前站点的 origin，这样以后再换域名不必改前端代码；
  // 非浏览器环境（如小程序）没有 location，回退到写死的生产域名。
  // 2026-09-29: 生产域名已从 38.rqez.cn 换为 dx70.axeb.cn
  //（旧域名 DNS 被改指到 43.136.45.225，非本机）。
  const fallback='https://dx70.axeb.cn'
  const origin=(typeof location!=='undefined'&&location.origin&&/^https?:/.test(location.origin))?location.origin:fallback
  const text=`加入剧享 ShortMax：打开 ${origin}/app 下载 App，注册时填写邀请码 ${code.value}`
  uni.setClipboardData({data:text,success:()=>uni.showToast({title:'邀请内容已复制',icon:'success'})})
}
onShow(load)
</script>

<style scoped lang="scss">
.invite{padding:0 26rpx 150rpx}.invite :deep(.header){margin:0 -26rpx}.hero{min-height:330rpx;border-radius:16rpx;padding:38rpx 32rpx;text-align:center;background:radial-gradient(circle at 50% 25%,rgba(239,183,47,.25),transparent 48%),linear-gradient(145deg,#211906,#111114);border:1rpx solid #6c511d}.hero>text,.hero>b,.hero>strong{display:block}.hero>text{color:#d4a936;font-size:23rpx}.hero>b{font-size:34rpx;margin:18rpx 0 9rpx}.hero>strong{font-size:26rpx;line-height:1.45;color:#f3c74c}.code{min-height:88rpx;margin-top:32rpx;padding:10rpx 14rpx 10rpx 24rpx;display:flex;align-items:center;gap:12rpx;background:#111114;border:1rpx dashed #9d771d;border-radius:10rpx}.code>view{flex:1;text-align:left}.code text,.code b{display:block}.code text{color:#888;font-size:18rpx}.code b{margin-top:4rpx;color:#f0c246;font-size:30rpx;letter-spacing:2rpx}.code button{height:54rpx;padding:0 24rpx;border-radius:27rpx;background:#e8b83d;color:#261900;font-size:19rpx}.stats{display:flex;margin:22rpx 0;background:#151518;border-radius:12rpx}.stats view{flex:1;text-align:center;padding:26rpx 4rpx;border-right:1rpx solid #28282c}.stats view:last-child{border:0}.stats b,.stats text{display:block}.stats b{color:#e7b73a;font-size:27rpx}.stats text{color:#85858c;font-size:19rpx;margin-top:7rpx}.no-rebate{margin-top:20rpx;padding:22rpx 24rpx;border-radius:12rpx;background:#241d09;border:1rpx solid #7a5c17}.no-rebate b,.no-rebate text{display:block}.no-rebate b{color:#f0c246;font-size:22rpx}.no-rebate text{margin-top:10rpx;color:#b8a066;font-size:19rpx;line-height:1.65}.team,.steps,.rules{background:#151518;border-radius:12rpx;padding:25rpx;margin-top:20rpx}.section-head{display:flex;align-items:center;justify-content:space-between;gap:18rpx;padding-bottom:18rpx;border-bottom:1rpx solid #29292d}.section-head b,.section-head text{display:block}.section-head b,.steps>b,.rules>b{font-size:26rpx}.section-head text{margin-top:6rpx;color:#777;font-size:18rpx}.section-head small{color:#ddb13b;font-size:21rpx}.member-row{display:flex;align-items:center;gap:15rpx;padding:20rpx 0;border-bottom:1rpx solid #29292d}.member-row:last-child{border:0}.avatar{width:58rpx;height:58rpx;display:flex;align-items:center;justify-content:center;flex:none;border-radius:50%;color:#2b1d00;background:#d9aa35;font-size:22rpx;font-weight:700}.member-info{flex:1;min-width:0}.member-info b,.member-info text{display:block}.member-info b{font-size:22rpx}.member-info text{margin-top:6rpx;color:#777;font-size:17rpx}.member-state{flex:none;text-align:right}.member-state small,.member-state em{display:block}.member-state small{padding:6rpx 10rpx;border-radius:7rpx;color:#8b8b91;background:#29292e;font-size:17rpx}.member-state small.gold{color:#e5b83e;background:#302812}.member-state small.diamond{color:#abb5ff;background:#20243d}.member-state small.wushuang{color:#ff7ab5;background:#3a1030}.member-state em{margin-top:7rpx;color:#777;font-size:16rpx;font-style:normal}.member-state em.paid{color:#39c876}.empty{padding:38rpx 12rpx;text-align:center;color:#777;font-size:19rpx}.empty view{font-size:48rpx;color:#b98b25}.empty b,.empty text{display:block}.empty b{margin-top:10rpx;color:#aaa;font-size:22rpx}.empty text{margin-top:7rpx;font-size:18rpx}.steps>view{display:grid;grid-template-columns:38rpx 1fr 38rpx 1fr;gap:14rpx;align-items:center;margin-top:28rpx}.steps i{width:38rpx;height:38rpx;border-radius:50%;background:#e5b537;color:#291b00;font-style:normal;text-align:center;line-height:38rpx}.steps text{font-size:18rpx;color:#aaa}.rules text{display:block;color:#85858b;font-size:20rpx;line-height:1.7;margin-top:18rpx}.bottom{position:fixed;z-index:3;left:26rpx;right:26rpx;bottom:0;padding:20rpx 0;background:#09090c}
</style>
