<template>
  <svg
    aria-hidden="true"
    viewBox="0 0 24 24"
    :width="size"
    :height="size"
    fill="none"
    stroke="currentColor"
    stroke-width="1.9"
    stroke-linecap="round"
    stroke-linejoin="round"
  >
    <path :d="icons[name]" />
  </svg>
</template>

<script lang="ts" setup>
import { icons, type IconName } from './icons'

withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 22 })
</script>

<style scoped>
svg {
  flex: none;
}
</style>
