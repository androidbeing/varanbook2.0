<!-- A few lines of text with the label above. -->
<template>
  <div>
    <label :for="id">{{ label }}</label>
    <textarea :id="id" v-model="value" :rows="3" :maxlength="maxlength" :placeholder="placeholder" />
  </div>
</template>

<script lang="ts" setup>
import { useId } from 'vue'

defineProps<{ label: string; placeholder?: string; maxlength: number }>()
const value = defineModel<string>({ required: true })
const id = useId()
</script>

<style scoped>
label {
  display: block;
  margin-bottom: 6px;
  font-size: 16px;
  line-height: 1.4;
  font-weight: 600;
}

textarea {
  display: block;
  width: 100%;
  box-sizing: border-box;
  padding: 12px 14px;
  border: 1px solid #8c9bb1;
  border-radius: 12px;
  background: #ffffff;
  color: var(--vb-text);
  font: inherit;
  font-size: 17px;
  line-height: 1.45;
  resize: vertical;
}

textarea:focus {
  outline: 2px solid var(--vb-blue);
  outline-offset: -1px;
}

textarea::placeholder {
  color: var(--vb-quiet);
  opacity: 1;
}
</style>
