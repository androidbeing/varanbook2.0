<!-- C09: what members say they paid, and everyone's plans. -->
<template>
  <PageHeader :title="t('nav.payments')">
    <v-btn to="/payments/prices">{{ t('payments.prices') }}</v-btn>
    <v-btn to="/payments/cash"><AppIcon name="plus" :size="20" class="mr-2" />{{ t('payments.cash') }}</v-btn>
  </PageHeader>
  <div class="vb-page page">
    <p v-if="done" class="done" role="status"><AppIcon name="check" :size="20" />{{ done }}</p>
    <PageState v-if="claims.isPending.value || claims.isError.value" :failed="claims.isError.value" @retry="claims.refetch()" />
    <template v-else>
      <TabBar v-model="show" :label="t('payments.show')" :options="tabs" />
      <div class="panel" role="tabpanel" :aria-labelledby="`tab-${show}`">
        <WaitingPayments v-if="show === 'waiting'" v-model="page" :claims="claims.data.value!" />
        <MemberPlans v-else :key="show" :status="show" :is-old="isOld" />
      </div>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import { paymentsApi } from '@/api/payments'
import AppIcon from '@/design/AppIcon.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import TabBar from '@/design/TabBar.vue'
import MemberPlans from './MemberPlans.vue'
import WaitingPayments from './WaitingPayments.vue'

const TABS = ['waiting', 'active', 'ending', 'ended'] as const
type Shown = (typeof TABS)[number]

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const page = ref(1)
const claims = useQuery({
  queryKey: ['payments', 'waiting', page],
  queryFn: () => paymentsApi.waiting(page.value),
  placeholderData: keepPreviousData,
  staleTime: 0,
})
const { data: today } = useQuery({ queryKey: ['today'], queryFn: () => centreApi.today(), staleTime: 0 })

/** It takes no payments, and does not know which plans end soon. */
const isOld = computed(() => claims.data.value === null)
const known = computed(() => TABS.filter((tab) => !isOld.value || tab === 'active' || tab === 'ended'))
const show = computed<Shown>({
  get: () => known.value.find((tab) => tab === route.query.show) ?? known.value[0],
  set: (tab) => void router.replace({ query: { show: tab } }),
})
const counts = computed(() => ({
  waiting: claims.data.value?.total,
  ending: today.value?.plans_ending,
  active: undefined,
  ended: undefined,
}))
const tabs = computed(() =>
  known.value.map((value) => ({
    value,
    title: [t(`payments.tab.${value}`), counts.value[value] || ''].join(' ').trim(),
  })),
)

// Said by the page where the last payment was settled.
const done: string | undefined = history.state?.done
</script>

<style scoped>
.page,
.panel {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.done {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: var(--vb-green);
  font-size: 16px;
  font-weight: 600;
}

.done svg {
  flex: none;
}
</style>
