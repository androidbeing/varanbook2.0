<!-- M16 -->
<template>
  <AskDialog
    v-model="open"
    :title="t('interest.title', { name })"
    :text="blocked ?? t('interest.next')"
    :button="t(blocked ? 'interest.plans' : 'interest.send')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @confirm="blocked ? router.push('/membership') : send()"
  >
    <template v-if="!blocked">
      <TextArea v-model="note" :label="t('interest.note')" :placeholder="t('interest.example')" :maxlength="500" />
      <p v-if="allowance?.left != null" class="left">{{ t('interest.left', { n: allowance.left }, allowance.left) }}</p>
    </template>
  </AskDialog>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import { shortlistApi } from '@/api/shortlist'
import AskDialog from '@/design/AskDialog.vue'
import TextArea from '@/design/TextArea.vue'

const props = defineProps<{ profileId: string; name: string }>()
const emit = defineEmits<{ sent: [] }>()
const open = defineModel<boolean>({ required: true })

const { t } = useI18n()
const router = useRouter()
const note = ref('')
const busy = ref(false)
const failed = ref(false)
/** Why the server refused, if the plan was the reason. */
const refused = ref<'noPlan' | 'noneLeft' | null>(null)

const { data: allowance } = useQuery({
  queryKey: ['allowance'],
  queryFn: matchesApi.allowance,
  enabled: open,
  staleTime: 0,
})
const blocked = computed(() => {
  if (refused.value) return t(`interest.${refused.value}`)
  if (!allowance.value) return null
  if (!allowance.value.has_plan) return t('interest.noPlan')
  return allowance.value.left === 0 ? t('interest.noneLeft') : null
})

watch(open, () => {
  failed.value = false
  refused.value = null
})
watch(() => props.profileId, () => (note.value = ''))

async function send() {
  busy.value = true
  failed.value = false
  try {
    await shortlistApi.create(props.profileId, note.value.trim() || undefined)
  } catch (error: any) {
    const { status, data } = error?.response ?? {}
    if (data?.code === 'plan_required') refused.value = 'noPlan'
    else if (status === 429) refused.value = 'noneLeft'
    // Sent before, perhaps on the phone: the page shows it once it is read again.
    else if (status !== 409) failed.value = true
    if (status !== 409) return
  } finally {
    busy.value = false
  }
  note.value = ''
  open.value = false
  emit('sent')
}
</script>

<style scoped>
.left {
  color: var(--vb-quiet);
}
</style>
