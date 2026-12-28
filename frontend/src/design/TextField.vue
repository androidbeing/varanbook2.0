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
</style>
