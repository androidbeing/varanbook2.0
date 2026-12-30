<!-- A02 -->
<template>
  <PageHeader :title="t('nav.centres')" :subtitle="centres && t('centres.number', { n: centres.length }, centres.length)">
    <v-btn to="/admin/tenants/new"><AppIcon name="plus" :size="20" class="mr-2" />{{ t('centres.new') }}</v-btn>
  </PageHeader>
  <div class="vb-page page">
    <PageState v-if="!centres" :failed="isError" @retry="refetch" />
    <template v-else>
      <TextField v-model="search" class="search" :label="t('members.search')" :placeholder="t('centres.searchFor')" type="search" />
      <ChoiceChips v-model="show" :label="t('members.show')" :options="filters" />
      <StaffTable v-if="shown.length" :heads="heads">
        <StaffRow v-for="centre in onPage" :key="centre.id">
          <th scope="row" role="rowheader" class="line">
            <router-link class="vb-link" :to="`/admin/tenants/${centre.id}`">{{ centre.name }}</router-link>
          </th>
          <td role="cell">{{ centre.contact_person }}</td>
          <td role="cell" :data-head="t('members.title')">
            {{ t('centres.of', { n: centre.active_members_count, most: centre.max_users }) }}
          </td>
          <td role="cell">{{ t(`centres.package.${centre.plan}`) }}</td>
          <td role="cell"><CentreStatus :centre="centre" /></td>
        </StaffRow>
      </StaffTable>
      <InfoPanel v-else :title="t('centres.nothing')"><p>{{ t(centres.length ? 'members.nobodyText' : 'centres.nothingText') }}</p></InfoPanel>
      <PageButtons v-model="page" :pages="pages" :label="t('nav.centres')" />
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppIcon from '@/design/AppIcon.vue'
import ChoiceChips from '@/design/ChoiceChips.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageButtons from '@/design/PageButtons.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import TextField from '@/design/TextField.vue'
import CentreStatus from './CentreStatus.vue'
import { stateOf, useCentres, type CentreState } from './useCentres'

const SIZE = 20

const { t } = useI18n()
const { data: centres, isError, refetch } = useCentres()

const search = ref('')
const show = ref<CentreState | 'all'>('all')
const filters = computed(() => [
  { value: 'all' as const, title: t('members.all') },
  ...(['active', 'setup', 'off'] as const).map((value) => ({ value, title: t(`centres.state.${value}`) })),
])
const heads = computed(() => [
  t('centres.centre'),
  t('centres.contact'),
  t('members.title'),
  t('centres.packageName'),
  t('centres.status'),
])

const shown = computed(() => {
  const words = search.value.trim().toLowerCase()
  const digits = words.replace(/[\s\-+()]/g, '')
  return (centres.value ?? [])
    .filter((one) => show.value === 'all' || stateOf(one) === show.value)
    .filter(
      (one) =>
        [one.name, one.slug, one.contact_person ?? ''].some((text) => text.toLowerCase().includes(words)) ||
        (/^\d+$/.test(digits) && one.contact_number?.includes(digits)),
    )
    .sort((a, b) => a.name.localeCompare(b.name))
})
const page = ref(1)
const pages = computed(() => Math.max(1, Math.ceil(shown.value.length / SIZE)))
const onPage = computed(() => shown.value.slice((page.value - 1) * SIZE, page.value * SIZE))
watch([search, show], () => (page.value = 1))
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
</style>
