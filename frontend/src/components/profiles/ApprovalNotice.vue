<!-- For a person whom other members cannot see yet, or not at all. -->
<template>
  <InfoPanel v-if="profile.status === 'pending'" :title="t('sent.title')" class="mb-4">
    <p>{{ t('notice.pending') }}</p>
  </InfoPanel>
  <InfoPanel v-else-if="profile.status === 'declined'" late :title="t('notice.declined')" class="mb-4">
    <p class="reason">{{ profile.decline_reason }}</p>
    <p v-if="profile.decline_final">{{ t('notice.final') }}</p>
    <template v-else>
      <p>{{ t('notice.correct') }}</p>
      <div><v-btn color="primary" :loading="asking" @click="askAgain">{{ t('notice.askAgain') }}</v-btn></div>
      <p v-if="failed" role="alert">{{ t('member.failed') }}</p>
    </template>
  </InfoPanel>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { profilesApi } from '@/api/profiles'
import InfoPanel from '@/design/InfoPanel.vue'
import type { Profile } from '@/types'

defineProps<{ profile: Profile }>()
const emit = defineEmits<{ asked: [profile: Profile] }>()

const { t } = useI18n()
const asking = ref(false)
const failed = ref(false)

async function askAgain() {
  asking.value = true
  failed.value = false
  try {
    emit('asked', await profilesApi.requestApproval())
  } catch {
    failed.value = true
  } finally {
    asking.value = false
  }
}
</script>

<style scoped>
.reason {
  font-weight: 600;
  white-space: pre-line;
}
</style>
