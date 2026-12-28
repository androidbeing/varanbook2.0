<!-- A button that opens the person's files or camera. -->
<template>
  <button type="button" :class="{ tile }" :disabled="busy" @click="input!.click()">
    <v-progress-circular v-if="busy" indeterminate size="22" width="2" :aria-label="t('loading')" />
    <template v-else>
      <AppIcon v-if="tile" name="camera" :size="26" />
      <span>{{ label }}</span>
    </template>
  </button>
  <input ref="input" type="file" hidden :accept="accept" @change="choose" />
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppIcon from './AppIcon.vue'

defineProps<{ label: string; accept: string; busy?: boolean; tile?: boolean }>()
const emit = defineEmits<{ chosen: [file: File] }>()

const { t } = useI18n()
const input = ref<HTMLInputElement>()

function choose() {
  const file = input.value!.files?.[0]
  if (file) emit('chosen', file)
  input.value!.value = '' // so that the same file can be chosen again
}
</script>

<style scoped>
button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-width: 0;
  min-height: 48px;
  padding: 8px 14px;
  border: 1.5px solid var(--vb-blue);
  border-radius: 12px;
  background: #ffffff;
  color: var(--vb-blue);
  font: inherit;
  font-size: 17px;
  line-height: 1.3;
  font-weight: 600;
  cursor: pointer;
}

.tile {
  flex-direction: column;
  height: 128px;
  border: 2px dashed #6b8fba;
  background: var(--vb-pale);
  color: var(--vb-deep);
  font-size: 15px;
}
</style>
