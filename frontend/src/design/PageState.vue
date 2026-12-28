<!-- What a page shows while it loads, and when it could not. -->
<template>
  <InfoPanel v-if="failed" late role="alert">
    <p>{{ text ?? t('today.notLoaded') }}</p>
    <div><v-btn variant="outlined" color="primary" @click="emit('retry')">{{ t('tryAgain') }}</v-btn></div>
  </InfoPanel>
  <v-progress-circular v-else indeterminate color="primary" :aria-label="t('loading')" />
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'
import InfoPanel from './InfoPanel.vue'

defineProps<{ failed: boolean; text?: string }>()
const emit = defineEmits<{ retry: [] }>()
const { t } = useI18n()
</script>
