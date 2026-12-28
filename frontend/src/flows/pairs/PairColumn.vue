<!-- The pairs in one place, those who wait longest first. -->
<template>
  <section v-if="!isUnknown">
    <div class="top">
      <strong v-if="data">{{ total }}</strong>
      <h2>{{ t(`pairs.place.${place}`) }}</h2>
    </div>
    <PageState v-if="!data" :failed="isError" @retry="refetch" />
    <p v-else-if="!total">{{ t('pairs.none') }}</p>
    <button v-for="pair in pairs" :key="pair.id" type="button" class="pair" @click="emit('open', pair, isOld)">
      <strong>{{ t(place === 'waiting' ? 'pairs.to' : 'pairs.and', { one: pair.sender.name, two: pair.recipient.name }) }}</strong>
      <WaitTag v-if="place === 'waiting'" :since="pair.created_at" />
      <span v-else-if="pair.note">{{ pair.note }}</span>
      <span v-else>{{ t('pairs.since', { date: day(pair.updated_at) }) }}</span>
    </button>
    <v-btn v-if="hasNextPage" variant="text" color="primary" :loading="isFetchingNextPage" @click="fetchNextPage()">
      {{ t('pairs.more') }}
    </v-btn>
  </section>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useInfiniteQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { pairsApi, type Pair, type PairPlace } from '@/api/pairs'
import PageState from '@/design/PageState.vue'
import WaitTag from '@/design/WaitTag.vue'
import { useDates } from '@/design/useDates'

const props = defineProps<{ place: PairPlace }>()
const emit = defineEmits<{ open: [pair: Pair, isOld: boolean] }>()
const { t } = useI18n()
const { day } = useDates()

const { data, isError, refetch, hasNextPage, isFetchingNextPage, fetchNextPage } = useInfiniteQuery({
  queryKey: ['pairs', props.place],
  queryFn: ({ pageParam }) => pairsApi.list(props.place, pageParam),
  initialPageParam: 1,
  getNextPageParam: (last) => (last.page < last.pages ? last.page + 1 : undefined),
  staleTime: 0,
})
const pairs = computed(() => data.value?.pages.flatMap((page) => page.items) ?? [])
const total = computed(() => data.value?.pages[0].total ?? 0)
const isOld = computed(() => !!data.value?.pages[0].isOld)
const isUnknown = computed(() => isOld.value && (props.place === 'meeting' || props.place === 'fixed'))
</script>

<style scoped>
section {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.top {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding-top: 10px;
  border-top: 3px solid var(--vb-blue);
}

.top strong {
  font-size: 28px;
  line-height: 1.1;
}

.top h2 {
  font-size: 17px;
  line-height: 1.35;
  font-weight: 600;
}

p {
  margin: 0;
  color: var(--vb-quiet);
  font-size: 16px;
}

.pair {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  padding: 14px;
  border: 0;
  border-radius: 12px;
  background: var(--vb-pale);
  color: var(--vb-text);
  font: inherit;
  font-size: 16px;
  line-height: 1.4;
  text-align: left;
  overflow-wrap: anywhere;
  cursor: pointer;
}

.pair strong {
  font-size: 17px;
  font-weight: 600;
}
</style>
