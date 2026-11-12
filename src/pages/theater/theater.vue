<template>
  <view class="page theater safe-top">
    <view class="theater-head"><view><text>短剧剧场</text><small>精选好剧，随时开看</small></view><button class="history" @click="history">◷</button></view>
    <scroll-view class="tabs" scroll-x><view><text v-for="item in tabs" :key="item" :class="{active:active===item}" @click="active=item">{{item}}</text></view></scroll-view>
    <scroll-view class="theater-scroll" scroll-y>
      <view v-if="ordered.length" class="featured" @click="open(featured.id)"><image :src="featured.cover" mode="aspectFill"/><view class="shade"/><view class="featured-copy"><small>✦ 本周热播 TOP 1</small><b>{{featured.title}}</b><text>{{featured.description}}</text><button>▶　立即观看</button></view></view>
      <view class="section-title"><b>{{active}}榜单</b><text>实时更新</text></view>
      <view v-if="ordered.length" class="rank-list"><view v-for="(drama,index) in ordered" :key="drama.id" class="rank-card" @click="open(drama.id)"><strong :class="{top:index<3}">{{index+1}}</strong><image :src="drama.cover" mode="aspectFill" lazy-load/><view class="info"><b>{{drama.title}}</b><text>{{drama.category}} · {{drama.views}}播放</text><small>✦ 每集可赚 {{drama.baseEarning}}</small></view><button aria-label="播放">▶</button></view></view>
      <view v-else class="empty"><b>◇</b><text>暂无上架短剧</text></view>
    </scroll-view><TabBar active="剧场"/>
  </view>
</template>
<script setup lang="ts">
import {computed,ref} from 'vue'
import {onShow} from '@dcloudio/uni-app'
import TabBar from '../../components/TabBar.vue'
import {useDramaStore} from '../../stores/drama'
import {useUserStore} from '../../stores/user'
const store=useDramaStore(),user=useUserStore(); const tabs=['热播','新剧','收益榜','会员专享']; const active=ref('热播')
onShow(()=>void store.syncServerState())
const ordered=computed(()=>{const list=[...store.dramas.filter(item=>item.isPublished)];if(active.value==='收益榜')return list.sort((a,b)=>b.baseEarning-a.baseEarning);if(active.value==='会员专享')return list.filter(item=>item.isVipOnly);if(active.value==='新剧')return list.reverse();return list})
const featured=computed(()=>ordered.value[0]);function open(id:string){const drama=store.dramas.find(item=>item.id===id);if(drama?.uploadStatus&&drama.uploadStatus!=='ready'){uni.showToast({title:'视频尚未上传完成，完成后可观看',icon:'none'});return}if(drama?.isVipOnly&&user.memberLevel==='none'){uni.showModal({title:'VIP 专属短剧',content:'普通会员不能观看该短剧，开通会员后即可播放。',confirmText:'开通会员',success:r=>{if(r.confirm)uni.navigateTo({url:'/pages/vip/vip'})}});return}store.selectDrama(id);uni.navigateTo({url:`/pages/player/player?id=${id}`})}function history(){uni.navigateTo({url:'/pages/records/records?type=history'})}
</script>
<style scoped lang="scss">
.theater{padding:0 28rpx}.theater-head{height:118rpx;display:flex;align-items:center;justify-content:space-between;padding-top:8rpx}.theater-head text,.theater-head small{display:block}.theater-head text{font-size:42rpx;font-weight:800;letter-spacing:1rpx}.theater-head small{color:#85858d;font-size:22rpx;margin-top:8rpx}.history{width:68rpx;height:68rpx;border-radius:50%;border:1rpx solid rgba(229,183,59,.22);background:#191a20;color:#e6b73a;font-size:32rpx}.tabs{height:82rpx;white-space:nowrap}.tabs>view{display:flex;gap:46rpx}.tabs text{display:inline-block;font-size:27rpx;color:#8c8c94;padding:20rpx 0}.tabs .active{color:#efc34c;font-weight:700;border-bottom:4rpx solid #efc34c}.theater-scroll{height:calc(100vh - 310rpx - env(safe-area-inset-top))}
/* 同上：用 dvh 修正 iOS Safari 地址栏导致的底部遮挡。 */
@supports (height: 100dvh){.theater-scroll{height:calc(100dvh - 310rpx - env(safe-area-inset-top))}}.featured{height:330rpx;position:relative;overflow:hidden;border-radius:18rpx;margin:10rpx 0 36rpx;box-shadow:0 14rpx 32rpx rgba(0,0,0,.3)}.featured image{width:100%;height:100%}.shade{position:absolute;inset:0;background:linear-gradient(90deg,rgba(0,0,0,.9),rgba(0,0,0,.14)),linear-gradient(transparent 55%,#09090c)}.featured-copy{position:absolute;left:30rpx;top:34rpx;width:65%;display:flex;flex-direction:column}.featured-copy small{color:#edc14b;font-size:21rpx}.featured-copy b{font-size:34rpx;line-height:1.35;margin:12rpx 0 8rpx}.featured-copy text{font-size:22rpx;color:#bbb;line-height:1.5}.featured-copy button{margin-top:20rpx;width:174rpx;height:58rpx;border-radius:30rpx;background:#e8b938;color:#2b1e02;font-size:23rpx;font-weight:700}.section-title{display:flex;justify-content:space-between;align-items:center;margin:0 4rpx 16rpx}.section-title b{font-size:32rpx}.section-title text{font-size:21rpx;color:#777}.rank-list{padding-bottom:24rpx}.rank-card{height:162rpx;display:flex;align-items:center;gap:20rpx;margin-bottom:10rpx;padding:0 12rpx;border:1rpx solid #202126;border-radius:15rpx;background:linear-gradient(100deg,#15161a,#101115)}.rank-card strong{width:38rpx;text-align:center;color:#888;font-size:30rpx}.rank-card strong.top{color:#ebbc3f;font-size:40rpx}.rank-card image{width:96rpx;height:128rpx;border-radius:10rpx}.info{flex:1;min-width:0}.info b,.info text,.info small{display:block}.info b{font-size:27rpx;line-height:1.35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.info text{color:#95959d;font-size:21rpx;margin:9rpx 0}.info small{color:#d2a93b;font-size:20rpx}.rank-card button{width:62rpx;height:62rpx;border-radius:50%;background:#352a10;color:#efbf41;font-size:25rpx;box-shadow:0 6rpx 14rpx rgba(190,138,20,.16)}.empty{padding:120rpx 0;text-align:center;color:#888}.empty b,.empty text{display:block}.empty b{font-size:65rpx;color:#d8ad3d}
</style>
