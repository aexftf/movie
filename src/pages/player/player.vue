<template>
  <view class="player">
    <view class="video-wrap" :class="{ 'is-fullscreen': isFullscreen }">
      <video id="dramaVideo" class="video" :src="videoUrl" :controls="false" :show-center-play-btn="false" :enable-progress-gesture="false" @timeupdate="onVideoTimeUpdate" @loadedmetadata="onVideoLoaded" @ended="onEnded" @error="onVideoError" />
      <view class="video-shade" />
      <view class="back" @click="back">‹</view>
      <button v-if="!playing && available && !videoError" class="play" @click="toggle"><AppIcon name="play" :size="34" /></button>
      <view v-if="videoError" class="video-error">视频暂时无法播放，请稍后重试</view>
      <view class="video-controls"><button @click="skip(-10)"><AppIcon name="rewind" :size="22" />10秒</button><button class="pause" @click="toggle"><AppIcon :name="playing ? 'list' : 'play'" :size="22" />{{ playing ? '暂停' : '播放' }}</button><button @click="skip(10)">10秒<AppIcon name="forward" :size="22" /></button></view>
      <button class="fullscreen-btn" @click="toggleFullscreen"><AppIcon name="fullscreen" :size="20" />{{ isFullscreen ? '退出全屏' : '手机全屏' }}</button>
      <view class="progress" @click="seek"><view :style="{ width: `${progress}%` }" /><text>{{ format(seconds) }} / {{ format(duration) }}</text></view>
    </view>
    <EarningsFloat v-if="earned > 0" :amount="earned" />
    <view class="body">
      <view v-if="!available" class="unavailable"><b>该短剧暂未上架</b><text>内容正在调整中，请稍后再来</text><button @click="back">返回剧场</button></view>
      <view class="title-row"><text class="title">{{ drama.title }}</text><text v-if="drama.isVipOnly" class="vip">VIP</text></view>
      <text class="episode">第{{ episode }}集 · 共{{ drama.episodes.length }}集 · {{ user.memberLevel === 'none' ? '普通会员累计最多0.5元' : `每10秒收益${user.member.multiplier}元` }}</text>
      <view :class="expanded ? 'full-intro' : 'intro'">{{ drama.description }} <button class="intro-toggle" @click="expanded = !expanded">{{ expanded ? '收起 ↑' : '展开 ↓' }}</button></view>
      <view class="tags"><text v-for="tag in drama.tags" :key="tag">{{ tag }}</text></view>
      <view class="actions">
        <view @click="like"><b class="action-icon" :class="{ active: liked }"><AppIcon name="heart" :size="42" /></b><text>{{ liked ? '已赞' : '1.2万' }}</text></view>
        <view @click="favorite"><b class="action-icon" :class="{ active: favorited }"><AppIcon name="star" :size="42" /></b><text>{{ favorited ? '已收藏' : '收藏' }}</text></view>
        <view @click="share"><b class="action-icon"><AppIcon name="share" :size="40" /></b><text>分享</text></view>
        <view @click="comment"><b class="action-icon"><AppIcon name="message" :size="40" /></b><text>{{ comments }}</text></view>
      </view>
      <view class="episode-section">
        <view class="select-title"><view><b>选集</b><small>共 {{ drama.episodes.length }} 集</small></view><text>更新至第{{ drama.episodes[drama.episodes.length - 1]?.id || drama.episodes.length }}集 ›</text></view>
        <scroll-view class="episodes" scroll-x><view class="episode-row"><button v-for="item in drama.episodes" :key="item.id" :class="{ active: episode === item.id }" @click="selectEpisode(item.id)">{{ item.id }}</button></view></scroll-view>
      </view>
      <GoldButton text="下一集" icon="▶" @click="next()" />
    </view>
    <view v-if="accessDenied" class="lock-mask"><view class="lock-box"><text class="lock-icon">◇</text><b>该短剧仅限 VIP 会员观看</b><text>普通会员可观看非 VIP 短剧，开通会员后可解锁本剧</text><GoldButton text="立即开通会员" @click="toVip" /><button class="leave" @click="back">返回剧场</button></view></view>
  </view>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import GoldButton from '../../components/GoldButton.vue'
import EarningsFloat from '../../components/EarningsFloat.vue'
import AppIcon from '../../components/AppIcon.vue'
import { useDramaStore } from '../../stores/drama'
import { useUserStore } from '../../stores/user'
import { useEarningsStore } from '../../stores/earnings'
import { allowApp } from '../../utils/access'
import { ensureLogin } from '../../utils/auth'
const dramas = useDramaStore(); const user = useUserStore(); const earnings = useEarningsStore(); const drama = computed(() => dramas.current)
// 人民币观看收益：每10秒结算1元（原来为0.1元，现提速10倍）。
const WATCH_REWARD_PER_MILESTONE = 1
const playing = ref(false); const seconds = ref(0); const duration = ref(150); const earned = ref(0); const locked = ref(false); const episode = ref(1); const expanded = ref(false); const liked = ref(false); const favorited = computed(() => user.favorites.includes(drama.value.id)); const comments = ref(256); const pendingAutoplay = ref(false)
const videoError = ref(false)
const isFullscreen = ref(false)
const accessDenied = computed(() => drama.value.isVipOnly && user.memberLevel === 'none'); const videoUrl = computed(() => accessDenied.value ? '' : drama.value.episodes.find(item => item.id === episode.value)?.url || ''); const available = computed(() => !accessDenied.value && drama.value.isPublished !== false && (!drama.value.uploadStatus || drama.value.uploadStatus === 'ready') && Boolean(videoUrl.value)); const progress = computed(() => duration.value ? Math.min(100, seconds.value / duration.value * 100) : 0)
let video: any; let timer: any; const lastMilestone = ref(0)
onLoad((query) => {
  if (query?.id) dramas.selectDrama(String(query.id))
  episode.value = Number(query?.episode) || dramas.current.episodes[0]?.id || 1
})
onMounted(() => {
  video = uni.createVideoContext('dramaVideo')
  if (typeof document !== 'undefined') document.addEventListener('fullscreenchange', syncFullscreen)
})
function onVideoError() { videoError.value = true; playing.value = false; stopClock() }
function onVideoLoaded() { if (pendingAutoplay.value && available.value) { pendingAutoplay.value = false; playing.value = true; video?.play(); startClock() } }
function syncFullscreen() { if (typeof document !== 'undefined') isFullscreen.value = Boolean(document.fullscreenElement) }
async function toggleFullscreen() {
  try {
    if (isFullscreen.value) {
      if (typeof document !== 'undefined' && document.fullscreenElement) await document.exitFullscreen?.()
      isFullscreen.value = false
      return
    }
    if (typeof document !== 'undefined') {
      const wrap = document.querySelector('.video-wrap') as any
      if (wrap?.requestFullscreen) { await wrap.requestFullscreen(); isFullscreen.value = true; return }
    }
    // Native mobile video fullscreen; direction 90 requests landscape playback.
    video?.requestFullScreen?.({ direction: 90 })
    isFullscreen.value = true
  } catch { uni.showToast({ title: '当前设备暂不支持全屏', icon: 'none' }) }
}
function back() { if (isFullscreen.value) { video?.exitFullScreen?.(); toggleFullscreen(); return }; const pages = getCurrentPages(); pages.length > 1 ? uni.navigateBack() : uni.reLaunch({ url: '/pages/index/index' }) }
function format(value: number) { const minutes = Math.floor(value / 60); const secs = Math.floor(value % 60); return `${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}` }
function onVideoTimeUpdate(event: any) { const current = Number(event?.detail?.currentTime); const total = Number(event?.detail?.duration); if (Number.isFinite(current) && current > seconds.value) seconds.value = Math.floor(current); if (Number.isFinite(total) && total > 0) duration.value = Math.floor(total) }
async function toggle() { if(!(await ensureLogin())||!await allowApp('app.watch',user.token))return; if (accessDenied.value) { toVip(); return }; if (!available.value) { uni.showToast({ title: '该短剧暂未上架', icon: 'none' }); return }; if (locked.value) return; playing.value = !playing.value; if (playing.value) { video?.play(); startClock() } else { video?.pause(); stopClock() }; user.addHistory({ dramaId: drama.value.id, title: drama.value.title, cover: drama.value.cover, episode: episode.value, watchedAt: '刚刚' }) }
function startClock() { stopClock(); timer = setInterval(tick, 1000) }; function stopClock() { if (timer) { clearInterval(timer); timer = null } }
async function tick() { seconds.value++; const milestone = Math.floor(seconds.value / 10); if (milestone > 0 && milestone !== lastMilestone.value) { lastMilestone.value = milestone; const amount = Number((WATCH_REWARD_PER_MILESTONE * user.member.multiplier).toFixed(2)); const actual = await user.addEarning(amount); if (actual > 0) { earned.value += actual; earnings.addRecord({ id: String(Date.now()), dramaTitle: drama.value.title, cover: drama.value.cover, amount: actual, multiplier: user.member.multiplier, createTime: '刚刚' }) } } }
function onEnded() { if (user.settings.autoplay && episode.value < drama.value.episodes.length) next(true) }; function seek() { uni.showToast({ title: '观看收益按实际播放时长计算', icon: 'none' }) }; function skip(delta: number) { const target=Math.max(0,Math.min(duration.value||0,seconds.value+delta)); seconds.value=Math.floor(target); video?.seek?.(target); uni.showToast({title:delta>0?'已快进10秒':'已后退10秒',icon:'none'}) }
function selectEpisode(id: number) { pendingAutoplay.value = false; episode.value = id; seconds.value = 0; lastMilestone.value = 0; locked.value = false; videoError.value = false; playing.value = false; stopClock(); video?.stop(); user.addHistory({ dramaId: drama.value.id, title: drama.value.title, cover: drama.value.cover, episode: id, watchedAt: '刚刚' }) }
function next(autoplay = false) {
  const index = drama.value.episodes.findIndex(item => item.id === episode.value)
  const nextEpisode = drama.value.episodes[index + 1]
  if (!nextEpisode) return uni.showToast({ title: '已是最后一集', icon: 'none' })
  selectEpisode(nextEpisode.id)
  if (autoplay) { pendingAutoplay.value = true; nextTick(() => setTimeout(() => onVideoLoaded(), 350)) }
  uni.showToast({ title: `正在播放第${nextEpisode.id}集`, icon: 'none' })
}
async function like() { if(!await allowApp('app.like',user.token))return; liked.value = !liked.value }; async function favorite() { if(!await user.toggleFavorite(drama.value.id))return; uni.showToast({ title: favorited.value ? '已收藏' : '已取消收藏', icon: 'none' }) }; async function share() { if(!await allowApp('app.share',user.token))return; uni.setClipboardData({ data: `推荐短剧《${drama.value.title}》，来剧享一起看！`, success: () => uni.showToast({ title: '分享文案已复制', icon: 'success' }) }) }; async function comment() { if(!await allowApp('app.comment',user.token))return; uni.showModal({ title: '发表评论', editable: true, placeholderText: '说说你的观后感', success: result => { if (result.confirm && result.content?.trim()) { comments.value++; uni.showToast({ title: '评论成功', icon: 'success' }) } } }) }; function toVip() { uni.navigateTo({ url: '/pages/vip/vip' }) }; onUnmounted(() => { stopClock(); video?.pause(); if (typeof document !== 'undefined') document.removeEventListener('fullscreenchange', syncFullscreen) })
</script>

<style scoped lang="scss">
.player{padding-bottom:50rpx}.video-wrap{height:465rpx;position:relative;background:#000;overflow:hidden}.video-wrap.is-fullscreen{position:fixed;z-index:100;inset:0;width:100vw;height:100vh;padding:0;background:#000}.video{position:absolute;inset:0;width:100%;height:100%;background:#000}.video-shade{position:absolute;inset:0;pointer-events:none;background:linear-gradient(90deg,rgba(0,0,0,.25),transparent,rgba(0,0,0,.15))}.back{position:absolute;z-index:3;left:24rpx;top:calc(22rpx + env(safe-area-inset-top));font-size:60rpx}.play{position:absolute;z-index:2;left:50%;top:47%;transform:translate(-50%,-50%);width:80rpx;height:80rpx;border-radius:50%;background:rgba(225,171,42,.75);color:#fff;font-size:32rpx}.progress{position:absolute;z-index:2;left:34rpx;right:34rpx;bottom:26rpx;height:5rpx;background:#525255}.progress view{height:100%;background:#e6b634}.progress text{position:absolute;right:0;top:12rpx;font-size:18rpx;color:#aaa}.body{padding:30rpx 28rpx 48rpx}.unavailable{margin-bottom:25rpx;padding:24rpx;border:1rpx solid #5c3231;border-radius:12rpx;background:#241719}.unavailable b,.unavailable text{display:block}.unavailable b{color:#e47c71;font-size:25rpx}.unavailable text{color:#a99a9b;font-size:20rpx;margin-top:8rpx}.unavailable button{margin-top:16rpx;width:180rpx;height:54rpx;border-radius:27rpx;background:#3c2b2d;color:#f0aaa3;font-size:20rpx}.title-row{display:flex;align-items:center;gap:14rpx}.title{font-size:34rpx;font-weight:700}.vip{font-size:18rpx;color:#2c1b00;background:#dba72b;padding:5rpx 9rpx;border-radius:6rpx}.episode{display:block;color:#8e8e94;font-size:22rpx;margin:12rpx 0 22rpx}.intro,.full-intro{font-size:23rpx;color:#96969c;line-height:1.7}.intro{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.intro text{float:right;color:#d0ae50}.full-intro{padding-top:10rpx;color:#777}.tags{display:flex;gap:12rpx;margin:22rpx 0}.tags text{padding:7rpx 15rpx;background:rgba(212,175,55,.12);color:#caa23d;border-radius:6rpx;font-size:20rpx}.actions{display:flex;border-bottom:1rpx solid #25252a;padding:12rpx 0 25rpx;margin-bottom:2rpx}.actions view{flex:1;text-align:center;color:#a3a3a8}.actions b,.actions text{display:block}.actions b{font-size:45rpx;font-weight:400}.actions text{font-size:20rpx;margin-top:7rpx}.actions b.active,.actions view:has(b.active){color:#e8ba41}.episode-section{margin-top:22rpx;padding:22rpx 18rpx 18rpx;border:1rpx solid #28282e;border-radius:16rpx;background:linear-gradient(145deg,#17171b,#111114);box-shadow:0 10rpx 28rpx rgba(0,0,0,.18)}.select-title{display:flex;align-items:center;justify-content:space-between;margin:0 0 18rpx}.select-title>view{display:flex;align-items:baseline;gap:12rpx}.select-title b{font-size:27rpx}.select-title small{font-size:19rpx;color:#777}.select-title>text{font-size:20rpx;color:#aaa}.episodes{width:100%;white-space:nowrap;margin:0}.episode-row{display:flex;gap:12rpx;padding:2rpx 0 4rpx}.episode-row button{flex:none;box-sizing:border-box;width:66rpx!important;min-width:66rpx;height:58rpx!important;margin:0;padding:0;background:#29292e;border:1rpx solid transparent;border-radius:10rpx;color:#c8c8ce;font-size:21rpx;line-height:56rpx;text-align:center}.episode-row button.active{background:linear-gradient(145deg,#f6d36a,#c98e1b);border-color:#f3c54d;color:#241700;font-weight:700;box-shadow:0 5rpx 12rpx rgba(222,166,39,.22)}.episode-section + .gold-button{margin-top:20rpx}.lock-mask{position:fixed;z-index:40;inset:0;background:rgba(0,0,0,.88);display:flex;align-items:center;justify-content:center}.lock-box{width:580rpx;text-align:center;display:flex;flex-direction:column;gap:24rpx}.lock-box b{font-size:38rpx}.lock-box>text{color:#aaa}.lock-icon{font-size:80rpx!important;color:#e6b532!important}.leave{background:transparent;color:#777;font-size:24rpx;height:60rpx}
</style>
<style scoped lang="scss">.fullscreen-btn{position:absolute;z-index:4;right:24rpx;bottom:48rpx;height:48rpx;padding:0 16rpx;border:1rpx solid rgba(255,255,255,.55);border-radius:24rpx;background:rgba(0,0,0,.55);color:#fff;font-size:20rpx;line-height:46rpx}</style>
<style scoped lang="scss">.video-controls{position:absolute;z-index:4;left:50%;bottom:52rpx;transform:translateX(-50%);display:flex;align-items:center;gap:18rpx}.video-controls button{height:48rpx;padding:0 16rpx;border:1rpx solid rgba(255,255,255,.45);border-radius:24rpx;background:rgba(0,0,0,.58);color:#fff;font-size:20rpx;white-space:nowrap}.video-controls .pause{min-width:126rpx;background:rgba(212,175,55,.9);border-color:#f0c54e;color:#261b00;font-weight:600}</style>
<style scoped lang="scss">
.intro,.full-intro{position:relative;padding-right:118rpx}
.intro-toggle{position:absolute;right:0;bottom:0;height:44rpx;padding:0 16rpx;border:1rpx solid rgba(229,183,59,.7);border-radius:22rpx;background:rgba(229,183,59,.16);color:#f0c54e;font-size:20rpx;line-height:42rpx}
</style>
<style scoped lang="scss">.actions view{padding:10rpx 0;border-radius:14rpx;transition:background .2s}.actions view:active{background:rgba(226,179,52,.1)}.actions .action-icon{font-family:Arial,sans-serif;text-shadow:0 2rpx 10rpx rgba(226,179,52,.18)}.play{box-shadow:0 8rpx 24rpx rgba(221,170,42,.28);border:2rpx solid rgba(255,255,255,.7)}.video-controls button{box-shadow:0 5rpx 14rpx rgba(0,0,0,.25)}.fullscreen-btn{display:flex;align-items:center;gap:6rpx}</style>
