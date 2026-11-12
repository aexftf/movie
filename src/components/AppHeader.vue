<template><view class="header safe-top"><view class="back" @click="goBack">‹</view><text class="title">{{ title }}</text><view class="right"><slot /></view></view></template>
<script setup lang="ts">
withDefaults(defineProps<{ title: string; back?: boolean }>(), { back: true })
const goBack = () => {
  const pages = getCurrentPages()
  if (pages.length > 1) uni.navigateBack()
  else uni.reLaunch({ url: '/pages/index/index' })
}
</script>
<style scoped lang="scss">
.header{height:112rpx;display:grid;grid-template-columns:80rpx 1fr 80rpx;align-items:center;padding-left:20rpx;padding-right:20rpx;position:relative;z-index:5}.back{font-size:58rpx;font-weight:200;color:#fff;line-height:1}.title{text-align:center;font-size:32rpx;font-weight:700}.right{display:flex;justify-content:flex-end}
</style>
