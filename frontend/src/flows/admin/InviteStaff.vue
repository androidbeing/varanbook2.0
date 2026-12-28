<!-- A04, for a centre that exists -->
<template>
  <PageHeader :title="t('staff.invite')" :subtitle="centre?.name" :back="{ title: t('centres.backToCentre'), to: `/admin/tenants/${id}` }" />
  <div class="vb-page narrow">
    <PageState v-if="!centre" :failed="failed" @retry="refetch" />
    <InvitedPanel v-else-if="invited" :invited="invited" :centre="centre.name" />
    <InviteForm v-else :button="t('staff.make')" :send="(person) => staffApi(id).invite(person)" @invited="show" />
  </div>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { staffApi, type Invited } from '@/api/staff'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import InvitedPanel from '@/flows/staff/InvitedPanel.vue'
import InviteForm from '@/flows/staff/InviteForm.vue'
import { useCentre, useRefreshCentres } from './useCentres'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const { centre, failed, refetch } = useCentre(() => props.id)
const refresh = useRefreshCentres()

const invited = ref<Invited>()
function show(person: Invited) {
  invited.value = person
  void refresh()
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
