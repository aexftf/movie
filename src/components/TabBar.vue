<template><view class="tab safe-bottom"><view v-for="item in items" :key="item.name" class="tab-item" :class="{active:active===item.name}" @click="go(item)"><AppIcon :name="item.icon" :size="38"/><text>{{ item.name }}</text></view></view></template>
<script setup lang="ts">
import AppIcon from './AppIcon.vue'
const props=defineProps<{active:string}>(); const items=[{name:'首页',icon:'home',url:'/pages/index/index'},{name:'剧场',icon:'theater',url:'/pages/theater/theater'},{name:'收益',icon:'chart',url:'/pages/earnings/earnings'},{name:'我的',icon:'user',url:'/pages/profile/profile'}] as const
function go(item:typeof items[0]){if(item.name===props.active)return;uni.redirectTo({url:item.url})}
</script>
<style scoped lang="scss">
.tab{position:fixed;z-index:30;bottom:0;left:0;right:0;height:112rpx;display:flex;background:rgba(14,14,17,.97);border-top:1rpx solid rgba(255,255,255,.08);backdrop-filter:blur(18px)}.tab-item{flex:1;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:7rpx;color:#888;font-size:24rpx}.active{color:#e9b82f}.tab-item:active{opacity:.72}
</style>
