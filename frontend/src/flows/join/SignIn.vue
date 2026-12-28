<!-- M04, with M03 for the code. -->
<template>
  <CodeStep
    v-if="asked"
    :phone="asked"
    :busy="busy"
    :problem="problem"
    @submit="confirm"
    @again="sendCode"
    @change="startAgain"
  />
  <FlowPage v-else :title="t('signIn.title')" back @back="router.push('/')">
    <v-form ref="form" class="fields" @submit.prevent="submit">
      <TextField
        v-if="by === 'phone'"
        key="phone"
        v-model="phone"
        :label="t('phone')"
        :rules="[(v: string) => !!toPhone(v) || t('phoneWrong')]"
        type="tel"
        autocomplete="tel"
        placeholder="98765 43210"
      />
      <template v-else>
        <TextField key="email" v-model="email" :label="t('email')" :rules="[required]" type="email" autocomplete="username" />
        <TextField
          key="password"
          v-model="password"
          :label="t('signIn.password')"
          :rules="[required]"
          type="password"
          autocomplete="current-password"
        />
      </template>
      <InfoPanel v-if="problem" late role="alert">
        <p>{{ problem }}</p>
      </InfoPanel>
      <v-btn type="submit" color="primary" size="large" :loading="busy">
        {{ t(by === 'phone' ? 'code.send' : 'signIn.button') }}
      </v-btn>
    </v-form>
    <p class="or">{{ t('signIn.or') }}</p>
    <v-btn variant="outlined" color="primary" size="large" @click="switchWay">
      {{ t(by === 'phone' ? 'signIn.useEmail' : 'signIn.usePhone') }}
    </v-btn>
    <v-btn variant="text" color="primary" to="/forgot-password">{{ t('signIn.forgot') }}</v-btn>
    <v-btn variant="text" color="primary" to="/join">{{ t('signIn.join') }}</v-btn>
    <InfoPanel :title="t('signIn.newNumber')">
      <p>{{ t('signIn.newNumberText') }}</p>
    </InfoPanel>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import type { VForm } from 'vuetify/components'
import FlowPage from '@/design/FlowPage.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import TextField from '@/design/TextField.vue'
import { useAuthStore } from '@/stores/auth'
import CodeStep from './CodeStep.vue'
import { toPhone } from './phone'
import { usePhoneCode } from './usePhoneCode'

const { t } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const { problem: codeProblem, send, check } = usePhoneCode()

const form = ref<VForm>()
const by = ref<'phone' | 'email'>('phone')
const phone = ref('')
const email = ref('')
const password = ref('')
const busy = ref(false)
/** The number that a code was sent to. */
const asked = ref<string>()
const refused = ref<string>()
/** Why the platform turned a centre off, for its staff. */
const reason = ref('')
let proof: string | undefined

const problem = computed(() => {
  if (refused.value) return t(`signIn.${refused.value}`, { reason: reason.value })
  return codeProblem.value && t(`code.${codeProblem.value}`)
})
const required = (v: string) => !!v || t('required')

function startAgain() {
  asked.value = undefined
  refused.value = undefined
  codeProblem.value = undefined
}

function switchWay() {
  startAgain()
  by.value = by.value === 'phone' ? 'email' : 'phone'
}

async function submit() {
  if (busy.value || !(await form.value!.validate()).valid) return
  if (by.value === 'phone') await sendCode()
  else await enter(() => auth.login({ email: email.value.trim(), password: password.value }))
}

async function sendCode() {
  busy.value = true
  refused.value = undefined
  proof = undefined
  const number = toPhone(phone.value)!
  if (await send(number)) asked.value = number
  busy.value = false
}

async function confirm(code: string) {
  await enter(async () => {
    proof ??= await check(code)
    if (proof) await auth.loginOtp(asked.value!, proof)
    return !!proof
  })
}

const REFUSALS: Record<number, string> = { 401: 'wrong', 403: 'closed', 404: 'unknown' }

async function enter(work: () => Promise<boolean | void>) {
  busy.value = true
  refused.value = undefined
  try {
    if ((await work()) !== false) await router.replace({ name: 'start' })
  } catch (error: any) {
    const { status, data } = error?.response ?? {}
    reason.value = data?.reason || ''
    if (data?.code === 'centre_off') {
      refused.value = !data.is_staff ? 'centreOff' : data.reason ? 'centreOffWhy' : 'centreOffStaff'
    } else refused.value = REFUSALS[status] ?? 'failed'
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.fields {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.or {
  color: var(--vb-quiet);
  text-align: center;
}
</style>
