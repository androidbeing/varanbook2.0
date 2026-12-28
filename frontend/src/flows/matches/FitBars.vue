<!-- How many of the member's own choices someone fits. -->
<template>
  <span class="fit">
    <span class="bars" aria-hidden="true"><i v-for="(_, n) in fit" :key="n" :class="{ on: n < count }" /></span>
    <span :class="['words', { strong }]">{{ t('person.fits', { n: count, all: fit.length }) }}</span>
  </span>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Match } from '@/types'

const props = defineProps<{ fit: Match['fit']; strong?: boolean }>()
const { t } = useI18n()
const count = computed(() => props.fit.filter((c) => c.fits).length)
</script>

<style scoped>
.fit {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
}

.bars {
  display: flex;
  flex: none;
  gap: 3px;
}

i {
  width: 18px;
  height: 5px;
  border-radius: 3px;
  background: #c9d6e6;
}

i.on {
  background: var(--vb-blue);
}

/* Many choices, on a narrow row. */
i:nth-last-child(n + 8),
i:nth-last-child(n + 8) ~ i {
  width: 10px;
}

.words {
  font-size: 14px;
  line-height: 1.4;
}

.strong {
  font-size: 18px;
  font-weight: 600;
}
</style>
