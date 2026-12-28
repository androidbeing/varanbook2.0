<!-- Sends each person to what waits for them after signing in. -->
<template>
  <v-app>
    <div class="wait">
      <v-progress-circular indeterminate color="primary" :aria-label="t('loading')" />
    </div>
  </v-app>
</template>

<script lang="ts" setup>
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { profilesApi } from '@/api/profiles'
import { useAuthStore } from '@/stores/auth'
import { nextStep } from './progress'

const { t } = useI18n()
const router = useRouter()
const auth = useAuthStore()

onMounted(async () => {
  if (!auth.user) await auth.fetchMe()
  const step = auth.user?.role === 'member' ? await waitingStep() : null
  await router.replace(
    step ? { name: 'profile-steps', params: { step } } : { name: 'dashboard' },
  )
})

async function waitingStep(): Promise<number | null> {
  try {
    return nextStep(await profilesApi.mine())
  } catch (error: any) {
    return error?.response?.status === 404 ? nextStep(null) : null
  }
}
</script>

<style scoped>
.wait {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
}
</style>
