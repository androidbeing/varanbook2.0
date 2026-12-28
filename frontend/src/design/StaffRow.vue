<!--
  A row of StaffTable, with a <th scope="row"> first. In the list, a cell with
  class "line" gets its own line, and one with "end" stands at the right. A
  "data-head" is shown there before what a cell says.
-->
<template>
  <tr role="row" :class="{ stacked }"><slot /></tr>
</template>

<script lang="ts" setup>
import { inject } from 'vue'
import { STACKED } from './stacked'

const stacked = inject(STACKED)
</script>

<style scoped>
tr {
  border-bottom: 1px solid var(--vb-line);
}

tr > :slotted(*) {
  padding: 12px 14px;
  text-align: left;
}

tr > :slotted(th) {
  font-weight: 600;
}

.stacked {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  padding: 14px 0;
}

.stacked > :slotted(*) {
  padding: 0;
}

.stacked > :slotted([data-head])::before {
  content: attr(data-head) ': ';
}

.stacked > :slotted(.line) {
  flex: 1 0 100%;
}

.stacked > :slotted(.end) {
  margin-left: auto;
}
</style>
