<script setup lang="ts">
import { onLaunch, onShow } from '@dcloudio/uni-app'
import { useUserStore } from './stores/user'
import { useAdminStore } from './stores/admin'

onLaunch(() => {
  const user = useUserStore()
  user.ensureReferralAnnouncement()
  void useAdminStore().loadConfig()
  console.log('ShortMax launched')
})
onShow(() => {
  const user = useUserStore()
  user.ensureReferralAnnouncement()
  void user.syncProfile()
  void useAdminStore().loadConfig()
})
</script>

<style lang="scss">
@import './uni.scss';
</style>
