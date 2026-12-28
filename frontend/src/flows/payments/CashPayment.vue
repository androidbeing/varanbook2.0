<!-- From C09: a payment at the centre. The plan starts at once. -->
<template>
  <PageHeader :title="t('payments.cash')" :subtitle="t('payments.cashText')" :back="{ title: t('payments.back'), to: '/payments' }" />
  <div class="vb-page">
    <PageState v-if="!accounts || !plans" :failed="failedToLoad" @retry="retry" />
    <form v-else novalidate @submit.prevent="save(false)">
      <div>
        <label for="who">{{ t('payments.member') }}</label>
        <v-autocomplete
          id="who"
          v-model="member"
          :items="accounts"
          item-value="id"
          :item-title="nameOf"
          :no-data-text="t('members.nobody')"
          :placeholder="t('members.searchFor')"
          variant="outlined"
          hide-details="auto"
          :error-messages="tried && !member ? t('required') : undefined"
        />
      </div>
      <div>
        <SelectField v-model="planId" :label="t('plan.plan')" :options="options" />
        <p v-if="tried && !planId" class="error" role="alert">{{ t('required') }}</p>
      </div>
      <TextArea v-model="note" :label="t('payments.note')" :placeholder="t('payments.noteText')" :maxlength="500" />
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <InfoPanel v-if="hasPlan" late role="alert" :title="t('payments.hasPlan', { name })">
        <p>{{ t('payments.hasPlanText') }}</p>
        <div><v-btn color="primary" :loading="busy" @click="save(true)">{{ t('payments.replace') }}</v-btn></div>
      </InfoPanel>
      <div v-else><v-btn type="submit" color="primary" size="large" :loading="busy">{{ t('payments.start') }}</v-btn></div>
    </form>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { membershipApi } from '@/api/membership_plans'
import { paymentsApi, type Account } from '@/api/payments'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SelectField from '@/design/SelectField.vue'
import TextArea from '@/design/TextArea.vue'
import { rupees, usePlanWords } from './useMoney'
import { usePlans } from './usePlans'
import { useRefreshPayments } from './useRefreshPayments'

const { t } = useI18n()
const words = usePlanWords()
const route = useRoute()
const router = useRouter()
const refresh = useRefreshPayments()

const people = useQuery({ queryKey: ['accounts'], queryFn: paymentsApi.accounts, staleTime: 0 })
const offered = usePlans()
const accounts = people.data
const plans = offered.data
const failedToLoad = computed(() => people.isError.value || offered.isError.value)
const retry = () => Promise.all([people.refetch(), offered.refetch()])

const nameOf = (one: Account) => [one.full_name, one.phone].filter(Boolean).join(' · ')
const options = computed(() =>
  (plans.value ?? []).map((plan) => ({
    value: plan.id,
    title: `${words.named(plan.name, plan.duration_months)} · ${rupees(plan.effective_price_inr)}`,
  })),
)

const member = ref<string | null>(String(route.query.member ?? '') || null)
const planId = ref<string | null>(null)
const note = ref('')
const name = computed(() => accounts.value?.find((one) => one.id === member.value)?.full_name ?? '')

const tried = ref(false)
const busy = ref(false)
const hasPlan = ref(false)
const error = ref<string>()
watch(member, () => (hasPlan.value = false))

async function save(replace: boolean) {
  tried.value = true
  error.value = undefined
  if (!member.value || !planId.value) return
  busy.value = true
  try {
    await membershipApi.createSubscription({
      user_id: member.value,
      plan_template_id: planId.value,
      notes: note.value.trim() || undefined,
      replace_active: replace,
    })
    void refresh()
    await router.push({
      path: '/payments',
      query: { show: 'active' },
      state: { done: t('payments.done.confirm', { name: name.value }) },
    })
  } catch (e: any) {
    if (e?.response?.status !== 409) error.value = t('member.failed')
    // An older server does not replace a plan.
    else if (replace) error.value = t('payments.endFirst')
    else hasPlan.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: 620px;
}

label {
  display: block;
  margin-bottom: 6px;
  font-size: 16px;
  line-height: 1.4;
  font-weight: 600;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}

form :deep(.v-field) {
  --v-field-border-opacity: 1;
  border-radius: 12px;
}

form :deep(.v-field:not(.v-field--focused, .v-field--error) .v-field__outline) {
  color: #8c9bb1;
}

form :deep(input::placeholder) {
  color: var(--vb-quiet);
  opacity: 1;
}
</style>
