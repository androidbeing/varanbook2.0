<!-- Who is invited. They choose their own password. -->
<template>
  <form novalidate @submit.prevent="invite">
    <TextField v-model="name" :label="t('add.name')" maxlength="200" autocomplete="off" :error-messages="tried && !isNamed ? t('required') : undefined" />
    <TextField v-model="phone" :label="t('phone')" type="tel" autocomplete="off" :error-messages="tried && !toPhone(phone) ? t('phoneWrong') : undefined" />
    <TextField v-model="email" :label="needsEmail ? t('email') : t('add.emailOptional')" type="email" autocomplete="off" :error-messages="tried && !isEmailRight ? t('emailWrong') : undefined" />
    <InfoPanel :title="t('staff.what')"><p>{{ t('staff.whatText') }}</p></InfoPanel>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div><v-btn type="submit" color="primary" size="large" :loading="busy">{{ button }}</v-btn></div>
  </form>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NeedsEmail, type Invited } from '@/api/staff'
import InfoPanel from '@/design/InfoPanel.vue'
import TextField from '@/design/TextField.vue'
import { toPhone } from '@/flows/join/phone'
import type { StaffPerson } from '@/types'

const props = defineProps<{
  button: string
  send: (person: StaffPerson) => Promise<Invited>
  start?: { name: string; phone: string }
}>()
const emit = defineEmits<{ invited: [person: Invited] }>()
const { t } = useI18n()

const name = ref(props.start?.name ?? '')
const phone = ref(props.start?.phone ?? '')
const email = ref('')
const needsEmail = ref(false)
const isNamed = computed(() => name.value.trim().length >= 2)
const isEmailRight = computed(() =>
  email.value.trim() ? /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim()) : !needsEmail.value,
)

const tried = ref(false)
const busy = ref(false)
const error = ref<string>()
async function invite() {
  tried.value = true
  error.value = undefined
  const number = toPhone(phone.value)
  if (!isNamed.value || !number || !isEmailRight.value) return
  busy.value = true
  try {
    const person = { full_name: name.value.trim(), phone: number, email: email.value.trim() || undefined }
    emit('invited', await props.send(person))
  } catch (e: any) {
    needsEmail.value ||= e instanceof NeedsEmail
    error.value = explain(e)
  } finally {
    busy.value = false
  }
}

function explain(e: any): string {
  if (e instanceof NeedsEmail) return t('staff.needsEmail')
  const data = e?.response?.data
  if (data?.code === 'staff_limit') return t('staff.limit', { n: data.most }, data.most)
  return t(e?.response?.status === 409 ? 'staff.known' : 'member.failed')
}
</script>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

p {
  margin: 0;
}

.error {
  color: var(--vb-rose);
  font-size: 16px;
  font-weight: 600;
}
</style>
