<!-- One interest in a list, with what can be done about it in the slot. -->
<template>
  <li>
    <PersonRow plain :match="match" :to="to ?? `/profiles/${entry.profile.id}`" :remark="remark" />
    <slot />
  </li>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import type { InterestEntry, Match } from '@/types'
import PersonRow from './PersonRow.vue'

const props = defineProps<{ entry: InterestEntry; remark: string; to?: string }>()
const match = computed<Match>(() => ({
  profile: props.entry.profile,
  photo_url: props.entry.photo_url,
  fit: [],
  interest: null,
}))
</script>

<style scoped>
li {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px 0;
  border-bottom: 1px solid var(--vb-line);
  font-size: 16px;
  line-height: 1.5;
}

li :slotted(p) {
  margin: 0;
}
</style>
