<!-- A06 -->
<template>
  <PageHeader :title="t('plans.title')" :subtitle="t('plans.text')">
    <v-btn v-if="free.length" to="/admin/plans/new"><AppIcon name="plus" :size="20" class="mr-2" />{{ t('plans.new') }}</v-btn>
  </PageHeader>
  <div class="vb-page page">
    <p v-if="done" class="done" role="status"><AppIcon name="check" :size="20" />{{ done }}</p>
    <PageState v-if="!plans" :failed="isError" @retry="refetch" />
    <InfoPanel v-else-if="!plans.length" :title="t('plans.none')"><p>{{ t('plans.noneText') }}</p></InfoPanel>
    <template v-else>
      <StaffTable :heads="heads">
        <StaffRow v-for="plan in plans" :key="plan.id">
          <th scope="row" role="rowheader" class="line">{{ plan.name }}</th>
          <td role="cell">{{ words.months(plan.duration_months) }}</td>
          <td v-if="knowsInterests" role="cell">{{ words.interests(plan.max_interests) }}</td>
          <td role="cell">{{ rupees(plan.base_price_inr) }}</td>
          <td role="cell"><StatusTag :kind="plan.is_active ? 'good' : 'plain'">{{ t(plan.is_active ? 'plans.offered' : 'plans.stopped') }}</StatusTag></td>
          <td role="cell" class="end">
            <v-btn variant="outlined" color="primary" :to="`/admin/plans/${plan.id}`" :aria-label="`${t('plans.change')}: ${plan.name}`">{{ t('plans.change') }}</v-btn>
          </td>
        </StaffRow>
      </StaffTable>
      <p v-if="!free.length">{{ t('plans.allLengths') }}</p>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import StatusTag from '@/design/StatusTag.vue'
import { rupees, usePlanWords } from '@/flows/payments/useMoney'
import { usePlanTemplates } from './usePlanTemplates'

const { t } = useI18n()
const words = usePlanWords()
const { plans, isError, refetch, free, knowsInterests } = usePlanTemplates()
const heads = computed(() => [
  t('plan.plan'),
  t('payments.length'),
  ...(knowsInterests.value ? [t('nav.interests')] : []),
  t('payments.standardPrice'),
  t('centres.status'),
  t('today.action'),
])

// Said by the page where a plan was saved.
const done: string | undefined = history.state?.done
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
}

.done {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--vb-green);
  font-weight: 600;
}
</style>
