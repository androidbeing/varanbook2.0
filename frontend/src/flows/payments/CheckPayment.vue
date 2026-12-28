<!-- C10 -->
<template>
  <PageHeader
    :title="claim ? t('payments.paid', { name, price: rupees(claim.price_inr) }) : t('nav.payments')"
    :subtitle="claim && t('payments.sentWhen', { time: since(claim.created_at) })"
    :back="{ title: t('payments.back'), to: '/payments' }"
  />
  <div class="vb-page">
    <PageState v-if="!claim" :failed="isError" :text="isGone ? t('payments.notFound') : undefined" @retry="refetch" />
    <SideBySide v-else>
      <template #first>
        <h2>{{ t('payments.screenshot') }}</h2>
        <a v-if="claim.proof_url" class="proof" :href="claim.proof_url" target="_blank" rel="noopener">
          <img :src="claim.proof_url" :alt="t('payments.openScreenshot')" />
        </a>
        <InfoPanel v-else><p>{{ t('payments.noScreenshot') }}</p></InfoPanel>
      </template>

      <InfoPanel v-if="claim.same_reference.length" late :title="t('payments.same')">
        <p v-for="(other, n) in claim.same_reference" :key="n">
          {{ t(`payments.sameLine.${other.status}`, { name: other.member_name ?? t('today.gone'), date: day(other.created_at) }) }}
        </p>
      </InfoPanel>
      <FactList :facts="facts" />
      <p v-if="claim.days_added">{{ t('payments.daysAdded', { n: claim.days_added }, claim.days_added) }}</p>
      <router-link v-if="claim.profile_id" class="vb-link" :to="`/members/${claim.profile_id}`">{{ t('payments.openMember', { name }) }}</router-link>

      <template v-if="claim.status === 'waiting'">
        <TextArea v-model="note" :label="t('payments.note')" :placeholder="t('payments.noteText')" :maxlength="500" />
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <div class="vb-pair">
          <v-btn variant="outlined" color="primary" :disabled="busy" @click="refusing = true">{{ t('payments.refuse') }}</v-btn>
          <v-btn color="primary" :loading="busy && !refusing" @click="decide('confirm')">{{ t('payments.confirm') }}</v-btn>
        </div>
      </template>
      <InfoPanel v-else :title="t(`payments.was.${claim.status}`, { date: day(claim.decided_at!) })">
        <p v-if="claim.note" class="typed">{{ claim.note }}</p>
      </InfoPanel>
    </SideBySide>
  </div>

  <AskDialog
    v-model="refusing"
    :title="t('payments.refuseTitle')"
    :text="t('payments.refuseText', { name })"
    :button="t('payments.refuseButton')"
    :busy="busy"
    :error="error"
    @confirm="decide('refuse')"
  />
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { paymentsApi } from '@/api/payments'
import AskDialog from '@/design/AskDialog.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SideBySide from '@/design/SideBySide.vue'
import TextArea from '@/design/TextArea.vue'
import { useDates } from '@/design/useDates'
import { rupees, usePlanWords } from './useMoney'
import { useRefreshPayments } from './useRefreshPayments'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const { day, since } = useDates()
const words = usePlanWords()
const router = useRouter()
const refresh = useRefreshPayments()

const { data: claim, isError, error: trouble, refetch } = useQuery({
  queryKey: ['payment', computed(() => props.id)],
  queryFn: () => paymentsApi.get(props.id),
  staleTime: 0,
})
const isGone = computed(() => (trouble.value as any)?.response?.status === 404)
const name = computed(() => claim.value?.member_name ?? t('today.gone'))
const facts = computed(() => {
  const { plan_name, duration_months, price_inr, reference, starts_at, ends_at } = claim.value!
  return [
    { name: t('plan.plan'), value: words.named(plan_name, duration_months) },
    { name: t('payments.price'), value: rupees(price_inr) },
    { name: t('plan.reference'), value: reference ?? t('payments.onlyScreenshot') },
    { name: t('payments.starts'), value: starts_at && t('payments.todayIs', { date: day(starts_at) }) },
    { name: t('payments.ends'), value: ends_at && day(ends_at) },
  ]
})

const note = ref('')
const refusing = ref(false)
const busy = ref(false)
const error = ref<string>()
watch(refusing, () => (error.value = undefined))

async function decide(decision: 'confirm' | 'refuse') {
  busy.value = true
  error.value = undefined
  try {
    await paymentsApi.decide(props.id, decision, note.value.trim())
    void refresh()
    await router.push({ path: '/payments', state: { done: t(`payments.done.${decision}`, { name: name.value }) } })
  } catch (e: any) {
    const isSettled = e?.response?.data?.code === 'payment_decided'
    error.value = t(isSettled ? 'payments.already' : 'member.failed')
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.proof {
  display: block;
  padding: 16px;
  border-radius: 16px;
  background: var(--vb-pale);
  text-align: center;
}

.proof img {
  max-width: 100%;
  max-height: 480px;
  border-radius: 10px;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.vb-link {
  font-size: 16px;
}

.typed {
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
