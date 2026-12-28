<template>
  <PageHeader :title="t('password.title')" :subtitle="t('password.subtitle')" />
  <div class="vb-page">
    <v-form ref="form" class="fields" @submit.prevent="save">
      <TextField
        v-for="field in fields"
        :key="field.name"
        v-model="values[field.name]"
        :label="t(`password.${field.name}`)"
        :type="visible ? 'text' : 'password'"
        :autocomplete="field.autocomplete"
        :rules="field.rules"
      />
      <ul>
        <li v-for="rule in rules" :key="rule.label" :class="{ met: rule.test(values.new) }">
          <AppIcon name="check" :size="18" />
          <span>{{ t(`password.${rule.label}`) }}</span>
        </li>
      </ul>
      <v-btn variant="text" color="primary" @click="visible = !visible">
        {{ t(visible ? 'password.hide' : 'password.show') }}
      </v-btn>
      <v-btn type="submit" color="primary" size="large" :loading="saving">
        {{ t('password.save') }}
      </v-btn>
      <p v-if="result" role="status" :class="['result', result]">{{ t(`password.${result}`) }}</p>
    </v-form>
  </div>
</template>

<script lang="ts" setup>
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { VForm } from 'vuetify/components'
import client from '@/api/client'
import AppIcon from '@/design/AppIcon.vue'
import PageHeader from '@/design/PageHeader.vue'
import TextField from '@/design/TextField.vue'

const { t } = useI18n()
const form = ref<VForm>()
const visible = ref(false)
const saving = ref(false)
const result = ref<'saved' | 'wrong' | 'failed'>()
const values = reactive({ current: '', new: '', again: '' })

// The same rules as `_check_password` on the server.
const rules = [
  { label: 'ruleLength', test: (v: string) => v.length >= 8 },
  { label: 'ruleCase', test: (v: string) => /[A-Z]/.test(v) && /[a-z]/.test(v) },
  { label: 'ruleNumber', test: (v: string) => /\d/.test(v) },
  { label: 'ruleSymbol', test: (v: string) => /[!@#$%^&*()\-_=+[\]{}|;:,.<>?]/.test(v) },
]

const required = (v: string) => !!v || t('required')
const strong = (v: string) => {
  const broken = rules.find((rule) => !rule.test(v))
  return !broken || t(`password.${broken.label}`)
}
const same = (v: string) => v === values.new || t('password.different')

const fields = [
  { name: 'current', autocomplete: 'current-password', rules: [required] },
  { name: 'new', autocomplete: 'new-password', rules: [required, strong] },
  { name: 'again', autocomplete: 'new-password', rules: [required, same] },
] as const

async function save() {
  result.value = undefined
  if (!(await form.value?.validate())?.valid) return
  saving.value = true
  try {
    await client.post('/auth/change-password', {
      current_password: values.current,
      new_password: values.new,
    })
    form.value?.reset()
    Object.assign(values, { current: '', new: '', again: '' })
    result.value = 'saved'
  } catch (error: any) {
    result.value = error?.response?.status === 400 ? 'wrong' : 'failed'
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.fields {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 480px;
}

ul {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  color: var(--vb-quiet);
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
}

li svg {
  visibility: hidden;
}

.met {
  color: var(--vb-green);
}

.met svg {
  visibility: visible;
}

.result {
  margin: 0;
  font-weight: 600;
  color: var(--vb-rose);
}

.saved {
  color: var(--vb-green);
}
</style>
