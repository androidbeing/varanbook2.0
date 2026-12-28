<!-- One choice of a few, each on its own row. -->
<template>
  <fieldset>
    <legend :class="{ 'd-sr-only': hideLabel }">{{ label }}</legend>
    <label v-for="option in options" :key="option.value" :class="{ on: value === option.value }">
      <input v-model="value" type="radio" :name="name" :value="option.value" />
      <span>{{ option.title }}<small v-if="option.text">{{ option.text }}</small></span>
    </label>
  </fieldset>
</template>

<script lang="ts" setup generic="T extends string">
import { useId } from 'vue'

defineProps<{ label: string; options: { value: T; title: string; text?: string }[]; hideLabel?: boolean }>()

const value = defineModel<T>({ required: true })
const name = useId()
</script>

<style scoped>
fieldset {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  margin-bottom: 12px;
  padding: 0;
  font-size: 21px;
  line-height: 1.3;
  font-weight: 700;
}

label {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 56px;
  padding: 12px 14px;
  border: 1.5px solid #b9c6d8;
  border-radius: 12px;
  font-size: 17px;
  line-height: 1.35;
  font-weight: 500;
  cursor: pointer;
}

label.on {
  border-color: var(--vb-blue);
  background: var(--vb-pale);
  font-weight: 600;
}

small {
  display: block;
  color: var(--vb-quiet);
  font-size: 15px;
  font-weight: 400;
}

input {
  flex: none;
  width: 24px;
  height: 24px;
  margin: 0;
  accent-color: var(--vb-blue);
}
</style>
