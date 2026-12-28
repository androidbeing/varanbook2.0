<!-- A line with a switch at its end. -->
<template>
  <div class="row">
    <div>
      <label :for="id">{{ label }}</label>
      <p v-if="text" :id="`${id}-text`">{{ text }}</p>
    </div>
    <v-switch
      :id="id"
      :model-value="on"
      :disabled="busy"
      :aria-describedby="text ? `${id}-text` : undefined"
      color="primary"
      inset
      hide-details
      @update:model-value="turn(!!$event)"
    />
  </div>
</template>

<script lang="ts" setup>
import { ref, useId, watch } from 'vue'

const props = defineProps<{ label: string; value: boolean; text?: string; busy?: boolean }>()
const emit = defineEmits<{ change: [on: boolean] }>()
const id = useId()

const on = ref(props.value)
function turn(wanted: boolean) {
  on.value = wanted
  emit('change', wanted)
}
// It turns back if the change was not saved.
watch(
  () => [props.value, props.busy],
  () => {
    if (!props.busy) on.value = props.value
  },
)
</script>

<style scoped>
.row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 64px;
  border-bottom: 1px solid var(--vb-line);
}

.row > div:first-child {
  min-width: 0;
  padding: 8px 0;
}

.row :deep(.v-input) {
  flex: none;
}

/* Off must be as easy to see as on. */
.row :deep(.v-switch__track) {
  opacity: 1;
}

.row :deep(.v-selection-control:not(.v-selection-control--dirty) .v-switch__track) {
  background: #6b7890;
}

label {
  font-size: 17px;
  line-height: 1.4;
  cursor: pointer;
}

p {
  margin: 2px 0 0;
  color: var(--vb-quiet);
  font-size: 15px;
  line-height: 1.45;
}
</style>
