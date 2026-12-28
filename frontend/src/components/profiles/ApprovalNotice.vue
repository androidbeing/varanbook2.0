<template>
  <v-alert
    v-if="profile.status === 'pending'"
    type="info"
    variant="tonal"
    icon="mdi-clock-outline"
    title="Waiting for your centre's approval"
    class="mb-4"
  >
    Other members cannot see you yet, and you can browse profiles after the approval.
    Complete your profile in the meantime, so that your centre can decide sooner.
  </v-alert>
  <v-alert
    v-else-if="profile.status === 'declined'"
    type="warning"
    variant="tonal"
    title="Your centre has not approved your profile"
    class="mb-4"
  >
    <p class="mb-2" style="white-space: pre-line">
      <strong>Reason:</strong> {{ profile.decline_reason }}
    </p>
    <p v-if="profile.decline_final" class="mb-0">
      Please contact your centre if you have a question.
    </p>
    <template v-else>
      <p class="mb-3">Correct your profile and save it. Then ask again.</p>
      <v-btn color="primary" :loading="asking" @click="askAgain">Ask for approval again</v-btn>
      <p v-if="failed" class="text-error mt-2 mb-0">
        That did not work. Please try again.
      </p>
    </template>
  </v-alert>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { profilesApi } from '@/api/profiles'
import type { Profile } from '@/types'

defineProps<{ profile: Profile }>()
const emit = defineEmits<{ asked: [profile: Profile] }>()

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
