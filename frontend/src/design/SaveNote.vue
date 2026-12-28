<!-- Tells whether the changes on this page are saved. -->
<template>
  <p role="status" :class="state">
    <template v-if="state !== 'idle'">
      <AppIcon v-if="state === 'saved'" name="check" :size="20" />
      <span>{{ t(`save.${state}`) }}</span>
    </template>
  </p>
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'
import AppIcon from './AppIcon.vue'
import type { SaveState } from './useAutosave'

defineProps<{ state: SaveState }>()
const { t } = useI18n()
</script>

<style scoped>
p {
  display: flex;
  align-items: center;
  gap: 6px;
  line-height: 1.4;
  margin: 0;
  color: var(--vb-quiet);
  font-size: 15px;
  font-weight: 600;
}

.saved {
  color: var(--vb-green);
}

.waiting,
.refused {
  color: var(--vb-rose);
}
</style>
