<!-- Parts of a page, one at a time. Put each part in an element with role="tabpanel". -->
<template>
  <div role="tablist" :aria-label="label" :class="{ many: options.length > 3 }">
    <button
      v-for="(option, i) in options"
      :id="`tab-${option.value}`"
      :key="option.value"
      ref="buttons"
      type="button"
      role="tab"
      :aria-selected="option.value === value"
      :tabindex="option.value === value ? 0 : -1"
      @click="value = option.value"
      @keydown.right.prevent="move(i + 1)"
      @keydown.left.prevent="move(i - 1)"
    >
      {{ option.title }}
    </button>
  </div>
</template>

<script lang="ts" setup generic="T extends string">
import { ref } from 'vue'

const props = defineProps<{ label: string; options: { value: T; title: string }[] }>()
const value = defineModel<T>({ required: true })
const buttons = ref<HTMLElement[]>([])

function move(to: number) {
  const next = (to + props.options.length) % props.options.length
  value.value = props.options[next].value
  buttons.value[next]?.focus()
}
</script>

<style scoped>
div {
  display: flex;
  border-bottom: 1px solid var(--vb-line);
}

button {
  flex: 1 1 0;
  min-height: 48px;
  padding: 10px 8px;
  border: 0;
  border-bottom: 3px solid transparent;
  background: none;
  color: var(--vb-quiet);
  font: inherit;
  font-size: 16px;
  line-height: 1.3;
  font-weight: 500;
  cursor: pointer;
}

button[aria-selected='true'] {
  border-bottom-color: var(--vb-blue);
  color: var(--vb-blue);
  font-weight: 600;
}

/* A longer word takes more of the row than a short one. */
.many button {
  flex-basis: auto;
}

/* Two rows where four long Tamil words do not fit. */
@media (max-width: 1100px) {
  :lang(ta) .many {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
}
</style>
