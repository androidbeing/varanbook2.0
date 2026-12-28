<!-- W04 -->
<template>
  <PageHeader
    :title="plan ? t(plan.effective_price_inr > 0 ? 'plan.pay' : 'plan.pickFree', { price: rupees(plan.effective_price_inr), plan: plan.name }) : t('plan.choose')"
    :subtitle="plan && words.named(plan.name, plan.duration_months)"
    :back="{ title: t('plan.choose'), to: '/membership/plans' }"
  />
  <div class="vb-page page">
    <PageState v-if="isLoading || failed" :failed="failed" @retry="retry" />
    <InfoPanel v-else-if="!plan" :title="t('plan.gone')">
      <div><v-btn color="primary" to="/membership/plans">{{ t('plan.choose') }}</v-btn></div>
    </InfoPanel>
    <InfoPanel v-else-if="!(plan.effective_price_inr > 0)"><p>{{ t('plan.pickFreeText') }}</p><div><ContactCentre :message="message" /></div></InfoPanel>
    <InfoPanel v-else-if="!centre?.upi_id && !centre?.upi_qr_key" :title="t('plan.atCentre')">
      <p>{{ t('plan.atCentreText') }}</p>
      <div><ContactCentre :message="message" /></div>
    </InfoPanel>

    <template v-else>
      <img v-if="qr" class="qr" :src="qr" :alt="t('plan.qr')" />
      <FactList :facts="[{ name: t('plan.upiName'), value: centre.upi_name }, { name: t('plan.upiId'), value: centre.upi_id }]" />
      <v-btn v-if="centre.upi_id" variant="outlined" color="primary" @click="copy(centre.upi_id)">
        {{ t(copied ? 'plan.copied' : 'plan.copy') }}
      </v-btn>

      <h2>{{ t('plan.afterPaying') }}</h2>
      <template v-if="isOldServer">
        <p>{{ t('plan.whatsappText') }}</p>
        <ContactCentre variant="flat" :label="t('plan.whatsapp')" :message="message" />
      </template>
      <form v-else novalidate @submit.prevent="send">
        <TextField
          v-model="reference"
          :label="t('plan.upiReference')"
          :placeholder="t('plan.digits')"
          maxlength="40"
          autocomplete="off"
          :error-messages="problem"
        />
        <div v-if="proof" class="proof">
          <img :src="preview" :alt="t('plan.screenshot')" />
          <v-btn variant="text" color="primary" :disabled="busy" @click="choose()">{{ t('member.removeNote') }}</v-btn>
        </div>
        <FileButton v-else :label="t('plan.addScreenshot')" accept="image/jpeg,image/png,image/webp" @chosen="choose" />
        <p class="quiet">{{ t('plan.cash') }}</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <v-btn type="submit" color="primary" size="large" :loading="busy">{{ t('plan.paid') }}</v-btn>
      </form>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { membershipApi } from '@/api/membership_plans'
import { paymentsApi } from '@/api/payments'
import { filesApi } from '@/api/profiles'
import FactList from '@/design/FactList.vue'
import FileButton from '@/design/FileButton.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import TextField from '@/design/TextField.vue'
import { useAuthStore } from '@/stores/auth'
import ContactCentre from './ContactCentre.vue'
import { rupees, usePlanWords } from './useMoney'
import { usePayments } from './usePayments'
import { usePlans } from './usePlans'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const words = usePlanWords()
const router = useRouter()
const queries = useQueryClient()
const auth = useAuthStore()

const plans = usePlans()
const payments = usePayments()
const { isOldServer } = payments
// Here the details must have come, as a page without them would say too little.
const details = useQuery({ queryKey: ['payment-info'], queryFn: membershipApi.getPaymentInfo })
const centre = details.data
const sources = [plans, payments, details]
const isLoading = computed(() => sources.some((source) => source.isPending.value))
const failed = computed(() => sources.some((source) => source.isError.value))
const retry = () => Promise.all(sources.map((source) => source.refetch()))

const plan = computed(() => plans.data.value?.find((one) => one.id === props.id))
const { data: qr } = useQuery({
  queryKey: ['upi-qr', computed(() => centre.value?.upi_qr_key)],
  queryFn: () => filesApi.presignGet(centre.value!.upi_qr_key!).then(({ url }) => url),
  enabled: computed(() => !!centre.value?.upi_qr_key),
})
const message = computed(() =>
  plan.value
    ? t('plan.message', {
        me: auth.user?.full_name ?? '',
        plan: words.named(plan.value.name, plan.value.duration_months),
        price: rupees(plan.value.effective_price_inr),
      })
    : '',
)

const copied = ref(false)
async function copy(text: string) {
  // Some browsers refuse. The ID stands above the button.
  copied.value = await navigator.clipboard.writeText(text).then(
    () => true,
    () => false,
  )
}

const reference = ref('')
const proof = ref<File>()
const preview = ref<string>()
const uploaded = ref<string | null>(null)

function choose(file?: File) {
  if (preview.value) URL.revokeObjectURL(preview.value)
  proof.value = file
  preview.value = file && URL.createObjectURL(file)
  uploaded.value = null
}
onBeforeUnmount(() => choose())

const tried = ref(false)
const problem = computed(() => {
  if (!tried.value) return undefined
  const typed = reference.value.replace(/[\s-]/g, '')
  if (!typed) return proof.value ? undefined : t('plan.missing')
  return /^[a-z0-9]{6,35}$/i.test(typed) ? undefined : t('plan.wrong')
})

const busy = ref(false)
const error = ref<string>()

async function send() {
  tried.value = true
  error.value = undefined
  if (problem.value) return
  busy.value = true
  try {
    if (proof.value) uploaded.value ??= await paymentsApi.uploadProof(proof.value)
    await paymentsApi.report(props.id, reference.value.trim(), uploaded.value)
    await done()
  } catch (e: any) {
    const code = e?.response?.data?.code
    if (code === 'payment_waiting') await done()
    else error.value = t(code === 'not_approved' ? 'plan.notApproved' : 'member.failed')
  } finally {
    busy.value = false
  }
}

async function done() {
  await queries.invalidateQueries({ queryKey: ['payments', 'mine'] })
  await router.replace('/membership')
}
</script>

<style scoped>
.page,
form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: 620px;
}

.qr {
  align-self: center;
  width: 230px;
  max-width: 100%;
  padding: 10px;
  border: 1.5px solid var(--vb-line);
  border-radius: 16px;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.quiet {
  color: var(--vb-quiet);
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}

.proof {
  display: flex;
  align-items: center;
  gap: 14px;
}

.proof img {
  width: 96px;
  height: 128px;
  border: 1px solid var(--vb-line);
  border-radius: 10px;
  object-fit: cover;
}
</style>
