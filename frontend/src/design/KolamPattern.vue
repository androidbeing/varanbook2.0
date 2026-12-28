<!-- A kolam drawing for page headers. It fades out towards the text. -->
<template>
  <svg class="kolam" aria-hidden="true" width="100%" height="100%">
    <defs>
      <pattern :id="`${id}-dots`" width="56" height="56" patternUnits="userSpaceOnUse">
        <path
          d="M0 28C14 0 42 0 56 28M0 28C14 56 42 56 56 28M28 0C0 14 0 42 28 56M28 0C56 14 56 42 28 56"
          fill="none"
          stroke="#8FC1F5"
          stroke-opacity="0.5"
          stroke-width="1.6"
        />
        <circle cx="28" cy="28" r="2.4" fill="#FFFFFF" fill-opacity="0.6" />
      </pattern>
      <linearGradient :id="`${id}-fade`" x1="0.5" y1="0.45" x2="1" y2="0">
        <stop offset="0" stop-color="#FFFFFF" stop-opacity="0" />
        <stop offset="1" stop-color="#FFFFFF" />
      </linearGradient>
      <mask :id="`${id}-mask`">
        <rect width="100%" height="100%" :fill="`url(#${id}-fade)`" />
      </mask>
    </defs>
    <rect width="100%" height="100%" :fill="`url(#${id}-dots)`" :mask="`url(#${id}-mask)`" />
  </svg>
</template>

<script lang="ts" setup>
import { useId } from 'vue'

const id = useId()
</script>

<style scoped>
.kolam {
  position: absolute;
  inset: 0;
  pointer-events: none;
}
</style>
