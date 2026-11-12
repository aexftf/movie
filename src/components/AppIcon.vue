<template>
  <view class="app-icon" :style="{ width: `${size}rpx`, height: `${size}rpx` }" aria-hidden="true">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <template v-if="name==='search'"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/></template>
      <template v-else-if="name==='bell'"><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></template>
      <template v-else-if="name==='home'"><path d="m3 10 9-7 9 7"/><path d="M5 9v11h14V9"/><path d="M9 20v-6h6v6"/></template>
      <template v-else-if="name==='theater'"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M17 9h4M3 15h4M17 15h4"/></template>
      <template v-else-if="name==='chart'"><path d="M4 19V5M4 19h16"/><path d="m7 15 3-4 3 2 5-7"/><circle cx="7" cy="15" r=".8" fill="currentColor" stroke="none"/><circle cx="10" cy="11" r=".8" fill="currentColor" stroke="none"/><circle cx="13" cy="13" r=".8" fill="currentColor" stroke="none"/><circle cx="18" cy="6" r=".8" fill="currentColor" stroke="none"/></template>
      <template v-else-if="name==='user'"><circle cx="12" cy="8" r="3.5"/><path d="M4.5 20c.8-3.5 3.3-5.3 7.5-5.3s6.7 1.8 7.5 5.3"/></template>
      <template v-else-if="name==='grid'"><rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/></template>
      <template v-else-if="name==='message'"><path d="M20 11.5a7 7 0 0 1-7.5 7 9.6 9.6 0 0 1-3.2-.5L5 20l1.4-3.4A6.8 6.8 0 0 1 4 11.5a7 7 0 0 1 7.5-7 7 7 0 0 1 8.5 7Z"/><path d="M8 11.5h.01M12 11.5h.01M16 11.5h.01" stroke-width="2.4"/></template>
      <template v-else-if="name==='play'"><path d="m9 6 9 6-9 6V6Z" fill="currentColor" stroke="none"/></template>
      <template v-else-if="name==='heart'"><path d="M20.8 8.3c0 5.4-8.8 10.5-8.8 10.5S3.2 13.7 3.2 8.3A4.7 4.7 0 0 1 12 6.1a4.7 4.7 0 0 1 8.8 2.2Z"/></template>
      <template v-else-if="name==='star'"><path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3Z"/></template>
      <template v-else-if="name==='share'"><path d="M14 5h5v5M19 5 10 14M19 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h4"/></template>
      <template v-else-if="name==='list'"><path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01" stroke-width="2.4"/></template>
      <template v-else-if="name==='rewind'"><path d="M5 5v5h5M5 10a7 7 0 1 0 2-5M11 10l-3 2 3 2"/></template>
      <template v-else-if="name==='forward'"><path d="M19 5v5h-5M19 10a7 7 0 1 1-2-5M13 10l3 2-3 2"/></template>
      <template v-else-if="name==='fullscreen'"><path d="M8 3H3v5M16 3h5v5M21 16v5h-5M3 16v5h5"/></template>
      <template v-else-if="name==='trash'"><path d="M4 7h16M9 7V4h6v3M6.5 7l.8 13h9.4l.8-13M10 11v5M14 11v5"/></template>
    </svg>
  </view>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ name: 'search'|'bell'|'home'|'theater'|'chart'|'user'|'grid'|'message'|'play'|'heart'|'star'|'share'|'list'|'rewind'|'forward'|'fullscreen'|'trash'; size?: number }>(), { size: 40 })
</script>

<style scoped>
.app-icon{display:inline-flex;align-items:center;justify-content:center;line-height:0;flex:none}.app-icon svg{width:100%;height:100%;display:block}
</style>
