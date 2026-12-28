<!-- C11 -->
<template>
  <PageHeader :title="t('payments.prices')" :subtitle="t('setup.pricesText')" :back="{ title: t('payments.back'), to: '/payments' }" />
  <form class="vb-page page" novalidate @submit.prevent="save">
    <PageState v-if="!plans" :failed="isError" @retry="refetch" />
    <template v-else>
      <StaffTable :heads="heads">
        <StaffRow v-for="plan in plans" :key="plan.id">
          <th scope="row" role="rowheader" class="line">{{ plan.name }}</th>
          <td role="cell" class="line">{{ words.months(plan.duration_months) }}</td>
          <td v-if="knowsInterests" role="cell">{{ words.interests(plan.max_interests) }}</td>
          <td role="cell" :data-head="t('payments.standardPrice')">{{ rupees(plan.base_price_inr) }}</td>
          <td v-if="mayChange" role="cell" class="end">
            <div class="price">
              <span aria-hidden="true">₹</span>
              <input
                v-model="typed[plan.id]"
                inputmode="decimal"
                maxlength="10"
                autocomplete="off"
                :placeholder="plain(plan.base_price_inr)"
                :aria-label="`${t('payments.yours')}: ${plan.name}`"
                :aria-invalid="tried && !isRight(typed[plan.id])"
              />
            </div>
          </td>
        </StaffRow>
      </StaffTable>
      <template v-if="mayChange">
        <p>{{ t('payments.emptyIsStandard') }}</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <p v-if="saved" class="saved" role="status">{{ t('payments.saved') }}</p>
        <div><v-btn type="submit" color="primary" :loading="busy">{{ t('payments.save') }}</v-btn></div>
      </template>
      <InfoPanel v-else><p>{{ t('payments.fixed') }}</p></InfoPanel>
    </template>
  </form>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useQueryClient } from '@tanstack/vue-query'
import { membershipApi } from '@/api/membership_plans'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import type { TenantPlan } from '@/types'
import { rupees, usePlanWords } from './useMoney'
import { usePlans } from './usePlans'

const { t } = useI18n()
const words = usePlanWords()
const queries = useQueryClient()
const { data: plans, isError, refetch } = usePlans()

// An older server says neither. There, saving tells whether it is allowed.
const knowsInterests = computed(() => plans.value?.some((plan) => plan.max_interests !== undefined))
const mayChange = computed(() => plans.value?.every((plan) => plan.may_set_price !== false))
const heads = computed(() => [
  t('plan.plan'),
  t('payments.length'),
  ...(knowsInterests.value ? [t('nav.interests')] : []),
  t('payments.standardPrice'),
  ...(mayChange.value ? [t('payments.yours')] : []),
])

/** "1800", as a person would type it. */
const plain = (amount: number | string) => String(Number(amount))
const own = (plan: TenantPlan) => (plan.has_override ? plain(plan.effective_price_inr) : '')
const clean = (text = '') => text.replace(/[\s,₹]/g, '')
const isRight = (text?: string) => /^(\d{1,7}(\.\d{1,2})?)?$/.test(clean(text))

const typed = ref<Record<string, string>>({})
watch(
  plans,
  (list) => (typed.value = Object.fromEntries((list ?? []).map((plan) => [plan.id, own(plan)]))),
  { immediate: true },
)

const tried = ref(false)
const busy = ref(false)
const saved = ref(false)
const error = ref<string>()

async function save() {
  tried.value = true
  saved.value = false
  error.value = undefined
  if (!Object.values(typed.value).every(isRight)) {
    error.value = t('payments.priceWrong')
    return
  }
  busy.value = true
  try {
    for (const plan of plans.value!) {
      const price = clean(typed.value[plan.id])
      if (price === own(plan)) continue
      await membershipApi.setPrice(plan.id, price || plain(plan.base_price_inr), price !== '')
    }
    saved.value = true
  } catch (e: any) {
    error.value = t(e?.response?.status === 403 ? 'payments.fixed' : 'member.failed')
  } finally {
    // Some may have been saved before one failed.
    if (saved.value) await refetch()
    void queries.invalidateQueries({ queryKey: ['today'] })
    busy.value = false
  }
}
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.price {
  display: flex;
  align-items: center;
  gap: 4px;
  width: 140px;
  min-height: 46px;
  padding: 0 12px;
  border: 1.5px solid #8c9bb1;
  border-radius: 10px;
  font-size: 17px;
  font-weight: 600;
}

.price:focus-within {
  outline: 2px solid var(--vb-blue);
}

.price:has([aria-invalid='true']) {
  border-color: var(--vb-rose);
}

input {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  border: 0;
  outline: 0;
  background: none;
  color: inherit;
  font: inherit;
}

input::placeholder {
  color: var(--vb-quiet);
  font-weight: 400;
  opacity: 1;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}

.saved {
  color: var(--vb-green);
  font-weight: 600;
}
</style>
