<!-- C07: what the centre looks at before it decides, and the decision. -->
<template>
  <FactList :facts="facts.toDecide(profile, overview)" />
  <HoroscopeLink v-if="profile.horoscope_key" :file="profile.horoscope_key" />
  <InfoPanel
    v-for="other in overview?.duplicates"
    :key="other.profile_id"
    late
    :title="t('member.duplicate', { name: other.name, date: day(other.created_at) })"
  >
    <div><v-btn variant="outlined" color="primary" @click="comparing = other.profile_id">{{ t('member.compare') }}</v-btn></div>
  </InfoPanel>
  <p v-if="failed && !asking" role="alert">{{ t('member.failed') }}</p>
  <div class="decide">
    <v-btn variant="outlined" color="error" :disabled="busy" @click="ask('refuse')">{{ t('member.refuse') }}</v-btn>
    <v-btn variant="outlined" color="primary" :disabled="busy" @click="ask('changes')">{{ t('member.changes') }}</v-btn>
    <v-btn color="primary" :loading="busy && !asking" :disabled="busy" @click="approve">{{ t('member.approve') }}</v-btn>
  </div>

  <AskDialog
    v-model="asking"
    :serious="kind === 'refuse'"
    :title="t(`member.${kind}Title`, { name })"
    :text="t(`member.${kind}Text`)"
    :button="t(kind === 'refuse' ? 'member.refuse' : 'member.changesSend')"
    :busy="busy"
    :error="missing ? t('member.reasonMissing') : failed ? t('member.failed') : undefined"
    @confirm="decline"
  >
    <TextArea v-model="reason" :label="t('member.reason')" :maxlength="500" />
  </AskDialog>
  <CompareDialog
    v-if="comparing"
    :profile="profile"
    :overview="overview"
    :other-id="comparing"
    @close="comparing = null"
  />
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { profilesApi } from '@/api/profiles'
import AskDialog from '@/design/AskDialog.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import TextArea from '@/design/TextArea.vue'
import { useDates } from '@/design/useDates'
import type { MemberOverview, Profile } from '@/types'
import CompareDialog from './CompareDialog.vue'
import HoroscopeLink from './HoroscopeLink.vue'
import { useFacts } from './useFacts'

const props = defineProps<{ profile: Profile; name: string; overview: MemberOverview | null }>()
const { t } = useI18n()
const { day } = useDates()
const facts = useFacts()
const router = useRouter()
const queries = useQueryClient()

const comparing = ref<string | null>(null)
const asking = ref(false)
const kind = ref<'changes' | 'refuse'>('changes')
const reason = ref('')
const missing = ref(false)
const busy = ref(false)
const failed = ref(false)

function ask(what: 'changes' | 'refuse') {
  kind.value = what
  missing.value = failed.value = false
  asking.value = true
}

const approve = () => decide(() => profilesApi.approve(props.profile.id), 'approved')

function decline() {
  missing.value = !reason.value.trim()
  if (missing.value) return
  const final = kind.value === 'refuse'
  return decide(
    () => profilesApi.decline(props.profile.id, reason.value, final),
    final ? 'refused' : 'asked',
  )
}

async function decide(send: () => Promise<Profile>, outcome: 'approved' | 'refused' | 'asked') {
  busy.value = true
  failed.value = false
  let result: string = outcome
  try {
    await send()
  } catch (error: any) {
    if (error?.response?.data?.code !== 'already_decided') {
      failed.value = true // and the reason stays as it was typed
      return
    }
    result = 'already'
  } finally {
    busy.value = false
  }
  asking.value = false
  await queries.invalidateQueries({ queryKey: ['profile', props.profile.id], refetchType: 'none' })
  await router.replace({
    path: '/today',
    state: { done: t(`member.${result}`, { name: props.name }) },
  })
}
</script>

<style scoped>
p {
  margin: 0;
  color: var(--vb-rose);
  font-size: 16px;
  font-weight: 600;
}

.decide {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.decide .v-btn {
  flex: 1 1 130px;
}
</style>
