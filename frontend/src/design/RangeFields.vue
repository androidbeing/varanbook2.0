<!-- "From" and "to", next to each other. Moves the other end along when they would cross. -->
<template>
  <div class="range">
    <SelectField
      :model-value="from"
      :label="fromLabel"
      :placeholder="t('any')"
      :options="options"
      @update:model-value="emit('change', $event, $event != null && to != null && $event > to ? $event : to)"
    />
    <SelectField
      :model-value="to"
      :label="toLabel"
      :placeholder="t('any')"
      :options="options"
      @update:model-value="emit('change', $event != null && from != null && $event < from ? $event : from, $event)"
    />
  </div>
</template>

<script lang="ts">
export const AGES = Array.from({ length: 53 }, (_, i) => ({ value: 18 + i, title: String(18 + i) }))
</script>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'
import SelectField from './SelectField.vue'

defineProps<{
  fromLabel: string
  toLabel: string
  from: number | null
  to: number | null
  options: { value: number; title: string }[]
}>()
const emit = defineEmits<{ change: [from: number | null, to: number | null] }>()
const { t } = useI18n()
</script>

<style scoped>
.range {
  display: flex;
  gap: 10px;
}

.range > * {
  flex: 1 1 0;
}
</style>
