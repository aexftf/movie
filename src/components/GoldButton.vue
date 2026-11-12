<template><button class="gold-button" :class="size" :disabled="disabled" @click="$emit('click')"><text class="button-icon">{{ loading ? '◌' : (icon || '→') }}</text><text v-if="loading">处理中...</text><text v-else>{{ text }}</text></button></template>
<script setup lang="ts">
withDefaults(defineProps<{ text: string; icon?: string; size?: 'large' | 'small'; disabled?: boolean; loading?: boolean }>(), { size: 'large', disabled: false, loading: false })
defineEmits<{ click: [] }>()
</script>
<style scoped lang="scss">
.gold-button { display:flex; align-items:center; justify-content:center; gap:12rpx; color:#291b00; font-weight:700; background:linear-gradient(110deg,#b77d12,#ffe177 48%,#d89b20); box-shadow:0 10rpx 34rpx rgba(218,161,30,.28); transition:.16s; }.button-icon{font-size:1.1em;font-weight:800;line-height:1}
.gold-button:active { transform:scale(.98); }.gold-button.large{width:100%;height:88rpx;border-radius:44rpx;font-size:30rpx}.gold-button.small{width:auto;height:60rpx;padding:0 26rpx;border-radius:30rpx;font-size:24rpx}.gold-button[disabled]{opacity:.5}
</style>
