<template>
  <view class="page chat-page">
    <AppHeader title="在线客服" />
    <view class="service-state"><i></i><view><b>人工客服</b><small>客服时间：每天 12:00–24:00（北京时间）</small></view></view>
    <scroll-view class="messages" scroll-y :scroll-into-view="lastMessageId" scroll-with-animation>
      <view v-if="welcomeText" class="welcome message agent"><view class="agent-avatar">服</view><view class="bubble"><text>{{ welcomeText }}</text><small>自动回复</small></view></view>
      <view v-for="message in messages" :id="`message-${message.id}`" :key="message.id" class="message" :class="message.role">
        <view v-if="message.role==='agent'" class="agent-avatar">服</view>
        <view class="bubble"><image v-if="chatImage(message.text)" class="chat-image" :src="chatImage(message.text)" mode="widthFix" @click="previewChatImage(message.text)"/><text v-else>{{ message.text }}</text><view class="meta"><small>{{ chatTime(message.createdAt) }}</small><em v-if="message.auto" class="auto-badge">自动回复</em></view></view>
      </view>
      <view v-if="loading && !messages.length" class="loading">正在同步会话...</view>
      <view v-if="loadError" class="load-error" @click="loadMessages">{{ loadError }}，点击重试</view>
      <view class="scroll-space" />
    </scroll-view>
    <view class="chat-dock">
      <text class="quick-label">快捷咨询</text>
      <scroll-view class="quick" scroll-x><view class="quick-row"><button v-for="item in quick" :key="item" @click="send(item)">{{ item }}</button></view></scroll-view>
      <view class="composer"><button class="image-button" :disabled="sending" @click="chooseChatImage"><text>▧</text>图片</button><input v-model="draft" maxlength="1000" confirm-type="send" placeholder="输入您想咨询的问题…" @confirm="send()"/><button class="send-button" :disabled="sending||!draft.trim()" @click="send()">{{ sending?'发送中':'发送' }}</button></view>
    </view>
  </view>
</template>
<script setup lang="ts">
import {chatImage,previewChatImage,chatPreview} from '../../utils/chatImage'
import {chatTime} from '../../utils/chatTime'
import { computed, ref } from 'vue'
import { onHide, onShow, onUnload } from '@dcloudio/uni-app'
import AppHeader from '../../components/AppHeader.vue'
import { useUserStore } from '../../stores/user'
type ChatMessage={id:string;role:'user'|'agent';text:string;createdAt:string;auto?:boolean}
const user=useUserStore(),messages=ref<ChatMessage[]>([]),draft=ref(''),loading=ref(false),sending=ref(false),loadError=ref('')
// 欢迎语由后台「客服自动回复」配置，公开接口只返回文案；读不到就退回内置默认。
const DEFAULT_WELCOME='您好，欢迎联系剧享客服！客服时间：每天 12:00–24:00（北京时间）。请留言描述您的问题，客服会在工作时间内尽快回复您。'
const welcomeText=ref(DEFAULT_WELCOME)
async function loadWelcome(){try{const r=await fetch('/api/config',{cache:'no-store'});if(!r.ok)return;const d=await r.json();welcomeText.value=typeof d.welcomeText==='string'?d.welcomeText:DEFAULT_WELCOME}catch{}}
const quick=['会员与收益问题','短剧无法播放','充值或提现问题','账号登录问题']
const lastMessageId=computed(()=>messages.value.length?`message-${messages.value[messages.value.length-1].id}`:'')
let timer:any
function chooseChatImage(){
 if(sending.value)return
 const input=document.createElement('input');input.type='file';input.accept='image/png,image/jpeg';input.style.display='none';document.body.appendChild(input)
 input.onchange=()=>{const file=input.files?.[0];input.remove();if(file)void uploadImage(file)}
 input.oncancel=()=>input.remove()
 input.click()
}
async function uploadImage(file:File){
 if(!['image/png','image/jpeg'].includes(file.type)||file.size>5*1024*1024){uni.showToast({title:'请选择5MB以内JPG/PNG图片',icon:'none'});return}
 sending.value=true
 try{
 const form=new FormData();form.append('file',file,file.name)
 const r=await fetch('/api/access/chat-image',{method:'POST',headers:{Authorization:'Bearer '+user.token},body:form})
 const d=await r.json();if(!r.ok||!d.url)throw Error(d.error||'上传失败')
 const sent=await fetch('/api/chat/send',{method:'POST',headers:{Authorization:'Bearer '+user.token,'Content-Type':'application/json'},body:JSON.stringify({text:'[图片]'+d.url})})
 if(!sent.ok)throw Error('图片上传成功，但消息发送失败，请重试')
 await loadMessages(true)
 }catch(e:any){uni.showToast({title:e.message||'图片发送失败',icon:'none'})}finally{sending.value=false}
}
async function loadMessages(silent=false){if(!user.isLoggedIn)return;if(!silent)loading.value=true;try{const response=await fetch('/api/chat',{headers:{Authorization:`Bearer ${user.token}`},cache:'no-store'});const data=await response.json();if(!response.ok)throw new Error(data.error||'会话同步失败');messages.value=data.messages||[];loadError.value=''}catch(e:any){if(!silent)loadError.value=e.message||'会话同步失败'}finally{loading.value=false}}
async function send(preset?:string){const text=(preset||draft.value).trim();if(!text||sending.value)return;sending.value=true;try{const response=await fetch('/api/chat/send',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${user.token}`},body:JSON.stringify({text})});const data=await response.json();if(!response.ok)throw new Error(data.error||'发送失败');if(!preset)draft.value='';await loadMessages(true)}catch(e:any){uni.showToast({title:e.message||'发送失败',icon:'none'})}finally{sending.value=false}}
onShow(()=>{if(!user.isLoggedIn){uni.redirectTo({url:'/pages/account/account'});return}void loadWelcome();void loadMessages();clearInterval(timer);timer=setInterval(()=>void loadMessages(true),3000)})
onHide(()=>clearInterval(timer));onUnload(()=>clearInterval(timer))
</script>
<style scoped lang="scss">
.chat-page{height:100vh;height:100dvh;min-height:0!important;padding:0!important;display:flex;flex-direction:column;overflow:hidden;background:radial-gradient(ellipse at top,#202332,#0d1018 50%)}
.chat-page :deep(.header){flex:none;margin:0;height:calc(110rpx + env(safe-area-inset-top));padding-top:env(safe-area-inset-top);border-bottom:1rpx solid #ffffff09}
.service-state{flex:none;margin:14rpx 24rpx 4rpx;padding:20rpx 24rpx;display:flex;align-items:center;gap:18rpx;border:1rpx solid #cfa64635;border-radius:20rpx;background:linear-gradient(120deg,#302a1e,#191d28)}
.service-state i{width:14rpx;height:14rpx;border-radius:50%;background:#e8bf60;box-shadow:0 0 0 8rpx #e8bf6012;flex:none}
.service-state b,.service-state small{display:block}.service-state b{font-size:28rpx;color:#f5e8c9}.service-state small{margin-top:8rpx;color:#b8ad98;font-size:22rpx;line-height:1.5}
.messages{flex:1;height:0;min-height:0;padding:12rpx 24rpx}
.message{display:flex;align-items:flex-start;gap:14rpx;margin:24rpx 0}.message.user{justify-content:flex-end}
.agent-avatar{width:58rpx;height:58rpx;flex:none;display:flex;align-items:center;justify-content:center;border-radius:18rpx;color:#372608;background:linear-gradient(135deg,#f8d781,#d6a544);font-size:25rpx;font-weight:700}
.bubble{max-width:80%;padding:22rpx 24rpx;border-radius:6rpx 22rpx 22rpx;background:#222735;border:1rpx solid #ffffff0c;color:#e9edf5}.bubble text,.bubble small{display:block}.bubble text{font-size:27rpx;line-height:1.7;word-break:break-word}.bubble small{margin-top:12rpx;color:#919aaf;font-size:20rpx}.user .bubble{background:linear-gradient(120deg,#f0cf79,#ddb656);border:0;border-radius:22rpx 6rpx 22rpx 22rpx;color:#322408}.user .bubble small{color:#80652b;text-align:right}
.meta{display:flex;align-items:center;gap:12rpx;margin-top:12rpx}.meta small{margin-top:0}
.auto-badge{font-style:normal;font-size:18rpx;line-height:1;padding:5rpx 10rpx;border-radius:6rpx;background:#ffffff1a;color:#c3cbdc}
.chat-image{width:220px;max-width:100%;border-radius:12rpx}.loading,.load-error{text-align:center;color:#a9b2c4;padding:24rpx;font-size:24rpx}.load-error{color:#efbc69}.scroll-space{height:16rpx}
.chat-dock{flex:none;padding:18rpx 22rpx calc(24rpx + env(safe-area-inset-bottom));background:#171c27;border-top:1rpx solid #ffffff12;border-radius:26rpx 26rpx 0 0;box-shadow:0 -10rpx 35rpx #0002}
.quick-label{display:block;color:#909bb1;font-size:21rpx;margin:0 4rpx 12rpx}
.quick{height:64rpx;width:100%;white-space:nowrap}.quick-row{display:flex;flex-wrap:nowrap;gap:12rpx;width:max-content}
.quick button{flex:none;display:flex;align-items:center;justify-content:center;height:52rpx;padding:0 20rpx;border:1rpx solid #ffffff12;border-radius:26rpx;background:#242b3a;color:#c7cfde;font-size:23rpx;line-height:1.3;white-space:nowrap}
.composer{display:flex;align-items:center;gap:12rpx;margin-top:14rpx}.composer input{flex:1;min-width:0;height:84rpx;padding:0 20rpx;border:1rpx solid #ffffff12;border-radius:18rpx;background:#252c3a;color:#fff;font-size:26rpx}
.composer button{flex:none;height:84rpx;display:flex;align-items:center;justify-content:center;border-radius:18rpx;font-size:26rpx;line-height:1.2}.image-button{width:76rpx;flex-direction:column;gap:4rpx;background:#293141;color:#dce3f0;font-size:20rpx!important}.image-button text{font-size:32rpx;line-height:1}.send-button{width:108rpx;background:#eac365;color:#35270b;font-weight:700}.composer button[disabled]{opacity:.45}
</style>




