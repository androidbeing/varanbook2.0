<!-- The families who both accepted, whoever wrote first. -->
<template>
  <PageState v-if="!families" :failed="isError" @retry="refetch" />
  <InfoPanel v-else-if="!families.length" :title="t('interests.noneConnected')">
    <p>{{ t('interests.noneConnectedText') }}</p>
  </InfoPanel>
  <ul v-else class="vb-list">
    <InterestItem
      v-for="entry in families"
      :key="entry.shortlist_id"
      :entry="entry"
      :to="`/my-interests/${entry.profile.id}`"
      :remark="entry.profile.mobile ?? t('person.noPhone')"
    />
  </ul>
</template>

<script lang="ts" setup>
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { shortlistApi } from '@/api/shortlist'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import type { InterestEntry } from '@/types'
import InterestItem from './InterestItem.vue'

const { t } = useI18n()
const { data: families, isError, refetch } = useQuery({
  queryKey: ['connected'],
  queryFn: async () => {
    const [sent, received] = await Promise.all([
      shortlistApi.sentInterests(1, 100, 'accepted'),
      shortlistApi.receivedInterests(1, 100, 'accepted'),
    ])
    // Two families may each have written to the other.
    const byFamily = new Map<string, InterestEntry>()
    for (const entry of [...sent.items, ...received.items]) {
      if (entry.status === 'accepted') byFamily.set(entry.profile.id, entry)
    }
    return [...byFamily.values()].sort((a, b) => b.created_at.localeCompare(a.created_at))
  },
  staleTime: 0,
})
</script>
