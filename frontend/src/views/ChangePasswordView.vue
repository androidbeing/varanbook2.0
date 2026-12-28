<template>
  <PageHeader :title="t('password.title')" :subtitle="t('password.subtitle')" />
  <div class="vb-page">
    <v-form ref="form" class="fields" @submit.prevent="save">
      <TextField v-model="current" :label="t('password.current')" :type="visible ? 'text' : 'password'" autocomplete="current-password" :rules="[required]" />
      <NewPassword ref="fields" v-model="next" v-model:visible="visible" />
      <v-btn type="submit" color="primary" size="large" :loading="saving">
        {{ t('password.save') }}
      </v-btn>
      <p v-if="result" role="status" :class="['result', result]">{{ t(`password.${result}`) }}</p>
    </v-form>
  </div>
</template>

<script lang="ts" setup>
import { nextTick, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { VForm } from 'vuetify/components'
import client from '@/api/client'
import NewPassword from '@/design/NewPassword.vue'
import PageHeader from '@/design/PageHeader.vue'
import TextField from '@/design/TextField.vue'

const { t } = useI18n()
const form = ref<VForm>()
const fields = ref<InstanceType<typeof NewPassword>>()
const visible = ref(false)
const saving = ref(false)
const result = ref<'saved' | 'wrong' | 'failed'>()
const current = ref('')
const next = ref('')

const required = (v: string) => !!v || t('required')

async function save() {
  result.value = undefined
  if (!(await form.value?.validate())?.valid) return
  saving.value = true
  try {
    await client.post('/auth/change-password', { current_password: current.value, new_password: next.value })
    current.value = ''
    fields.value?.clear()
    await nextTick()
    form.value?.resetValidation()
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

.result {
  margin: 0;
  font-weight: 600;
  color: var(--vb-rose);
}

.saved {
  color: var(--vb-green);
}
</style>
