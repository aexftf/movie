<template>
  <view class="page">
    <AppHeader title="确认充值"/>
    <view class="summary"><b>{{config.name}}</b><strong>¥{{config.price}} 元</strong><text>每日收益上限 {{config.dailyCap}} 元</text><small>人民币直接结算，无需汇率换算</small></view>
    <template v-if="!order">
      <text class="heading">支付方式</text>
      <view class="methods"><PayMethodItem v-for="m in methods" :key="m.id" :name="m.name" :kind="m.kind" :active="method===m.id" @select="method=m.id"/></view>
      <template v-if="method==='usdt'">
        <view class="usdt-panel">
          <text class="usdt-head">USDT 充值 · TRC20 网络</text>
          <image class="usdt-qr" :src="USDT_QR" mode="widthFix"/>
          <text class="usdt-label">钱包地址</text>
          <view class="usdt-addr"><text class="usdt-text">{{USDT_ADDRESS}}</text><button class="usdt-copy" @click="copyUsdt">复制</button></view>
        </view>
        <view class="payment-notice warn">转账时务必选择 <b>TRC20</b> 网络（TRON），转错链资产无法找回。转账完成后请把交易哈希发给客服，核对到账后为你开通会员。</view>
        <GoldButton text="联系客服" @click="contact"/>
      </template>
      <template v-else>
        <view class="payment-notice">{{ready ? '请在支付平台完成付款，实际到账并核验成功后才会开通会员。' : '支付通道尚未开通，请联系客服。未付款不会开通会员。'}}</view>
        <GoldButton v-if="ready" text="创建支付订单" :loading="loading" :disabled="loading || !method" @click="createOrder"/>
        <GoldButton v-else text="联系客服" @click="contact"/>
      </template>
    </template>
    <view v-else class="order-panel">
      <b>{{statusText}}</b><text>订单号：{{order.id}}</text><text>应付金额：¥{{(order.amount / 100).toFixed(2)}} 元</text>
      <view class="payment-notice" :class="{warn:noticeTone==='warn'}">{{noticeText}}</view>
      <GoldButton v-if="order.payUrl && order.status==='PROCESSING'" :text="expired ? '收银台已过期，重新创建' : '打开收银台'" @click="expired ? clearOrder() : openCashier()"/>
      <button v-if="canQuery" class="secondary" :disabled="loading" @click="checkOrder">{{loading ? '正在查询…' : '查询支付结果'}}</button>
      <button v-if="terminal" class="secondary" @click="clearOrder">{{ retryLabel }}</button>
      <button class="secondary" @click="contact">联系客服</button>
    </view>
    <text v-if="error" class="error">{{error}}</text>
  </view>
</template>

<script setup lang="ts">
import {computed,ref} from 'vue'
import {onLoad,onShow,onHide,onUnload} from '@dcloudio/uni-app'
import AppHeader from '../../components/AppHeader.vue'
import PayMethodItem from '../../components/PayMethodItem.vue'
import GoldButton from '../../components/GoldButton.vue'
import {EFFECTIVE_MEMBER_CONFIG as MEMBER_CONFIG,type MemberLevel} from '../../utils/constants'
import {useUserStore} from '../../stores/user'
import {ensureLogin} from '../../utils/auth'

type PaymentOrder = {id:string; level:MemberLevel; amount:number; method:string; status:string; payUrl?:string; createdAt?:number}
const user=useUserStore(), level=ref<MemberLevel>('gold'), method=ref(''), loading=ref(false), ready=ref(false), error=ref('')
const order=ref<PaymentOrder|null>(null), orderId=ref(''), enabledMethods=ref<string[]>([])
const methodLabels=ref<Record<string,string>>({})
const config=computed(()=>MEMBER_CONFIG[level.value])
// ★ U 充值：地址与二维码写死在代码里，不走支付网关
//   （网关通道白名单只认 wechat/alipay/bank，混进去必然下单失败）。
const USDT_ADDRESS='TNPA5p57ocXN8uBzqcZH5mZoULbR639c8V'
const USDT_QR='/static/images/usdt-qr.png'
const choices=[{id:'wechat',name:'微信支付',kind:'wechat'},{id:'alipay',name:'支付宝',kind:'alipay'},{id:'bank',name:'银行卡支付',kind:'bank'}]
const gatewayMethods=computed(()=>choices.filter(m=>enabledMethods.value.includes(m.id)).map(m=>({...m,name:methodLabels.value[m.id]||m.name})))
// U 充值永远排在最后，且不受网关开关影响（网关关了它也能用）。
const methods=computed(()=>[...gatewayMethods.value,{id:'usdt',name:'U 充值（USDT）',kind:'usdt'}])
const terminal=computed(()=>!!order.value && ['SUCCESS','FAIL','TIMEOUT','CLOSE','EXCEPTION','TEST'].includes(order.value.status))
const statusText=computed(()=>({SUCCESS:'支付成功',PROCESSING:'等待付款',CREATING:'正在创建订单',UNKNOWN:'订单待确认',FAIL:'支付失败',TIMEOUT:'订单已超时',CLOSE:'订单已关闭',EXCEPTION:'订单异常',TEST:'测试订单，不开通会员'}[order.value?.status||''] || '订单待确认'))
// 只有还能被网关改判的状态才值得轮询；EXCEPTION/TEST 等终态再查也不会有结果。
const canQuery=computed(()=>!!order.value && ['PROCESSING','CREATING','UNKNOWN'].includes(order.value.status))
const retryLabel=computed(()=>order.value?.status==='SUCCESS' ? '返回充值' : '重新选择支付方式')
// 把网关侧的失败翻译成「用户能做什么」，而不是抛一个「订单异常」让人干瞪眼。
const noticeText=computed(()=>{
  if(!order.value)return ''
  switch(order.value.status){
    case 'SUCCESS': return '付款已核验，会员信息已同步。'
    case 'EXCEPTION': return '支付平台当前暂时无法受理这笔订单（多因通道金额临时不可用）。你可以重新选择支付方式再试，或联系客服协助。'
    case 'TEST': return '这是测试订单，不会开通会员，也不会产生真实扣款。'
    case 'FAIL': return '支付未成功。若已扣款请保留凭证并联系客服核对。'
    case 'TIMEOUT': return '订单已超时（收银台有效期 10 分钟）。请重新选择支付方式创建新订单。'
    case 'CLOSE': return '订单已关闭。请重新选择支付方式创建新订单。'
    default: return '付款后请返回此页面查询。付款成功前不会开通会员。'
  }
})
const noticeTone=computed(()=>order.value && ['EXCEPTION','FAIL','TIMEOUT','CLOSE'].includes(order.value.status) ? 'warn' : '')
const storageKey=computed(()=>`shortmax:payment:${user.username}`)
let timer:ReturnType<typeof setInterval>|undefined

async function request(path:string, body?:unknown){
  const response=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json',Authorization:`Bearer ${user.token}`},body:body?JSON.stringify(body):undefined,cache:'no-store'})
  const data=await response.json()
  if(!response.ok)throw new Error(data.error||'支付服务暂不可用')
  return data
}
function remember(value:PaymentOrder){order.value=value;orderId.value=value.id;level.value=value.level;uni.setStorageSync(storageKey.value,value.id)}
async function createOrder(){
  if(loading.value||!(await ensureLogin()))return
  loading.value=true;error.value=''
  try{const data=await request('/api/payments/orders',{level:level.value,method:method.value});remember(data.order);if(data.order.status==='SUCCESS')await user.syncProfile()}
  catch(e){error.value=e instanceof Error?e.message:'网络异常，请稍后重试'}
  finally{loading.value=false}
}
// The provider's cashier link lives for 10 minutes. Opening an expired link
// drops the user onto the provider's plain error page ("订单已过期") with no way
// back, so block it here and re-create the order instead.
const CASHIER_TTL=10*60*1000
const expired=computed(()=>!!order.value && Date.now()-order.value.createdAt*1000>CASHIER_TTL)
// 收银台必须跳出 App 的 WebView：在壳里整页跳转会把 App 覆盖掉，页面上又没有返回入口，
// 用户只能靠系统返回键，很容易以为 App 卡死。优先开新窗口/系统浏览器，失败再退回原地跳转。
function isEmbeddedShell(){
  if(typeof window==='undefined')return false
  // uni-app 的 Html5Plus（App 端）；或安卓 WebView 常见特征
  const ua=navigator.userAgent||''
  return typeof (window as any).plus!=='undefined'
    || /Html5Plus|\bwv\b\)|; wv\)/i.test(ua)
    || /ShortMax/i.test(ua)
}
function openCashier(){
  if(expired.value){error.value='该订单的收银台有效期（10 分钟）已过，请点“重新选择支付方式”重新创建订单';return}
  const url=order.value?.payUrl
  if(!url || !/^https?:\/\//i.test(url))return
  if(typeof window==='undefined')return
  // 1) 新窗口：留在本页，付款后关掉即可回到 App（最理想）
  try{ const w=window.open(url,'_blank'); if(w){ error.value=''; return } }catch{}
  // 2) 在 WebView 壳里：用锚点 + target 再试一次（部分壳会交给系统浏览器）
  if(isEmbeddedShell()){
    try{ const a=document.createElement('a'); a.href=url; a.target='_blank'; a.rel='noopener'
         document.body.appendChild(a); a.click(); a.remove()
         error.value='已在外部浏览器打开收银台，付款完成后返回本 App 点击“查询支付结果”即可。'
         return }catch{}
  }
  // 3) 兜底：原地跳转。此时务必提示用户如何回来。
  error.value='即将打开收银台；付款后请按手机「返回键」回到本页，再点“查询支付结果”。'
  window.location.assign(url)
}
async function checkOrder(){
  if(loading.value||!orderId.value||!user.token)return
  loading.value=true;error.value=''
  try{const data=await request('/api/payments/order?id='+encodeURIComponent(orderId.value));remember(data.order);if(data.order.status==='SUCCESS')await user.syncProfile()}
  catch(e){error.value=e instanceof Error?e.message:'查询失败，请稍后重试'}
  finally{loading.value=false}
}
function clearOrder(){order.value=null;orderId.value='';error.value='';uni.removeStorageSync(storageKey.value)}
function contact(){uni.navigateTo({url:'/pages/chat/chat'})}
function copyUsdt(){uni.setClipboardData({data:USDT_ADDRESS,success:()=>uni.showToast({title:'钱包地址已复制',icon:'none'})})}
function stopPolling(){if(timer)clearInterval(timer);timer=undefined}
onLoad(async q=>{
  if(q?.level && q.level in MEMBER_CONFIG)level.value=q.level as MemberLevel
  orderId.value=String(q?.order||uni.getStorageSync(storageKey.value)||'')
  try{const data=await request('/api/payments/config');enabledMethods.value=data.methods||[];methodLabels.value=data.methodLabels||{};ready.value=data.enabled&&gatewayMethods.value.length>0;method.value=methods.value[0]?.id||''}
  catch{error.value='支付服务连接失败，请稍后重试'}
  if(orderId.value)await checkOrder()
})
onShow(()=>{stopPolling();if(orderId.value)checkOrder();timer=setInterval(()=>{if(orderId.value&&canQuery.value)checkOrder()},12000)})
onHide(stopPolling)
onUnload(stopPolling)
</script>

<style scoped>
.page{padding:28rpx;color:#fff}.summary{margin:25rpx 0;padding:35rpx;background:#19151d;border-radius:16rpx}.summary b,.summary strong,.summary text,.summary small{display:block}.summary strong{font-size:52rpx;color:#eabe43;margin:14rpx 0}.summary text{color:#aaa}.summary small{margin-top:12rpx;color:#62c98d;font-size:20rpx}.heading{display:block;margin:25rpx 0;color:#aaa}.methods{display:grid;gap:16rpx}.payment-notice{margin:24rpx 0;padding:18rpx;border-radius:10rpx;color:#d9aa45;background:#28200f;border:1rpx solid #66511f;font-size:20rpx;line-height:1.6}.payment-notice.warn{color:#f0b46a;background:#2e1d0c;border-color:#7d5520}.order-panel{padding:24rpx;background:#17171b;border-radius:16rpx}.order-panel>b{display:block;color:#eabe43;font-size:30rpx}.order-panel>text{display:block;color:#aaa;font-size:22rpx;overflow-wrap:anywhere;margin-top:18rpx}.secondary{margin-top:20rpx;background:#29292f;color:#ddd;font-size:25rpx;border-radius:40rpx}.error{display:block;color:#f49087;font-size:24rpx;line-height:1.6;margin-top:24rpx}
.usdt-panel{margin-top:24rpx;padding:32rpx 24rpx;background:#fff;border-radius:16rpx;display:flex;flex-direction:column;align-items:center}
.usdt-head{color:#1a1a1a;font-size:27rpx;font-weight:700}
.usdt-qr{width:440rpx;height:440rpx;margin:24rpx 0}
.usdt-label{color:#8a8a90;font-size:22rpx}
.usdt-addr{margin-top:14rpx;width:100%;display:flex;align-items:center;gap:16rpx;background:#f4f4f6;border-radius:10rpx;padding:16rpx}
.usdt-text{flex:1;color:#222;font-size:23rpx;line-height:1.5;overflow-wrap:anywhere}
.usdt-copy{margin:0;padding:0 24rpx;height:58rpx;line-height:58rpx;background:#f0bb33;color:#2d2100;font-size:23rpx;border-radius:29rpx}
</style>
