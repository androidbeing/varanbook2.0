<!-- Where the link of an invitation leads: a new staff member chooses a password. -->
<template>
  <FlowPage :title="t('invitation.title')" :subtitle="data?.centre_name">
    <template v-if="ended">
      <InfoPanel :title="t('invitation.ended')"><p>{{ t('invitation.endedText') }}</p></InfoPanel>
      <v-btn color="primary" size="large" to="/login">{{ t('signIn.button') }}</v-btn>
    </template>
    <PageState v-else-if="!data" :failed="isError" @retry="refetch" />
    <v-form v-else ref="form" class="fields" @submit.prevent="accept">
      <p>{{ t('invitation.hello', { name: data.full_name, centre: data.centre_name }) }}</p>
      <!-- For the browser's password list. -->
      <input class="d-none" type="text" autocomplete="username" :value="data.email ?? data.phone" readonly tabindex="-1" aria-hidden="true" />
      <NewPassword v-model="password" />
      <p v-if="failed" class="error" role="alert">{{ t('member.failed') }}</p>
      <v-btn type="submit" color="primary" size="large" :loading="busy">{{ t('invitation.start') }}</v-btn>
      <p class="quiet">{{ t('invitation.next', { name: data.phone ?? data.email }) }}</p>
    </v-form>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import type { VForm } from 'vuetify/components'
import { authApi } from '@/api/auth'
import FlowPage from '@/design/FlowPage.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import NewPassword from '@/design/NewPassword.vue'
import PageState from '@/design/PageState.vue'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const token = String(useRoute().query.token ?? '')

/** Refused by the server, and not only out of reach. */
const isRefused = (error: any) => [400, 403, 404, 422].includes(error?.response?.status)
const { data, error, isError, refetch } = useQuery({
  queryKey: ['invitation', token],
  queryFn: () => authApi.invitation(token),
  retry: (count, e) => !isRefused(e) && count < 2,
})
const used = ref(false)
const ended = computed(() => used.value || isRefused(error.value))

const form = ref<VForm>()
const password = ref('')
const busy = ref(false)
const failed = ref(false)
async function accept() {
  if (busy.value || !(await form.value!.validate()).valid) return
  busy.value = true
  failed.value = false
  try {
    await auth.acceptInvitation(token, password.value)
    await router.replace({ name: 'start' })
  } catch (e) {
    if (isRefused(e)) used.value = true
    else failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.fields {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

p {
  margin: 0;
}

.quiet {
  color: var(--vb-quiet);
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
