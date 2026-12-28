<!-- C02: the work that waits, the longest first. A new centre sees C01 instead. -->
<template>
  <SetupPage v-if="today && isNew" :setup="today.setup" />
  <template v-else>
    <PageHeader :title="t('today.title')" :subtitle="date">
      <v-btn to="/members/add"><AppIcon name="plus" :size="20" class="mr-2" />{{ t('today.addMember') }}</v-btn>
      <template v-if="today" #below>
        <div class="counts">
          <router-link v-for="work in counts" :key="work.text" :to="work.to">
            <strong>{{ work.count }}</strong><span>{{ work.text }}</span>
          </router-link>
        </div>
      </template>
    </PageHeader>

    <div class="vb-page page">
      <p v-if="done" class="done" role="status"><AppIcon name="check" :size="20" />{{ done }}</p>
      <PageState v-if="isPending || isError" :failed="isError" @retry="refetch" />
      <template v-else>
        <template v-if="today?.longest.length">
          <h2>{{ t('today.longest') }}</h2>
          <StaffTable :heads="[t('today.who'), t('today.what'), t('today.waiting'), t('today.action')]">
            <StaffRow v-for="item in today.longest" :key="item.id">
              <th scope="row" role="rowheader" class="line">{{ item.name ?? t('today.gone') }}</th>
              <td role="cell" class="line">{{ t(`today.what_${item.kind}`) }}</td>
              <td role="cell"><WaitTag :since="item.since" /></td>
              <td role="cell" class="end">
                <v-btn
                  :to="places[item.kind].open(item.id)"
                  :variant="isLate(item.since) ? 'flat' : 'outlined'"
                  color="primary"
                  :aria-label="`${t(places[item.kind].button)}: ${item.name ?? t('today.gone')}`"
                >
                  {{ t(places[item.kind].button) }}
                </v-btn>
              </td>
            </StaffRow>
          </StaffTable>
        </template>
        <InfoPanel v-else :title="t('today.nothing')"><p>{{ t('today.nothingText') }}</p></InfoPanel>

        <InfoPanel v-if="today && steps < 5" :title="t('today.setup')">
          <p>{{ t('today.setupDone', { done: steps }) }}</p>
          <div><v-btn variant="outlined" color="primary" to="/centre-setup">{{ t('today.setupOpen') }}</v-btn></div>
        </InfoPanel>

        <section v-if="today" class="totals">
          <div>
            <span>{{ t('today.members') }}</span>
            <strong>{{ t('today.visible', { n: today.members.visible }) }}</strong>
            <span>{{ t('today.hidden', { n: today.members.hidden }) }}</span>
          </div>
          <div>
            <span>{{ t('today.newMembers') }}</span>
            <strong>{{ today.members.new_this_month }}</strong>
            <span>{{ t('today.thisMonth') }}</span>
          </div>
          <div>
            <span>{{ t('today.marriages') }}</span>
            <strong>{{ today.members.married }}</strong>
            <span>{{ t('today.soFar') }}</span>
          </div>
        </section>
      </template>
    </div>
  </template>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import { isLate, useDates } from '@/design/useDates'
import WaitTag from '@/design/WaitTag.vue'
import type { WaitingKind } from '@/types'
import SetupPage from './SetupPage.vue'

const { t } = useI18n()
const dates = useDates()
const date = computed(() => dates.today())

// Each kind of work leads to the page that settles it.
const places: Record<
  WaitingKind,
  { all: RouteLocationRaw; open: (id: string) => RouteLocationRaw; button: string }
> = {
  approval: {
    all: '/members?show=pending',
    open: (id) => `/members/${id}`,
    button: 'today.review',
  },
  payment: { all: '/payments', open: (id) => `/payments/${id}`, button: 'payments.check' },
  report: { all: '/reports', open: (id) => `/reports?open=${id}`, button: 'today.read' },
}

const { data, isPending, isError, refetch } = useQuery({
  queryKey: ['today'],
  queryFn: () => centreApi.today(),
  // Others in the centre decide too.
  staleTime: 0,
})

// A newer server may know more kinds of work than this page.
const today = computed(
  () =>
    data.value && {
      ...data.value,
      waiting: data.value.waiting.filter((work) => work.kind in places),
      longest: data.value.longest.filter((item) => item.kind in places),
    },
)
const counts = computed(() => [
  ...(today.value?.waiting ?? []).map((work) => ({
    count: work.count,
    text: t(`today.kind.${work.kind}`, work.count),
    to: places[work.kind].all,
  })),
  {
    count: today.value?.plans_ending ?? 0,
    text: t('today.plansEnding', today.value?.plans_ending ?? 0),
    to: '/payments?show=ending' as RouteLocationRaw,
  },
])
const steps = computed(() => Object.values(today.value?.setup ?? {}).filter(Boolean).length)
const isNew = computed(() => {
  const { members, waiting, setup } = today.value!
  const isEmpty = !Object.values(members).some(Boolean) && !waiting.some((work) => work.count)
  return isEmpty && !(setup.logo && setup.payment && setup.communities)
})

// Said by the page where the last decision was made.
const done: string | undefined = history.state?.done
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 16px;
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

.counts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 18px 20px;
}

.counts a {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 12px;
  border-top: 2px solid #8fb6e4;
  color: inherit;
  font-size: 16px;
  line-height: 1.4;
  text-decoration: none;
}

.counts a:hover {
  border-top-color: #ffffff;
}

.counts a:focus-visible {
  outline-color: #ffffff;
}

.counts strong {
  font-size: 40px;
  line-height: 1.1;
}

.totals {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 20px;
  padding: 18px 22px;
  border-radius: 16px;
  background: var(--vb-pale);
  font-size: 15px;
  line-height: 1.4;
}

.totals div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.totals span {
  color: var(--vb-quiet);
}

.totals strong {
  font-size: 22px;
  line-height: 1.3;
}
</style>
