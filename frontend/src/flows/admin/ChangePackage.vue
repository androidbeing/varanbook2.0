<!-- A09, for a centre that exists -->
<template>
  <PageHeader :title="t('centres.changePackage')" :subtitle="centre?.name" :back="{ title: t('centres.backToCentre'), to: `/admin/tenants/${id}` }" />
  <div class="vb-page narrow">
    <PageState v-if="!centre" :failed="failed" @retry="refetch" />
    <SavingForm v-else-if="values" v-slot="{ tried }" :right="!wrongLimits(values).size" :send="send">
      <PackageFields v-model="values" :tried="tried" />
      <InfoPanel v-if="Number(values.members) < centre.active_members_count">
        <p>{{ t('centres.lower', { n: centre.active_members_count }) }}</p>
      </InfoPanel>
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
import InfoPanel from '@/design/InfoPanel.vue'
import SavingForm from '@/flows/settings/SavingForm.vue'
import { packageOf, packageToSend, wrongLimits, type PackageValues } from './centreForm'
import PackageFields from './PackageFields.vue'
import { useCentre, useRefreshCentres } from './useCentres'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const router = useRouter()
const { centre, failed, refetch } = useCentre(() => props.id)
const refresh = useRefreshCentres()

const values = ref<PackageValues>()
watch(centre, (one) => (values.value ??= one && packageOf(one)), { immediate: true })

async function send() {
  await centresApi.update(props.id, packageToSend(values.value!))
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
