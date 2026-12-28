<!-- Accept or decline an interest that came. -->
<template>
  <p v-if="failed" role="alert">{{ t('member.failed') }}</p>
  <div class="vb-pair">
    <v-btn variant="outlined" color="primary" :disabled="!!busy" @click="answer('rejected')">{{ t('person.decline') }}</v-btn>
    <v-btn color="primary" :loading="busy === 'accepted'" :disabled="!!busy" @click="answer('accepted')">{{ t('person.accept') }}</v-btn>
  </div>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { shortlistApi } from '@/api/shortlist'
import { useRefresh } from './useRefresh'

type Answer = 'accepted' | 'rejected'
const props = defineProps<{ interestId: string }>()
const emit = defineEmits<{ answered: [answer: Answer] }>()
const { t } = useI18n()
const refresh = useRefresh()
const busy = ref<Answer | null>(null)
const failed = ref(false)

async function answer(status: Answer) {
  busy.value = status
  failed.value = false
  try {
    await shortlistApi.respond(props.interestId, status)
  } catch (error: any) {
    // Answered before, perhaps on the phone: reading again shows it.
    if (error?.response?.status !== 409) {
      failed.value = true
      return
    }
  } finally {
    busy.value = null
  }
  emit('answered', status)
  void refresh()
}
</script>
