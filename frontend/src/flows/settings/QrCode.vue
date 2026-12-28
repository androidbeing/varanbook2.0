<template>
  <svg :viewBox="`0 0 ${code.size} ${code.size}`" role="img" :aria-label="label" shape-rendering="crispEdges">
    <rect width="100%" height="100%" fill="#ffffff" />
    <path :d="path" fill="#14233a" />
  </svg>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { encode } from 'uqr'

const props = defineProps<{ text: string; label: string }>()

// Phones need four empty squares around it. "M" can still be read if a little is hidden.
const code = computed(() => encode(props.text, { ecc: 'M', border: 4 }))
const path = computed(() =>
  code.value.data
    .flatMap((row, y) => row.map((isDark, x) => (isDark ? `M${x} ${y}h1v1h-1z` : '')))
    .join(''),
)
</script>
