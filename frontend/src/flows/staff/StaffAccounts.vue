<!-- Who works at a centre: the own one, or any for the platform's admin. -->
<template>
  <InfoPanel v-if="data === null"><p>{{ t(centreId ? 'staff.oldPlatform' : 'staff.old') }}</p></InfoPanel>
  <PageState v-else-if="!data" :failed="isError" @retry="refetch" />
  <template v-else>
    <p v-if="!data.items.length">{{ t('staff.none') }}</p>
    <ul class="vb-list">
      <li v-for="one in data.items" :key="one.id">
        <div class="who">
          <strong>{{ one.full_name }}</strong>
          <span>{{ [one.phone, one.email].filter(Boolean).join(' · ') }}</span>
          <span v-if="one.id === auth.user?.id">{{ t('staff.you') }}</span>
          <StatusTag v-else-if="one.state !== 'active'" :kind="one.state === 'off' ? 'plain' : 'blue'">{{ t(`staff.state.${one.state}`) }}</StatusTag>
          <span v-else>{{ t('staff.seen', { when: seen(one.seen_at!) }) }}</span>
        </div>
        <div v-if="one.id !== auth.user?.id" class="buttons">
          <v-btn v-if="one.state === 'invited'" variant="text" color="primary" :loading="busy === one.id" :aria-label="`${t('staff.again')}: ${one.full_name}`" @click="again(one)">{{ t('staff.again') }}</v-btn>
          <v-btn variant="text" color="primary" :disabled="busy === one.id" :aria-label="`${t(verb(one))}: ${one.full_name}`" @click="ask(one)">{{ t(verb(one)) }}</v-btn>
        </div>
      </li>
    </ul>
    <p v-if="error && !asking" class="error" role="alert">{{ error }}</p>
    <InvitedPanel v-if="invited" :key="invited.token" :invited="invited" :centre="centre" />
    <AskDialog v-model="asking" :title="t('staff.offAsk', { name: chosen?.full_name })" :text="t('staff.offText')" :button="t('staff.turnOff')" serious :busy="!!busy" :error="error" @confirm="turn(chosen!)" />
  </template>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { staffApi, type Invited } from '@/api/staff'
import AskDialog from '@/design/AskDialog.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import StatusTag from '@/design/StatusTag.vue'
import { useDates } from '@/design/useDates'
import { useAuthStore } from '@/stores/auth'
import type { StaffMember } from '@/types'
import InvitedPanel from './InvitedPanel.vue'

const props = defineProps<{
  /** Undefined for the own centre. */
  centreId?: string
  /** Its name, for the invitation. */
  centre: string
}>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const dates = useDates()
const auth = useAuthStore()
const api = staffApi(props.centreId)

const { data, isError, refetch } = useQuery({
  queryKey: ['staff', props.centreId ?? 'own'],
  queryFn: api.list,
  staleTime: 0,
})
/** It is known to the day only. */
const seen = (moment: string) =>
  Date.now() - new Date(moment).getTime() < 86_400_000 ? t('staff.lately') : dates.day(moment)
const verb = (one: StaffMember) => (one.state === 'off' ? 'staff.turnOn' : 'staff.turnOff')

const busy = ref<string>()
const error = ref<string>()
const invited = ref<Invited>()
async function work(one: StaffMember, action: () => Promise<unknown>) {
  busy.value = one.id
  error.value = undefined
  try {
    await action()
    await refetch()
    asking.value = false
    emit('changed')
  } catch (e: any) {
    const refusal = e?.response?.data
    error.value =
      refusal?.code === 'staff_limit' ? t('staff.limit', { n: refusal.most }, refusal.most) : t('member.failed')
  } finally {
    busy.value = undefined
  }
}

const again = (one: StaffMember) => work(one, async () => (invited.value = await api.inviteAgain(one.id)))
const turn = (one: StaffMember) => work(one, () => api.turn(one.id, one.state === 'off'))

const chosen = ref<StaffMember>()
const asking = ref(false)
function ask(one: StaffMember) {
  invited.value = undefined
  if (one.state === 'off') return turn(one)
  error.value = undefined
  chosen.value = one
  asking.value = true
}
</script>

<style scoped>
li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  padding: 11px 0;
  border-bottom: 1px solid var(--vb-line);
  font-size: 16px;
  line-height: 1.45;
}

.who {
  flex: 1 1 200px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.who > span:not([class]) {
  color: var(--vb-quiet);
}

.buttons {
  display: flex;
  flex-wrap: wrap;
}

strong {
  font-weight: 600;
}

p {
  margin: 0;
  font-size: 16px;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
