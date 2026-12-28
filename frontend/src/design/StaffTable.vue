<!--
  A table that becomes a list where the columns do not fit. The rows are StaffRow.
-->
<template>
  <table :class="{ stacked }" role="table">
    <thead role="rowgroup">
      <tr role="row">
        <th v-for="head in heads" :key="head" scope="col" role="columnheader">{{ head }}</th>
      </tr>
    </thead>
    <tbody role="rowgroup"><slot /></tbody>
  </table>
</template>

<script lang="ts" setup>
import { computed, provide } from 'vue'
import { useI18n } from 'vue-i18n'
import { useDisplay } from 'vuetify'
import { STACKED } from './stacked'

const props = defineProps<{ heads: string[] }>()

const { locale } = useI18n()
const { width } = useDisplay()
const stacked = computed(
  () => width.value < (locale.value === 'ta' && props.heads.length >= 5 ? 1100 : 600),
)
provide(STACKED, stacked)
</script>

<style scoped>
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 16px;
  line-height: 1.45;
}

thead th {
  padding: 10px 14px;
  border-bottom: 2px solid var(--vb-blue);
  color: var(--vb-quiet);
  font-size: 15px;
  font-weight: 600;
  text-align: left;
}

/* The list keeps its roles, so screen readers still hear a table. */
.stacked,
.stacked tbody {
  display: block;
}

.stacked thead {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
