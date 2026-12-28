<!-- A text field with its label above it, where the label stays readable. -->
<template>
  <div>
    <label :for="id">{{ label }}</label>
    <v-text-field :id="id" v-model="value" v-bind="$attrs" variant="outlined" hide-details="auto" />
  </div>
</template>

<script lang="ts" setup>
import { useId } from 'vue'

defineOptions({ inheritAttrs: false })
defineProps<{ label: string }>()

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

/* The same box and ink as SelectField. */
div :deep(.v-field) {
  border-radius: 12px;
}

div :deep(.v-input:not(.v-input--error) .v-field:not(.v-field--focused) .v-field__outline) {
  --v-field-border-opacity: 1;
  color: #8c9bb1;
}

div :deep(.v-field__input) {
  color: var(--vb-text);
  font-size: 17px;
  opacity: 1;
}

div :deep(.v-field__input::placeholder) {
  color: var(--vb-quiet);
  opacity: 1;
}

/* Hints are too pale to read otherwise. */
div :deep(.v-input:not(.v-input--error) .v-messages) {
  opacity: 1;
  color: var(--vb-quiet);
}
</style>
