<!-- C03 -->
<template>
  <PageHeader
    :title="t('members.title')"
    :subtitle="data ? t('members.people', { n: data.total }, data.total) : undefined"
  >
    <v-btn to="/members/import">{{ t('members.import') }}</v-btn>
    <v-btn to="/members/add"><AppIcon name="plus" :size="20" class="mr-2" />{{ t('today.addMember') }}</v-btn>
  </PageHeader>
  <div class="vb-page page">
    <TextField
      v-model="typed"
      class="search"
      type="search"
      :label="t('members.search')"
      :placeholder="t('members.searchFor')"
      maxlength="100"
      autocomplete="off"
    />
    <ChoiceChips v-model="show" :label="t('members.show')" :options="filters" />

    <PageState v-if="isPending || isError" :failed="isError" @retry="refetch" />
    <InfoPanel v-else-if="!data?.items.length" :title="t('members.nobody')">
      <p>{{ t('members.nobodyText') }}</p>
    </InfoPanel>
    <template v-else>
      <StaffTable :heads="heads">
        <StaffRow v-for="row in data.items" :key="row.profile_id">
          <th scope="row" role="rowheader" class="line">
            <router-link class="vb-link" :to="`/members/${row.profile_id}`">
              {{ nameAndAge(row.name, row.date_of_birth) }}
            </router-link>
          </th>
          <td role="cell" :class="{ line: row.city }">{{ row.city }}</td>
          <td role="cell"><StatusTag :kind="TAGS[row.status]">{{ t(`members.status.${row.status}`) }}</StatusTag></td>
          <td v-if="knowsPlans" role="cell">{{ planOf(row) }}</td>
          <td role="cell" class="end">{{ day(row.created_at) }}</td>
        </StaffRow>
      </StaffTable>
      <nav v-if="data.pages > 1" :aria-label="t('members.title')">
        <v-btn variant="outlined" color="primary" :disabled="page === 1" @click="page--">{{ t('members.before') }}</v-btn>
        <span>{{ t('members.page', { page, pages: data.pages }) }}</span>
        <v-btn variant="outlined" color="primary" :disabled="page >= data.pages" @click="page++">{{ t('members.after') }}</v-btn>
      </nav>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import AppIcon from '@/design/AppIcon.vue'
import ChoiceChips from '@/design/ChoiceChips.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import StatusTag from '@/design/StatusTag.vue'
import TextField from '@/design/TextField.vue'
import { nameAndAge, useDates } from '@/design/useDates'
import type { MemberRow } from '@/types'
import { TAGS } from './tags'

const SHOWN = ['all', 'pending', 'active', 'suspended', 'declined', 'matched', 'noPlan'] as const
type Shown = (typeof SHOWN)[number]

const { t } = useI18n()
const { day } = useDates()
const route = useRoute()
const router = useRouter()

// The address keeps what was asked, so that "back" from a member returns to it.
const show = ref<Shown>(SHOWN.find((s) => s === route.query.show) ?? 'all')
const search = ref(String(route.query.search ?? ''))
const page = ref(Math.max(1, Number(route.query.page) || 1))
const typed = ref(search.value)

let timer: ReturnType<typeof setTimeout>
watch(typed, (text) => {
  clearTimeout(timer)
  timer = setTimeout(() => (search.value = (text ?? '').trim()), 400)
})
onBeforeUnmount(() => clearTimeout(timer))

watch([show, search], () => (page.value = 1))
watch([show, search, page], () => {
  const query = {
    ...(show.value !== 'all' && { show: show.value }),
    ...(search.value && { search: search.value }),
    ...(page.value > 1 && { page: String(page.value) }),
  }
  void router.replace({ query })
})

const { data, isPending, isError, refetch } = useQuery({
  queryKey: ['members', show, search, page],
  queryFn: () =>
    centreApi.members({
      status: show.value === 'all' || show.value === 'noPlan' ? undefined : show.value,
      plan: show.value === 'noPlan' ? 'none' : undefined,
      search: search.value || undefined,
      page: page.value,
    }),
  placeholderData: keepPreviousData,
  staleTime: 0,
})

// An older server does not send the plans.
const knowsPlans = computed(() => data.value?.items.some((row) => row.plan !== undefined) ?? true)
const filters = computed(() =>
  SHOWN.filter((s) => s !== 'noPlan' || knowsPlans.value).map((value) => ({
    value,
    title: ['all', 'noPlan'].includes(value) ? t(`members.${value}`) : t(`members.status.${value}`),
  })),
)
const heads = computed(() =>
  ['name', 'livesIn', 'profile', ...(knowsPlans.value ? ['plan'] : []), 'joined'].map((name) =>
    t(`members.${name}`),
  ),
)

function planOf({ plan }: MemberRow): string {
  if (!plan) return t('members.none')
  return plan.status === 'active' ? plan.name : t('members.ended')
}
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.search {
  max-width: 480px;
}

nav {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  font-size: 16px;
}
</style>
