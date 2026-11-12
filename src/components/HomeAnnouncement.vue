<template>
  <view v-if="enabled && message" class="announcement" role="status" :aria-label="'公告：'+message">
    <text class="speaker" aria-hidden="true">📢</text>
    <text class="label">公告</text>
    <view class="window"><view :key="message" class="track" :style="{animationDuration:Math.max(14,message.length*.45)+'s'}"><text>{{message}}</text><text aria-hidden="true">{{message}}</text></view></view>
  </view>
</template>
<script setup lang="ts">
import {ref,onMounted,onUnmounted} from 'vue'
const message=ref(''),enabled=ref(false)
let timer:ReturnType<typeof setInterval>
async function load(){try{const r=await fetch('/api/config',{cache:'no-store'});if(!r.ok)return;const d=await r.json();message.value=(d.announcements??['恭喜 ID65*** 充值荣耀会员']).join('　 ·　 ');enabled.value=d.announcementsEnabled!==false}catch{}}
onMounted(()=>{void load();timer=setInterval(load,30000)})
onUnmounted(()=>clearInterval(timer))
</script>
<style scoped>
.announcement{height:64rpx;margin:4rpx 0 12rpx;padding:0 18rpx;display:flex;align-items:center;gap:12rpx;border:1rpx solid rgba(229,183,59,.25);border-radius:12rpx;background:linear-gradient(100deg,#302510,#191710);color:#f0c968;box-sizing:border-box}.speaker{font-size:28rpx;flex:none}.label{font-size:22rpx;font-weight:700;flex:none;padding-right:12rpx;border-right:1rpx solid #66512a}.window{flex:1;min-width:0;overflow:hidden}.track{display:flex;width:max-content;animation:announcement-scroll 14s linear infinite}.track text{display:block;flex:none;white-space:nowrap;font-size:23rpx;padding-right:90rpx}.announcement:active .track{animation-play-state:paused}@keyframes announcement-scroll{from{transform:translateX(0)}to{transform:translateX(-50%)}}@media(prefers-reduced-motion:reduce){.track{animation:none}}
</style>
