<!-- A pale box for a side note. "late" is only for what needs the person. -->
<template>
  <section :class="{ late }">
    <h2 v-if="title">{{ title }}</h2>
    <slot />
  </section>
</template>

<script lang="ts" setup>
defineProps<{ title?: string; late?: boolean }>()
</script>

<style scoped>
section {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px 18px;
  border-radius: 16px;
  background: var(--vb-pale);
  font-size: 16px;
  line-height: 1.5;
}

h2 {
  margin: 0;
  color: var(--vb-deep);
  font-size: 18px;
  line-height: 1.35;
  font-weight: 600;
}

.late {
  background: var(--vb-rose-pale);
}

.late h2 {
  color: var(--vb-rose);
}

section :slotted(p) {
  margin: 0;
}
</style>
