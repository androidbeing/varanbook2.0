<!-- M23 and W05: the plan, and a payment that the centre still checks. Without either, W03. -->
<template>
  <PageHeader v-if="isLoading || failed" :title="t('plan.mine')" />
  <div v-if="isLoading || failed" class="vb-page"><PageState :failed="failed" @retry="retry" /></div>
  <ChoosePlan v-else-if="!plan && !waiting" />
  <template v-else>
    <PageHeader :title="t(waiting ? 'plan.sent' : 'plan.mine')" />
    <div class="vb-page page">
      <template v-if="waiting">
        <div class="clock"><AppIcon name="clock" :size="40" /></div>
        <p>{{ t('plan.sentText', { centre: centre?.tenant_name ?? t('sent.yourCentre') }) }}</p>
        <FactList :facts="facts" />
        <h2 v-if="plan">{{ t('plan.present') }}</h2>
      </template>
      <RefusedNotice v-else />

      <InfoPanel v-if="plan" class="plan">
        <div class="name">
          <h2>{{ words.named(plan.plan_name, plan.duration_months) }}</h2>
          <StatusTag kind="good">{{ t('plan.active') }}</StatusTag>
        </div>
        <p>{{ t('plan.endsOn', { date: day(plan.expires_at) }) }}</p>
        <template v-if="allowed">
          <v-progress-linear :model-value="(used / allowed) * 100" color="primary" height="10" rounded aria-hidden="true" />
          <p>{{ t('plan.used', { used, allowed }, allowed) }}</p>
        </template>
        <p v-else-if="allowed === null">{{ t('plan.noLimit') }}</p>
      </InfoPanel>

      <p v-if="plan && !waiting">{{ t('plan.manages') }}</p>
      <div class="vb-pair">
        <v-btn v-if="waiting" color="primary" to="/home">{{ t('sent.home') }}</v-btn>
        <v-btn v-else-if="!isOldServer" color="primary" to="/membership/plans">{{ t('plan.renew') }}</v-btn>
        <ContactCentre />
      </div>
    </div>
  </template>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { membershipApi } from '@/api/membership_plans'
import AppIcon from '@/design/AppIcon.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StatusTag from '@/design/StatusTag.vue'
import { useDates } from '@/design/useDates'
import { useCentre } from '@/flows/matches/useCentre'
import ChoosePlan from './ChoosePlan.vue'
import ContactCentre from './ContactCentre.vue'
import RefusedNotice from './RefusedNotice.vue'
import { rupees, usePlanWords } from './useMoney'
import { usePayments } from './usePayments'

const { t } = useI18n()
const { day } = useDates()
const words = usePlanWords()
const centre = useCentre()
const payments = usePayments()
const { waiting, isOldServer } = payments
const own = useQuery({ queryKey: ['my-plan'], queryFn: membershipApi.mySubscription, staleTime: 0 })

const plan = own.data
const isLoading = computed(() => own.isPending.value || payments.isPending.value)
const failed = computed(() => own.isError.value || payments.isError.value)
const retry = () => Promise.all([own.refetch(), payments.refetch()])

const used = computed(() => plan.value?.interests_used ?? 0)
const allowed = computed(() => plan.value?.interests_allowed)
const facts = computed(() => {
  const { plan_name, duration_months, price_inr, reference, has_proof } = waiting.value!
  return [
    { name: t('plan.plan'), value: words.named(plan_name, duration_months) },
    { name: t('plan.amount'), value: rupees(price_inr) },
    { name: t('plan.reference'), value: reference },
    { name: t('plan.screenshot'), value: has_proof ? t('plan.added') : null },
  ]
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 20px;
  max-width: 620px;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.clock {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 88px;
  height: 88px;
  border-radius: 44px;
  background: var(--vb-pale);
  color: var(--vb-blue);
}

.name {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
</style>
