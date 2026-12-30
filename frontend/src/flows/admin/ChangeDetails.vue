<!-- The first step of a new centre again, later -->
<template>
  <PageHeader :title="t('centres.changeDetails')" :subtitle="centre?.name" :back="{ title: t('centres.backToCentre'), to: `/admin/tenants/${id}` }" />
  <div class="vb-page narrow">
    <PageState v-if="!centre" :failed="failed" @retry="refetch" />
    <SavingForm v-else-if="values" v-slot="{ tried }" :right="!wrongFields(values).size" :send="send">
      <CentreFields v-model="values" :tried="tried" :knows-address="centre.address !== undefined" />
    </SavingForm>
  </div>
</template>

<script lang="ts" setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { centresApi } from '@/api/centres'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SavingForm from '@/flows/settings/SavingForm.vue'
import type { Tenant } from '@/types'
import CentreFields from './CentreFields.vue'
import { centreToSend, valuesOf, wrongFields, type CentreValues } from './centreForm'
import { useCentre, useRefreshCentres } from './useCentres'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const router = useRouter()
const { centre, failed, refetch } = useCentre(() => props.id)
const refresh = useRefreshCentres()

const values = ref<CentreValues>()
watch(centre, (one) => (values.value ??= one && valuesOf(one)), { immediate: true })

async function send() {
  const changes = Object.entries(centreToSend(values.value!)).filter(
    ([name, value]) => value !== (centre.value![name as keyof Tenant] ?? ''),
  )
  if (changes.length) await centresApi.update(props.id, Object.fromEntries(changes))
  await refresh()
  await router.push({ path: `/admin/tenants/${props.id}`, state: { done: t('settings.saved') } })
}
</script>

<style scoped>
.narrow {
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: 760px;
}
</style>
