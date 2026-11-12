<template>
  <view class="drama-card" :class="{updating:drama.uploadStatus==='updating'}" @click="openCard">
    <view class="cover-wrap"><image class="cover" :src="drama.cover" mode="aspectFill" lazy-load /><view class="shade" />
      <view v-if="drama.isVipOnly" class="vip">✦ VIP</view><view v-if="drama.uploadStatus&&drama.uploadStatus!=='ready'" class="updating-badge">⟳ {{drama.uploadStatus==='paused'?'已暂停':'正在更新'}}</view><text class="views">◉ {{ drama.views }}</text>
      <text class="earning">{{ user.memberLevel==='none'?'累计上限 0.5 元':`每日上限 ${user.member.dailyCap} 元` }}</text>
    </view><text class="name">{{ drama.title }}</text>
  </view>
</template>
<script setup lang="ts">
import type { Drama } from '../stores/drama'; import { useUserStore } from '../stores/user'
const props=defineProps<{ drama: Drama }>(); const emit=defineEmits<{ open: [id: string] }>(); const user = useUserStore(); function openCard(){if(props.drama.uploadStatus&&props.drama.uploadStatus!=='ready'){uni.showToast({title:'视频尚未上传完成，完成后可观看',icon:'none'});return}if(props.drama.isVipOnly&&user.memberLevel==='none'){uni.showModal({title:'VIP 专属短剧',content:'普通会员不能观看该短剧，开通会员后即可播放。',confirmText:'开通会员',success:r=>{if(r.confirm)uni.navigateTo({url:'/pages/vip/vip'})}});return}emit('open',props.drama.id)}
</script>
<style scoped lang="scss">
.cover-wrap{height:0;padding-bottom:126%;position:relative;border-radius:12rpx;overflow:hidden;background:#202025}.cover{position:absolute;width:100%;height:100%}.shade{position:absolute;inset:45% 0 0;background:linear-gradient(transparent,rgba(0,0,0,.82))}.vip{position:absolute;right:10rpx;top:10rpx;padding:7rpx 10rpx;border-radius:6rpx;background:linear-gradient(130deg,#8b5e09,#ffd75b);font-size:18rpx;color:#241700;font-weight:700}.views{position:absolute;left:12rpx;bottom:12rpx;font-size:20rpx}.earning{position:absolute;right:10rpx;bottom:10rpx;padding:6rpx 10rpx;background:#e9b82f;border-radius:15rpx;color:#251a00;font-size:18rpx;font-weight:700}.earning.locked{background:#555;color:#ddd}.name{display:block;margin-top:12rpx;font-size:27rpx;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.updating{opacity:.88}.updating-badge{position:absolute;z-index:3;left:50%;top:50%;transform:translate(-50%,-50%);white-space:nowrap;padding:12rpx 18rpx;border-radius:28rpx;background:rgba(10,10,12,.86);border:1rpx solid rgba(238,190,60,.65);color:#f0c34a;font-size:21rpx;font-weight:700}.updating .cover{filter:brightness(.58)}
</style>
