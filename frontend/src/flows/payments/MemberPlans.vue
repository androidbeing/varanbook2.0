<!-- The members' plans in one state. -->
<template>
  <TextField
    v-if="status !== 'ending'"
    v-model="typed"
    class="search"
    type="search"
    :label="t('members.search')"
    :placeholder="t('payments.searchFor')"
    maxlength="100"
    autocomplete="off"
  />
  <PageState v-if="isPending || isError" :failed="isError" @retry="refetch" />
  <InfoPanel v-else-if="!data?.items.length" :title="t('payments.noPlans')" />
  <template v-else>
    <StaffTable :heads="heads">
      <StaffRow v-for="plan in data.items" :key="plan.id">
        <th scope="row" role="rowheader" class="line">
          <router-link v-if="plan.profile_id" class="vb-link" :to="`/members/${plan.profile_id}`">{{ plan.member_name }}</router-link>
          <template v-else>{{ plan.member_name ?? t('today.gone') }}</template>
        </th>
        <td role="cell" class="line">{{ words.named(plan.plan_name, plan.duration_months) }}</td>
        <td role="cell">{{ rupees(plan.price_paid_inr) }}</td>
        <td role="cell" :data-head="plan.status === 'active' ? t('member.ends') : undefined">{{ plan.status === 'active' ? day(plan.expires_at) : t(`member.planStatus.${plan.status}`, { date: day(plan.expires_at) }) }}</td>
        <td v-if="status !== 'ended'" role="cell" class="end">
          <v-btn variant="text" color="error" :aria-label="`${t('payments.end')}: ${plan.member_name ?? ''}`" @click="open(plan)">
            {{ t('payments.end') }}
          </v-btn>
        </td>
      </StaffRow>
    </StaffTable>
    <PageButtons v-model="page" :pages="data.pages" :label="t('nav.payments')" />
  </template>

  <AskDialog
    v-model="asking"
    serious
    :title="t('payments.endTitle', { name: chosen?.member_name ?? '', plan: chosen?.plan_name ?? '' })"
    :text="t('payments.endText')"
    :button="t('payments.end')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @confirm="end"
  />
</template>

<script lang="ts" setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { membershipApi } from '@/api/membership_plans'
import { paymentsApi, type PlansShown } from '@/api/payments'
import AskDialog from '@/design/AskDialog.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageButtons from '@/design/PageButtons.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import TextField from '@/design/TextField.vue'
import { useDates } from '@/design/useDates'
import type { Subscription } from '@/types'
import { rupees, usePlanWords } from './useMoney'
import { useRefreshPayments } from './useRefreshPayments'

const props = defineProps<{ status: PlansShown; isOld: boolean }>()
const { t } = useI18n()
const { day } = useDates()
const words = usePlanWords()
const refresh = useRefreshPayments()

const page = ref(1)
const typed = ref('')
const search = ref('')
let timer: ReturnType<typeof setTimeout>
watch(typed, (text) => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    search.value = (text ?? '').trim()
    page.value = 1
  }, 400)
})
onBeforeUnmount(() => clearTimeout(timer))

const { data, isPending, isError, refetch } = useQuery({
  queryKey: ['payments', props.status, search, page],
  queryFn: () =>
    paymentsApi.plans(props.status, { isOld: props.isOld, search: search.value || undefined, page: page.value }),
  placeholderData: keepPreviousData,
  staleTime: 0,
})
const heads = computed(() => [
  t('payments.member'),
  t('plan.plan'),
  t('plan.amount'),
  t('member.ends'),
  ...(props.status === 'ended' ? [] : [t('today.action')]),
])

const chosen = ref<Subscription>()
const asking = ref(false)
const busy = ref(false)
const failed = ref(false)

function open(plan: Subscription) {
  chosen.value = plan
  failed.value = false
  asking.value = true
}

async function end() {
  busy.value = true
  failed.value = false
  try {
    await membershipApi.cancelSubscription(chosen.value!.id)
    await refresh()
    asking.value = false
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.search {
  max-width: 480px;
}
</style>
