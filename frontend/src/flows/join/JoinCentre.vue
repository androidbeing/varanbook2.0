<!-- M02 and M03: joining the centre of this link. -->
<template>
  <LanguageStep v-if="!chosen" @done="chosen = true" />
  <CodeStep
    v-else-if="asked"
    :phone="asked"
    :busy="busy"
    :problem="problem"
    @submit="confirm"
    @again="sendCode"
    @change="changeNumber"
  >
    <template #problem>
      <v-btn v-if="known" variant="outlined" color="primary" to="/login">{{ t('signIn.button') }}</v-btn>
    </template>
  </CodeStep>
  <FlowPage v-else :title="t('join.title')" back @back="router.push('/join')">
    <v-progress-circular v-if="centre === undefined" indeterminate color="primary" :aria-label="t('loading')" />
    <InfoPanel v-else-if="!centre" :title="t(`join.${closed}.title`)">
      <p>{{ t(`join.${closed}.text`, { centre: name }) }}</p>
    </InfoPanel>
    <template v-else>
      <InfoPanel :title="centre.name">
        <p>{{ t('join.joining') }}</p>
      </InfoPanel>
      <v-form id="join" ref="form" class="fields" @submit.prevent="start">
        <h2>{{ t('join.start') }}</h2>
        <TextField v-model="values.name" :label="t('join.name')" :rules="[required]" autocomplete="off" maxlength="200" />
        <TextField
          v-model="values.phone"
          :label="t('phone')"
          :rules="[(v: string) => !!toPhone(v) || t('phoneWrong')]"
          type="tel"
          autocomplete="tel"
          placeholder="98765 43210"
        />
        <TextField
          v-if="!centre.phone_otp_enabled"
          v-model="values.email"
          :label="t('email')"
          :rules="[isEmail]"
          type="email"
          autocomplete="email"
        />
        <template v-if="!centre.code_only_joining">
          <ChoiceChips
            v-model="values.gender"
            :label="t('steps.gender')"
            :options="options.gender.value"
            :error="tried && !values.gender ? t('required') : undefined"
          />
          <TextField
            v-model="values.password"
            :label="t('password.choose')"
            :rules="[strong]"
            type="password"
            autocomplete="new-password"
          />
        </template>
        <div class="consent">
          <input id="agree" v-model="values.agreed" type="checkbox" :aria-describedby="missingConsent ? 'agree-error' : undefined" />
          <div>
            <label for="agree">{{ t('join.agree') }}</label>
            {{ ' ' }}<a href="/privacy-policy" target="_blank" rel="noopener">{{ t('join.privacy') }}</a>
            <p v-if="missingConsent" id="agree-error" class="error" role="alert">{{ t('join.agreeFirst') }}</p>
          </div>
        </div>
      </v-form>
      <InfoPanel v-if="problem" late role="alert">
        <p>{{ problem }}</p>
        <v-btn v-if="known" variant="outlined" color="primary" to="/login">{{ t('signIn.button') }}</v-btn>
      </InfoPanel>
    </template>
    <template #foot>
      <v-btn v-if="centre" type="submit" form="join" color="primary" size="large" :loading="busy">
        {{ t(centre.phone_otp_enabled ? 'code.send' : 'continue') }}
      </v-btn>
      <v-btn v-else-if="centre === null" color="primary" size="large" to="/login">{{ t('signIn.button') }}</v-btn>
    </template>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import type { VForm } from 'vuetify/components'
import { publicApi } from '@/api/public'
import ChoiceChips from '@/design/ChoiceChips.vue'
import FlowPage from '@/design/FlowPage.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import TextField from '@/design/TextField.vue'
import { usePasswordRules } from '@/design/usePasswordRules'
import { hasChosenLanguage } from '@/plugins/i18n'
import { useAuthStore } from '@/stores/auth'
import type { Gender, TenantPublicInfo } from '@/types'
import CodeStep from './CodeStep.vue'
import LanguageStep from './LanguageStep.vue'
import { useOptions } from './options'
import { toPhone } from './phone'
import { usePhoneCode } from './usePhoneCode'

const props = defineProps<{ slug: string }>()

const { t } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const options = useOptions()
const { strong } = usePasswordRules()
const { problem: codeProblem, send, check } = usePhoneCode()

const chosen = ref(hasChosenLanguage())
const form = ref<VForm>()
/** Undefined while it loads, and null if nobody can join there. */
const centre = ref<TenantPublicInfo | null>()
const closed = ref<'closed' | 'notFound' | 'failed'>('notFound')
const name = ref('')
const values = reactive({
  name: '',
  phone: '',
  email: '',
  gender: null as Gender | null,
  password: '',
  agreed: false,
})
const tried = ref(false)
const busy = ref(false)
/** The number that a code was sent to. */
const asked = ref<string>()
const refused = ref<'known' | 'notJoined'>()
let proof: string | undefined
let registered = false

const known = computed(() => refused.value === 'known')
const problem = computed(() => {
  if (refused.value) return t(`join.${refused.value}`)
  return codeProblem.value && t(`code.${codeProblem.value}`)
})
const missingConsent = computed(() => tried.value && !values.agreed)
const required = (v: string) => v.trim().length >= 2 || t('required')
const isEmail = (v: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim()) || t('emailWrong')

publicApi.getTenant(props.slug).then(
  (found) => {
    name.value = found.name
    closed.value = 'closed'
    centre.value = found.self_registration_enabled ? found : null
  },
  (error) => {
    closed.value = error?.response?.status === 404 ? 'notFound' : 'failed'
    centre.value = null
  },
)

async function start() {
  tried.value = true
  const { valid } = await form.value!.validate()
  const needsGender = !centre.value!.code_only_joining && !values.gender
  if (!valid || needsGender || !values.agreed || busy.value) return
  if (centre.value!.phone_otp_enabled) await sendCode()
  else await working(register)
}

async function sendCode() {
  const phone = toPhone(values.phone)!
  proof = undefined
  refused.value = undefined
  await working(async () => {
    if (await send(phone)) asked.value = phone
  })
}

function changeNumber() {
  asked.value = undefined
  refused.value = undefined
  codeProblem.value = undefined
}

async function confirm(code: string) {
  await working(async () => {
    // A code works once, so a second try after a lost connection keeps the proof.
    proof ??= await check(code)
    if (proof) await register()
  })
}

async function register() {
  refused.value = undefined
  const phone = toPhone(values.phone)!
  const email = values.email.trim() || undefined
  const password = values.password || undefined
  try {
    if (!registered) {
      await publicApi.register(props.slug, {
        full_name: values.name.trim(),
        phone,
        email,
        password,
        gender: values.gender ?? undefined,
        phone_firebase_token: proof,
        join_step: 0,
      })
      registered = true
    }
    if (proof) await auth.loginOtp(phone, proof)
    else await auth.login({ email: email!, password: password! })
    await router.replace({ name: 'start' })
  } catch (error: any) {
    refused.value = error?.response?.status === 409 ? 'known' : 'notJoined'
  }
}

async function working(work: () => Promise<void>) {
  busy.value = true
  try {
    await work()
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

h2 {
  margin: 0;
  font-size: 21px;
  line-height: 1.3;
}

.consent {
  display: flex;
  gap: 12px;
}

.consent input {
  flex: none;
  width: 24px;
  height: 24px;
  margin: 0;
  accent-color: var(--vb-blue);
}

.consent a {
  color: var(--vb-blue);
}

.error {
  margin: 4px 0 0;
  color: var(--vb-rose);
}
</style>
