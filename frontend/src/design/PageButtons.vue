<!-- Turns the pages of a long list. -->
<template>
  <nav v-if="pages > 1" :aria-label="label">
    <v-btn variant="outlined" color="primary" :disabled="page === 1" @click="page--">{{ t('members.before') }}</v-btn>
    <span>{{ t('members.page', { page, pages }) }}</span>
    <v-btn variant="outlined" color="primary" :disabled="page >= pages" @click="page++">{{ t('members.after') }}</v-btn>
  </nav>
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'

defineProps<{ pages: number; label: string }>()
const page = defineModel<number>({ required: true })
const { t } = useI18n()
</script>

<style scoped>
nav {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  font-size: 16px;
}
</style>
