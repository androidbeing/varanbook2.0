<!-- M19 -->
<template>
  <PageState v-if="!sent" :failed="isError" @retry="refetch" />
  <InfoPanel v-else-if="!sent.items.length" :title="t('interests.noneSent')">
    <p>{{ t('interests.noneSentText') }}</p>
    <div><v-btn color="primary" to="/profiles">{{ t('interests.look') }}</v-btn></div>
  </InfoPanel>
  <template v-else>
    <ul class="vb-list">
      <InterestItem
        v-for="entry in sent.items"
        :key="entry.shortlist_id"
        :entry="entry"
        :remark="t('interests.went', { time: since(entry.created_at) })"
      >
        <div class="stand">
          <StatusTag :kind="KINDS[entry.status]">{{ t(`interests.status.${entry.status}`) }}</StatusTag>
          <v-btn v-if="entry.status === 'shortlisted'" variant="text" color="primary" @click="chosen = entry">
            {{ t('interests.takeBack') }}
          </v-btn>
          <v-btn v-else-if="entry.status === 'accepted'" variant="text" color="primary" :to="`/my-interests/${entry.profile.id}`">
            {{ t('interests.seeContact') }}
          </v-btn>
        </div>
      </InterestItem>
    </ul>
    <nav v-if="sent.pages > 1" :aria-label="t('interests.sent')">
      <v-btn variant="outlined" color="primary" :disabled="number === 1" @click="number--">{{ t('members.before') }}</v-btn>
      <span>{{ t('members.page', { page: number, pages: sent.pages }) }}</span>
      <v-btn variant="outlined" color="primary" :disabled="number >= sent.pages" @click="number++">{{ t('members.after') }}</v-btn>
    </nav>
  </template>
  <AskDialog
    :model-value="!!chosen"
    :title="t('interests.takeBackTitle', { name: chosen?.profile.full_name ?? '' })"
    :text="t('interests.takeBackText')"
    :button="t('interests.takeBack')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @update:model-value="chosen = null"
    @confirm="takeBack"
  />
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { shortlistApi } from '@/api/shortlist'
import AskDialog from '@/design/AskDialog.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import StatusTag from '@/design/StatusTag.vue'
import { useDates } from '@/design/useDates'
import type { InterestEntry } from '@/types'
import InterestItem from './InterestItem.vue'
import { useRefresh } from './useRefresh'

const { t } = useI18n()
const { since } = useDates()
const refresh = useRefresh()

const KINDS = { shortlisted: 'blue', accepted: 'good', rejected: 'plain' } as const

const number = ref(1)
const { data: sent, isError, refetch } = useQuery({
  queryKey: computed(() => ['sent', number.value]),
  queryFn: () => shortlistApi.sentInterests(number.value),
  placeholderData: keepPreviousData,
  staleTime: 0,
})
// The last one on a page may have been taken back.
watch(sent, (list) => {
  if (list && number.value > list.pages) number.value = Math.max(1, list.pages)
})

const chosen = ref<InterestEntry | null>(null)
const busy = ref(false)
const failed = ref(false)
watch(chosen, () => (failed.value = false))

async function takeBack() {
  busy.value = true
  failed.value = false
  try {
    await shortlistApi.delete(chosen.value!.shortlist_id)
    chosen.value = null
    void refresh()
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.stand,
nav {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 14px;
}

.stand {
  justify-content: space-between;
  min-height: 44px;
}

nav {
  margin-top: 18px;
  font-size: 16px;
}
</style>
