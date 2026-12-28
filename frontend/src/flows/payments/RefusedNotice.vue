<!-- The centre looked for the last payment, and did not find it. -->
<template>
  <InfoPanel v-if="refused" late :title="t('plan.refused')">
    <p>{{ t('plan.refusedText', { price: rupees(refused.price_inr), date: day(refused.created_at) }) }}</p>
    <p v-if="refused.reference">{{ t('plan.reference') }}: <strong>{{ refused.reference }}</strong></p>
    <div><ContactCentre /></div>
  </InfoPanel>
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'
import InfoPanel from '@/design/InfoPanel.vue'
import { useDates } from '@/design/useDates'
import ContactCentre from './ContactCentre.vue'
import { rupees } from './useMoney'
import { usePayments } from './usePayments'

const { t } = useI18n()
const { day } = useDates()
const { refused } = usePayments()
</script>
