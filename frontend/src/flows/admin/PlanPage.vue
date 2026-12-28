<!-- One plan, or a new one at /admin/plans/new. -->
<template>
  <PageHeader :title="isNew ? t('plans.new') : (plan?.name ?? t('plan.plan'))" :subtitle="plan && words.months(plan.duration_months)" :back="{ title: t('plans.back'), to: '/admin/plans' }" />
  <div class="vb-page narrow">
    <PageState v-if="!values" :failed="isError || !!plans" @retry="refetch" />
    <SavingForm v-else v-slot="{ tried }" :right="!wrong.size" :send="send" :explain="explain">
      <TextField v-model="values.name" :label="t('plans.name')" maxlength="100" autocomplete="off" :error-messages="tried && wrong.has('name') ? t('required') : undefined" />
      <ChoiceChips v-if="isNew" v-model="values.months" :label="t('payments.length')" :options="lengths" :error="tried && wrong.has('months') ? t('required') : undefined" />
      <TextField v-model="values.price" :label="t('payments.standardPrice')" prefix="₹" inputmode="decimal" maxlength="12" autocomplete="off" :error-messages="tried && wrong.has('price') ? t('plans.priceWrong') : undefined" />
      <TextField v-if="knowsInterests" v-model="values.interests" :label="t('plans.interests')" :hint="t('plans.interestsText')" persistent-hint inputmode="numeric" maxlength="5" autocomplete="off" :error-messages="tried && wrong.has('interests') ? t('plans.interestsWrong') : undefined" />
      <ToggleRow v-if="!isNew" :label="t('plans.offer')" :text="t('plans.offerText')" :value="values.offered" @change="values.offered = $event" />
    </SavingForm>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { plansApi } from '@/api/plans'
import ChoiceChips from '@/design/ChoiceChips.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import TextField from '@/design/TextField.vue'
import ToggleRow from '@/design/ToggleRow.vue'
import { usePlanWords } from '@/flows/payments/useMoney'
import SavingForm from '@/flows/settings/SavingForm.vue'
import { usePlanTemplates } from './usePlanTemplates'

interface PlanValues {
  name: string
  months: string | null
  price: string
  /** Empty without a limit. */
  interests: string
  offered: boolean
}

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const words = usePlanWords()
const router = useRouter()
const queries = useQueryClient()
const { plans, isError, refetch, free, knowsInterests } = usePlanTemplates()

const isNew = computed(() => props.id === 'new')
const plan = computed(() => plans.value?.find((one) => one.id === props.id))
const lengths = computed(() => free.value.map((n) => ({ value: String(n), title: words.months(n) })))

const values = ref<PlanValues>()
watch(
  plans,
  () => {
    if (values.value || !plans.value) return
    if (isNew.value) values.value = { name: '', months: null, price: '', interests: '', offered: true }
    else if (plan.value) {
      values.value = {
        name: plan.value.name,
        months: String(plan.value.duration_months),
        price: String(Number(plan.value.base_price_inr)),
        interests: String(plan.value.max_interests ?? ''),
        offered: plan.value.is_active,
      }
    }
  },
  { immediate: true },
)

const clean = (text: string) => text.replace(/[\s,₹]/g, '')
const wrong = computed(() => {
  const { name, months, price, interests } = values.value!
  const found = new Set<keyof PlanValues>()
  if (!name.trim()) found.add('name')
  if (!months) found.add('months')
  if (!/^\d{1,7}(\.\d{1,2})?$/.test(clean(price)) || !Number(clean(price))) found.add('price')
  if (!/^([1-9]\d{0,3})?$/.test(interests.trim())) found.add('interests')
  return found
})

async function send() {
  const { name, months, price, interests, offered } = values.value!
  const fields = {
    name: name.trim(),
    base_price_inr: clean(price),
    is_active: offered,
    ...(knowsInterests.value ? { max_interests: interests.trim() ? Number(interests) : null } : {}),
  }
  if (isNew.value) await plansApi.create({ ...fields, duration_months: Number(months) })
  else await plansApi.update(props.id, fields)
  void queries.invalidateQueries({ queryKey: ['activity'] })
  await refetch()
  await router.push({ path: '/admin/plans', state: { done: t('settings.saved') } })
}
const explain = (error: any) => (error?.response?.status === 409 ? t('plans.known') : undefined)
</script>

<style scoped>
.narrow {
  max-width: 640px;
}

:deep(.v-messages) {
  font-size: 14px;
  line-height: 1.5;
}
</style>
