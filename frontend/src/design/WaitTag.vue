<!-- How long something has waited. It turns rose after two days. -->
<template>
  <StatusTag :kind="isLate(since) ? 'late' : 'blue'">{{ waited(since) }}</StatusTag>
</template>

<script lang="ts" setup>
import StatusTag from './StatusTag.vue'
import { isLate, useDates } from './useDates'

defineProps<{ since: string }>()
const { waited } = useDates()
</script>
