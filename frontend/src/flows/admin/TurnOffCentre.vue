<!-- A08 -->
<template>
  <PageHeader :title="t('centres.turnOffAsk')" :subtitle="centre?.name" :back="{ title: t('centres.backToCentre'), to: `/admin/tenants/${id}` }" />
  <div class="vb-page narrow">
    <PageState v-if="!centre" :failed="failed" @retry="refetch" />
    <template v-else>
      <InfoPanel late :title="what"><p>{{ t('centres.nothingDeleted') }}</p></InfoPanel>
      <template v-if="canSignOut">
        <TextArea v-model="reason" :label="t('centres.reason')" :maxlength="300" />
      </template>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <div class="buttons">
        <v-btn color="primary" :to="`/admin/tenants/${id}`">{{ t('centres.keepOn') }}</v-btn>
        <v-btn variant="outlined" color="error" :loading="busy" @click="turnOff">{{ t('centres.turnOff') }}</v-btn>
      </div>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { centresApi } from '@/api/centres'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import TextArea from '@/design/TextArea.vue'
import { useCentre, useRefreshCentres } from './useCentres'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const router = useRouter()
const { centre, failed, refetch } = useCentre(() => props.id)
const refresh = useRefreshCentres()

// An older server lets people sign in all the same.
const canSignOut = computed(() => centre.value!.turned_off_reason !== undefined)
const what = computed(() => {
  if (!canSignOut.value) return t('centres.noJoining')
  const { active_members_count: members, staff_count: staff = 0 } = centre.value!
  return t('centres.noSignIn', {
    members: t('centres.members', { n: members }, members),
    staff: t('centres.staff', { n: staff }, staff),
  })
})

const reason = ref('')
const busy = ref(false)
const error = ref<string>()
async function turnOff() {
  busy.value = true
  error.value = undefined
  try {
    await centresApi.update(props.id, {
      is_active: false,
      turned_off_reason: reason.value.trim() || undefined,
    })
    await refresh()
    await router.push(`/admin/tenants/${props.id}`)
  } catch {
    error.value = t('member.failed')
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.narrow {
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: 760px;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.error {
  margin: 0;
  color: var(--vb-rose);
  font-size: 16px;
  font-weight: 600;
}
</style>
