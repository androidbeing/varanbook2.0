<!-- A07 -->
<template>
  <PageHeader :title="t('nav.activity')" :subtitle="t('activity.text')" />
  <div class="vb-page page">
    <InfoPanel v-if="data === null"><p>{{ t('activity.old') }}</p></InfoPanel>
    <template v-else>
      <div class="filters">
        <SelectField v-model="centre" :label="t('centres.centre')" :placeholder="t('activity.allCentres')" :options="options" />
        <ChoiceChips v-model="days" :label="t('activity.when')" :options="periods" />
      </div>
      <PageState v-if="!data" :failed="isError" @retry="refetch" />
      <InfoPanel v-else-if="!data.items.length" :title="t('activity.none')"><p>{{ t('activity.noneText') }}</p></InfoPanel>
      <StaffTable v-else :heads="[t('activity.when'), t('today.who'), t('centres.centre'), t('activity.what')]">
        <StaffRow v-for="item in data.items" :key="item.id">
          <th scope="row" role="rowheader" class="line">{{ dates.moment(item.at) }}</th>
          <td role="cell">{{ item.by_id === auth.user?.id ? t('activity.you') : (item.by_name ?? t('today.gone')) }}</td>
          <td role="cell">
            <router-link v-if="names.has(item.centre_id!)" class="vb-link" :to="`/admin/tenants/${item.centre_id}`">{{ names.get(item.centre_id!) }}</router-link>
            <template v-else>–</template>
          </td>
          <td role="cell" class="line">{{ words(item) }}</td>
        </StaffRow>
      </StaffTable>
      <PageButtons v-if="data" v-model="page" :pages="data.pages" :label="t('nav.activity')" />
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { activityApi } from '@/api/activity'
import ChoiceChips from '@/design/ChoiceChips.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageButtons from '@/design/PageButtons.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SelectField from '@/design/SelectField.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import { useDates } from '@/design/useDates'
import { useAuthStore } from '@/stores/auth'
import type { Activity } from '@/types'
import { useCentres } from './useCentres'

const { t, te } = useI18n()
const dates = useDates()
const auth = useAuthStore()
const { data: centres } = useCentres()
const names = computed(() => new Map(centres.value?.map((one) => [one.id, one.name])))
const options = computed(() => [...names.value].map(([value, title]) => ({ value, title })))

const centre = ref<string | null>(null)
const days = ref('7')
const periods = computed(() =>
  [7, 30, 90].map((n) => ({ value: String(n), title: t('activity.last', { n }) })),
)
const page = ref(1)
watch([centre, days], () => (page.value = 1))
const { data, isError, refetch } = useQuery({
  queryKey: ['activity', page, days, centre],
  queryFn: () =>
    activityApi.list({ page: page.value, days: Number(days.value), centre_id: centre.value ?? undefined }),
  placeholderData: keepPreviousData,
  staleTime: 0,
})

/** A newer server may know more actions than this page. */
function words({ action, about }: Activity): string {
  const key = `activity.did.${action.replace('.', '_')}`
  if (!te(key)) return action
  if (action === 'centre.turned_off' && about.reason) return `${t(key)}: ${about.reason}`
  return t(key, { ...about, package: about.plan ? t(`centres.package.${about.plan}`) : '' })
}
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 16px 24px;
}

.filters > :first-child {
  flex: 0 1 340px;
}
</style>
