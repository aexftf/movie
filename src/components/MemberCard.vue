<template>
  <view class="member-card" :class="[{selected,recommended},level]" :style="{'--theme':config.color}" @click="$emit('select',level)">
    <text v-if="recommended" class="recommend">推荐</text><text class="gem">{{ level==='diamond'?'◆':'◇' }}</text>
    <text class="member-name">{{ config.name }}</text><view class="price"><text>¥{{ price }}</text><small> 元</small></view>
    <view class="benefits"><text v-for="item in benefits" :key="item">◆ {{ item }}</text></view>
    <button class="open">立即开通</button>
  </view>
</template>
<script setup lang="ts">
import { computed } from 'vue'; import { MEMBER_CONFIG,type MemberLevel } from '../utils/constants'
const props=defineProps<{level:MemberLevel;price:number;benefits:readonly string[];recommended?:boolean;selected?:boolean}>();defineEmits<{select:[level:MemberLevel]}>();const config=computed(()=>MEMBER_CONFIG[props.level])
</script>
<style scoped lang="scss">
.member-card{position:relative;flex:1;min-width:0;padding:32rpx 20rpx 24rpx;border:1rpx solid color-mix(in srgb,var(--theme) 55%,transparent);border-radius:16rpx;background:linear-gradient(160deg,color-mix(in srgb,var(--theme) 17%,#151518),#111114 60%);text-align:center;transition:.2s}.selected{transform:translateY(-8rpx);box-shadow:0 0 28rpx color-mix(in srgb,var(--theme) 40%,transparent);border-width:2rpx}.recommend{position:absolute;right:-1rpx;top:-22rpx;background:#b24124;color:#fff;padding:7rpx 16rpx;border-radius:14rpx 14rpx 4rpx 4rpx;font-size:18rpx}.gem{display:block;color:var(--theme);font-size:55rpx;text-shadow:0 0 20rpx var(--theme)}.member-name{display:block;color:var(--theme);font-size:27rpx;font-weight:700;margin:10rpx 0 20rpx}.price{color:var(--theme);font-size:42rpx;font-weight:800}.price small{font-size:21rpx}.benefits{height:300rpx;margin:24rpx 0;text-align:left}.benefits text{display:block;color:#d1d1d4;font-size:19rpx;margin:14rpx 0;white-space:nowrap}.open{height:58rpx;border-radius:30rpx;background:linear-gradient(100deg,color-mix(in srgb,var(--theme) 72%,#777),var(--theme));font-size:22rpx;font-weight:700;color:#191008}
</style>
