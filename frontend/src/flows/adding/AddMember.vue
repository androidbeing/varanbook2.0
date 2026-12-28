<!-- C05 -->
<template>
  <PageHeader :title="t('add.title')" :subtitle="t('add.text')" :back="{ title: t('member.back'), to: '/members' }" />
  <div class="vb-page page">
    <form v-if="!added" novalidate @submit.prevent="add">
      <TextField
        v-model="name"
        :label="t('add.name')"
        :placeholder="t('add.nameExample')"
        maxlength="200"
        autocomplete="off"
        :error-messages="tried && !isNamed ? t('required') : undefined"
      />
      <ChoiceChips
        v-model="gender"
        :label="t('steps.gender')"
        :options="options.gender.value"
        :error="tried && !gender ? t('steps.genderMissing') : undefined"
      />
      <TextField
        v-model="phone"
        :label="t('phone')"
        type="tel"
        autocomplete="off"
        :error-messages="tried ? phoneError : undefined"
      />
      <TextField
        v-model="email"
        :label="t('add.emailOptional')"
        type="email"
        autocomplete="off"
        :error-messages="tried && !isEmailRight ? t('emailWrong') : undefined"
      />
      <RadioCards v-model="who" class="who" :label="t('add.who')" :options="answers" />
      <InfoPanel v-if="known" late role="alert">
        <p>{{ t('add.known') }}</p>
        <div>
          <v-btn variant="outlined" color="primary" :to="{ path: '/members', query: { search: phone || name } }">
            {{ t('members.search') }}
          </v-btn>
        </div>
      </InfoPanel>
      <p v-if="failed" class="failed" role="alert">{{ t('member.failed') }}</p>
      <div><v-btn type="submit" color="primary" size="large" :loading="busy">{{ t('add.button') }}</v-btn></div>
    </form>

    <template v-else>
      <h2 ref="heading" tabindex="-1">{{ t('add.added', { name }) }}</h2>
      <p v-if="number">{{ t('add.send') }}</p>
      <p v-if="email">{{ t('add.emailed', { email }) }}</p>
      <div v-if="number">
        <v-btn color="primary" size="large" :href="whatsapp" target="_blank" rel="noopener">{{ t('add.whatsapp') }}</v-btn>
      </div>
      <InfoPanel :title="t('add.password', { password: added.temp_password })">
        <p>{{ t('add.passwordText') }}</p>
      </InfoPanel>
      <div class="buttons">
        <v-btn variant="outlined" color="primary" @click="another">{{ t('add.another') }}</v-btn>
        <v-btn variant="text" color="primary" :to="profilePage">{{ t('add.open') }}</v-btn>
      </div>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, nextTick, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { addingApi } from '@/api/adding'
import { membershipApi } from '@/api/membership_plans'
import ChoiceChips from '@/design/ChoiceChips.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import RadioCards from '@/design/RadioCards.vue'
import TextField from '@/design/TextField.vue'
import { useOptions } from '@/flows/join/options'
import { toPhone } from '@/flows/join/phone'
import type { AddedMember, Gender } from '@/types'

const { t } = useI18n()
const router = useRouter()
const options = useOptions()

const name = ref('')
const gender = ref<Gender | null>(null)
const phone = ref('')
const email = ref('')
const who = ref<'family' | 'staff'>('family')
const answers = computed(() =>
  (['family', 'staff'] as const).map((value) => ({ value, title: t(`add.${value}`) })),
)

const number = computed(() => toPhone(phone.value))
const isNamed = computed(() => name.value.trim().length >= 2)
const isEmailRight = computed(() => !email.value || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim()))
const phoneError = computed(() => {
  if (phone.value.trim()) return number.value ? undefined : t('phoneWrong')
  return email.value ? undefined : t('add.contact')
})

const tried = ref(false)
const busy = ref(false)
const known = ref(false)
const failed = ref(false)
const added = ref<AddedMember>()
const heading = ref<HTMLElement>()

async function add() {
  tried.value = true
  known.value = failed.value = false
  if (!isNamed.value || !gender.value || phoneError.value || !isEmailRight.value) return
  busy.value = true
  try {
    const member = await addingApi.add({
      full_name: name.value.trim(),
      gender: gender.value,
      phone: number.value ?? undefined,
      email: email.value.trim() || undefined,
    })
    if (who.value === 'staff' && member.profile_id) {
      await router.push(`/members/${member.profile_id}/steps/1`)
      return
    }
    added.value = member
    await nextTick()
    heading.value?.focus()
  } catch (error: any) {
    if (error?.response?.status === 409) known.value = true
    else failed.value = true
  } finally {
    busy.value = false
  }
}

const { data: centre } = useQuery({
  queryKey: ['payment-info'],
  queryFn: () => membershipApi.getPaymentInfo(),
})
const whatsapp = computed(() => {
  const message = t('add.message', {
    centre: centre.value?.tenant_name ?? t('add.ourCentre'),
    name: name.value.trim(),
    link: `${location.origin}/login`,
  })
  return `https://wa.me/${number.value!.slice(1)}?text=${encodeURIComponent(message)}`
})
const profilePage = computed(() =>
  added.value?.profile_id
    ? `/members/${added.value.profile_id}`
    : { path: '/members', query: { search: name.value.trim() } },
)

function another() {
  name.value = phone.value = email.value = ''
  gender.value = null
  tried.value = false
  added.value = undefined
}
</script>

<style scoped>
.page {
  max-width: 700px;
}

.page,
form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.who :deep(legend) {
  margin-bottom: 8px;
  font-size: 16px;
  font-weight: 600;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

h2 {
  outline: none;
}

.failed {
  color: var(--vb-rose);
  font-weight: 600;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
