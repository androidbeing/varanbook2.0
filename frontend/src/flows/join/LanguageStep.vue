<!-- M05: asked once on each device. -->
<template>
  <FlowPage cover :title="t('language.title')">
    <RadioCards v-model="language" :label="t('language.title')" :options="options" hide-label />
    <p class="quiet">{{ t('language.later') }}</p>
    <template #foot>
      <v-btn color="primary" size="large" @click="save">{{ t('continue') }}</v-btn>
    </template>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import FlowPage from '@/design/FlowPage.vue'
import RadioCards from '@/design/RadioCards.vue'
import { i18n, languages, setLanguage, type Language } from '@/plugins/i18n'

const emit = defineEmits<{ done: [] }>()

const { t } = useI18n()
const options = languages.map(({ code, name }) => ({ value: code, title: name }))
// The page changes at once, so that each choice can be read.
const language = computed<Language>({
  get: () => i18n.global.locale.value,
  set: setLanguage,
})

function save() {
  setLanguage(language.value)
  emit('done')
}
</script>
