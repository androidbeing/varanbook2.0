<!-- M31 -->
<template>
  <div class="quiet">
    <v-btn variant="text" color="primary" :disabled="reported" @click="reporting = true">
      {{ t(reported ? 'safety.reported' : 'safety.report') }}
    </v-btn>
    <v-btn variant="text" color="error" @click="blocking = true">{{ t('safety.block') }}</v-btn>
  </div>
  <AskDialog
    v-model="reporting"
    :title="t('safety.what')"
    :text="t('safety.secret')"
    :button="t('member.changesSend')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @confirm="report"
  >
    <RadioCards v-model="reason" hide-label :label="t('safety.what')" :options="reasons" />
    <TextArea v-model="details" :label="t('safety.more')" :maxlength="1000" />
  </AskDialog>
  <AskDialog
    v-model="blocking"
    serious
    :title="t('safety.blockTitle', { name })"
    :text="t('safety.blockText')"
    :button="t('safety.block')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @confirm="block"
  />
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import AskDialog from '@/design/AskDialog.vue'
import RadioCards from '@/design/RadioCards.vue'
import TextArea from '@/design/TextArea.vue'

const props = defineProps<{ profileId: string; name: string }>()
const emit = defineEmits<{ blocked: [] }>()
const { t } = useI18n()

const REASONS = ['wrong_details', 'fake_profile', 'harassment', 'asks_for_money', 'already_married', 'other'] as const
const reasons = computed(() => REASONS.map((value) => ({ value, title: t(`safety.reason.${value}`) })))
const reason = ref<(typeof REASONS)[number]>('wrong_details')
const details = ref('')
const reporting = ref(false)
const blocking = ref(false)
const reported = ref(false)
const busy = ref(false)
const failed = ref(false)
watch([reporting, blocking], () => (failed.value = false))

async function send(work: () => Promise<void>): Promise<boolean> {
  busy.value = true
  failed.value = false
  try {
    await work()
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
  return !failed.value
}

async function report() {
  if (!(await send(() => matchesApi.report(props.profileId, reason.value, details.value.trim())))) return
  reporting.value = false
  reported.value = true
}

async function block() {
  if (!(await send(() => matchesApi.block(props.profileId)))) return
  blocking.value = false
  emit('blocked')
}
</script>

<style scoped>
.quiet {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
}
</style>
