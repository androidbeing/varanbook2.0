<template>
  <SavingForm v-slot="{ tried }" :right="isNamed && isPhoneRight" :send="send" :explain="explain">
    <TextField v-model="name" :label="t('settings.yourName')" maxlength="200" autocomplete="name" :error-messages="tried && !isNamed ? t('required') : undefined" />
    <!-- The server lets a number be added, but not changed. -->
    <TextField v-if="!auth.user?.phone" v-model="phone" :label="t('phone')" type="tel" autocomplete="tel" :error-messages="tried && !isPhoneRight ? t('phoneWrong') : undefined" />
    <FactList :facts="[{ name: t('settings.email'), value: auth.user?.email }, { name: t('phone'), value: auth.user?.phone }]" />
  </SavingForm>
  <div><v-btn variant="outlined" color="primary" to="/change-password">{{ t('account.changePassword') }}</v-btn></div>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { usersApi } from '@/api/profiles'
import FactList from '@/design/FactList.vue'
import TextField from '@/design/TextField.vue'
import { toPhone } from '@/flows/join/phone'
import { useAuthStore } from '@/stores/auth'
import SavingForm from './SavingForm.vue'

const { t } = useI18n()
const auth = useAuthStore()

const name = ref(auth.user?.full_name ?? '')
const phone = ref('')
const isNamed = computed(() => name.value.trim().length >= 2)
const isPhoneRight = computed(() => !phone.value.trim() || !!toPhone(phone.value))

async function send() {
  await usersApi.updateMe({ full_name: name.value.trim(), phone: toPhone(phone.value) ?? undefined })
  await auth.fetchMe()
}
const explain = (error: any) =>
  error?.response?.status === 409 ? t('settings.phoneTaken') : undefined
</script>
