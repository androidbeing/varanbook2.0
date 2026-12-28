<!-- The payments that the staff have to look for, the longest waiting first. -->
<template>
  <InfoPanel v-if="!claims.total" :title="t('payments.none')"><p>{{ t('payments.noneText') }}</p></InfoPanel>
  <template v-else>
    <StaffTable :heads="[t('payments.member'), t('plan.plan'), t('plan.amount'), t('plan.reference'), t('payments.sent'), t('today.action')]">
      <StaffRow v-for="claim in claims.items" :key="claim.id">
        <th scope="row" role="rowheader" class="line">{{ claim.member_name ?? t('today.gone') }}</th>
        <td role="cell" class="line">{{ words.named(claim.plan_name, claim.duration_months) }}</td>
        <td role="cell">{{ rupees(claim.price_inr) }}</td>
        <td role="cell" class="reference">{{ claim.reference ?? t('payments.onlyScreenshot') }}</td>
        <td role="cell"><StatusTag :kind="isLate(claim.created_at) ? 'late' : 'blue'">{{ since(claim.created_at) }}</StatusTag></td>
        <td role="cell" class="end">
          <v-btn
            :to="`/payments/${claim.id}`"
            :variant="isLate(claim.created_at) ? 'flat' : 'outlined'"
            color="primary"
            :aria-label="`${t('payments.check')}: ${claim.member_name ?? t('today.gone')}`"
          >
            {{ t('payments.check') }}
          </v-btn>
        </td>
      </StaffRow>
    </StaffTable>
    <PageButtons v-model="page" :pages="claims.pages" :label="t('nav.payments')" />
  </template>
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'
import InfoPanel from '@/design/InfoPanel.vue'
import PageButtons from '@/design/PageButtons.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import StatusTag from '@/design/StatusTag.vue'
import { isLate, useDates } from '@/design/useDates'
import type { PaginatedResponse, PaymentRow } from '@/types'
import { rupees, usePlanWords } from './useMoney'

defineProps<{ claims: PaginatedResponse<PaymentRow> }>()
const page = defineModel<number>({ required: true })
const { t } = useI18n()
const { since } = useDates()
const words = usePlanWords()
</script>

<style scoped>
.reference {
  overflow-wrap: anywhere;
}
</style>
