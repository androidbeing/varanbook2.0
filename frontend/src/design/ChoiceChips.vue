<!-- A few answers to press: one of them, or several when the value is a list. -->
<template>
  <fieldset :disabled="disabled">
    <legend>{{ label }}</legend>
    <div class="chips">
      <!-- "Any", which empties a list. -->
      <button v-if="any" type="button" :aria-pressed="isEmpty" @click="value = [] as T[]">
        {{ any }}
      </button>
      <button
        v-for="option in options"
        :key="option.value"
        type="button"
        :aria-pressed="isOn(option.value)"
        @click="press(option.value)"
      >
        {{ option.title }}
      </button>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
  </fieldset>
</template>

<script lang="ts" setup generic="T extends string">
import { computed } from 'vue'

defineProps<{
  label: string
  options: { value: T; title: string }[]
  any?: string
  error?: string
  disabled?: boolean
}>()

const value = defineModel<T | T[] | null>({ required: true })
const isEmpty = computed(() => Array.isArray(value.value) && !value.value.length)
const isOn = (option: T) =>
  Array.isArray(value.value) ? value.value.includes(option) : value.value === option

function press(option: T) {
  if (!Array.isArray(value.value)) value.value = option
  else if (isOn(option)) value.value = value.value.filter((v) => v !== option)
  else value.value = [...value.value, option]
}
</script>

<style scoped>
fieldset {
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  margin-bottom: 8px;
  padding: 0;
  font-size: 16px;
  line-height: 1.4;
  font-weight: 600;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

button {
  min-height: 44px;
  padding: 8px 16px;
  border: 1.5px solid #8c9bb1;
  border-radius: 22px;
  background: #ffffff;
  color: var(--vb-text);
  font: inherit;
  font-size: 16px;
  font-weight: 500;
  cursor: pointer;
}

button[aria-pressed='true'] {
  border-color: var(--vb-blue);
  background: var(--vb-blue);
  color: #ffffff;
  font-weight: 600;
}

fieldset:disabled button {
  cursor: default;
}

fieldset:disabled button[aria-pressed='false'] {
  color: var(--vb-quiet);
  border-color: var(--vb-line);
}

p {
  margin: 6px 0 0;
  color: var(--vb-rose);
  font-size: 15px;
}
</style>
