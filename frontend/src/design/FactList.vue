<!-- Names and values, one below the other. Without a value, the row is left out. -->
<template>
  <dl>
    <div v-for="fact in facts.filter((f) => f.value)" :key="fact.name">
      <dt>{{ fact.name }}</dt>
      <dd>{{ fact.value }}</dd>
    </div>
  </dl>
</template>

<script lang="ts">
export interface Fact {
  name: string
  value?: string | number | null
}
</script>

<script lang="ts" setup>
defineProps<{ facts: Fact[] }>()
</script>

<style scoped>
dl {
  margin: 0;
  font-size: 16px;
  line-height: 1.45;
}

div {
  display: flex;
  gap: 12px;
  padding: 11px 0;
  border-bottom: 1px solid var(--vb-line);
}

dt {
  flex: 1 1 0;
  min-width: 0;
  color: var(--vb-quiet);
}

dd {
  flex: 1.3 1 0;
  min-width: 0;
  margin: 0;
  font-weight: 600;
  overflow-wrap: anywhere;
}
</style>
