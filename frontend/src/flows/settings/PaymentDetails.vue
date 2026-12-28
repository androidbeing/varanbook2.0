<template>
  <PageState v-if="!data" :failed="isError" @retry="refetch" />
  <template v-else>
    <p>{{ t('settings.paymentText') }}</p>
    <SavingForm v-slot="{ tried }" :right="isUpiRight && isPhoneRight" :send="send">
      <TextField v-model="name" :label="t('plan.upiName')" :placeholder="t('settings.upiNameText')" maxlength="200" autocomplete="off" />
      <TextField v-model="upi" :label="t('plan.upiId')" placeholder="name@bank" maxlength="100" autocomplete="off" autocapitalize="off" :error-messages="tried && !isUpiRight ? t('settings.upiWrong') : undefined" />
      <TextField v-model="whatsapp" :label="t('settings.whatsapp')" type="tel" autocomplete="off" :error-messages="tried && !isPhoneRight ? t('phoneWrong') : undefined" />
    </SavingForm>
    <h3>{{ t('settings.qr') }}</h3>
    <PictureField :name="t('settings.qr')" :text="t('settings.qrText')" purpose="upi_qr" :file="data.upi_qr_key" @saved="refresh" />
  </template>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { membershipApi } from '@/api/membership_plans'
import PageState from '@/design/PageState.vue'
import TextField from '@/design/TextField.vue'
import { toPhone } from '@/flows/join/phone'
import PictureField from './PictureField.vue'
import SavingForm from './SavingForm.vue'

const { t } = useI18n()
const queries = useQueryClient()
const { data, isError, refetch } = useQuery({
  queryKey: ['payment-info'],
  queryFn: membershipApi.getPaymentInfo,
})

const name = ref('')
const upi = ref('')
const whatsapp = ref('')
// Only once, so that reading it again leaves alone what is being typed.
const stop = watch(
  data,
  (info) => {
    if (!info) return
    name.value = info.upi_name ?? ''
    upi.value = info.upi_id ?? ''
    whatsapp.value = info.payment_whatsapp ?? ''
    queueMicrotask(() => stop())
  },
  { immediate: true },
)
const isUpiRight = computed(() => !upi.value.trim() || /^[\w.-]+@[\w.-]+$/.test(upi.value.trim()))
const isPhoneRight = computed(() => !whatsapp.value.trim() || !!toPhone(whatsapp.value))

const refresh = () =>
  Promise.all(['payment-info', 'today'].map((key) => queries.invalidateQueries({ queryKey: [key] })))

async function send() {
  await membershipApi.updatePaymentInfo({
    upi_name: name.value.trim() || null,
    upi_id: upi.value.trim() || null,
    payment_whatsapp: toPhone(whatsapp.value),
  })
  void refresh()
}
</script>

<style scoped>
p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

h3 {
  margin: 8px 0 0;
  font-size: 18px;
}
</style>
