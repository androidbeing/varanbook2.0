<!-- A list to choose one from. The phone's own list opens, which is easy to scroll. -->
<template>
  <div>
    <label :for="id">{{ label }}</label>
    <select :id="id" v-model="chosen" :disabled="disabled">
      <option :value="null">{{ placeholder ?? t('choose') }}</option>
      <option v-for="option in options" :key="option.value" :value="option.value">
        {{ option.title }}
      </option>
    </select>
  </div>
</template>

<script lang="ts" setup generic="T extends string | number">
import { computed, useId } from 'vue'
import { useI18n } from 'vue-i18n'

defineProps<{
  label: string
  options: { value: T; title: string }[]
  placeholder?: string
  disabled?: boolean
}>()

const { t } = useI18n()
const value = defineModel<T | null>({ required: true })
const chosen = computed({ get: () => value.value ?? null, set: (v) => (value.value = v) })
const id = useId()
</script>

<style scoped>
div {
  min-width: 0;
}

label {
  display: block;
  margin-bottom: 6px;
  font-size: 16px;
  line-height: 1.4;
  font-weight: 600;
}

select {
  width: 100%;
  min-height: 50px;
  padding: 10px 40px 10px 14px;
  border: 1.5px solid #8c9bb1;
  border-radius: 12px;
  background: #ffffff
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='%2350607a' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E")
    no-repeat right 12px center;
  color: var(--vb-text);
  font: inherit;
  font-size: 17px;
  text-overflow: ellipsis;
  appearance: none;
}

select:focus-visible {
  outline: 2px solid var(--vb-blue);
  outline-offset: 0;
  border-color: var(--vb-blue);
}
</style>
