<!-- M05, then M01: for someone who has no join link open. -->
<template>
  <LanguageStep v-if="!chosen" @done="chosen = true" />
  <FlowPage v-else cover :title="t('welcome.title')">
    <p class="quiet">{{ t('welcome.noCode') }}</p>
    <v-form v-if="asking" id="centre-code" @submit.prevent="open">
      <TextField
        v-model="typed"
        :label="t('welcome.code')"
        :error-messages="wrong ? t('welcome.codeWrong') : undefined"
        autocapitalize="none"
        autofocus
      />
    </v-form>
    <template #foot>
      <v-btn v-if="asking" type="submit" form="centre-code" color="primary" size="large">
        {{ t('continue') }}
      </v-btn>
      <v-btn v-else color="primary" size="large" @click="asking = true">{{ t('welcome.haveCode') }}</v-btn>
      <v-btn variant="outlined" color="primary" size="large" to="/login">{{ t('signIn.button') }}</v-btn>
    </template>
  </FlowPage>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import FlowPage from '@/design/FlowPage.vue'
import TextField from '@/design/TextField.vue'
import { hasChosenLanguage } from '@/plugins/i18n'
import LanguageStep from './LanguageStep.vue'

const { t } = useI18n()
const router = useRouter()
const chosen = ref(hasChosenLanguage())
const asking = ref(false)
const typed = ref('')
const wrong = ref(false)

function open() {
  // The whole link, or only the last part of it.
  const slug = typed.value.trim().toLowerCase().replace(/[?#].*$/, '').replace(/\/+$/, '').split('/').pop()!
  wrong.value = !/^[a-z0-9][a-z0-9-]*$/.test(slug)
  if (!wrong.value) router.push({ name: 'join', params: { slug } })
}
</script>
