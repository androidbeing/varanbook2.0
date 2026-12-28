<!-- A short state in a coloured box. "late" is only for what needs someone. -->
<template>
  <span :class="kind"><slot /></span>
</template>

<script lang="ts" setup>
defineProps<{ kind: 'late' | 'good' | 'plain' | 'blue' }>()
</script>

<style scoped>
span {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 15px;
  line-height: 1.35;
  font-weight: 600;
}

.late {
  background: var(--vb-rose-pale);
  color: var(--vb-rose);
}

.good {
  background: #e2f3e8;
  color: var(--vb-green);
}

.plain {
  background: #e9eef5;
  color: var(--vb-text);
}

.blue {
  background: var(--vb-pale);
  color: var(--vb-deep);
}
</style>
