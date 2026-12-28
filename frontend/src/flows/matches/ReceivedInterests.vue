<!-- M18 -->
<template>
  <PageState v-if="!waiting" :failed="isError" @retry="refetch" />
  <InfoPanel v-else-if="!waiting.items.length" :title="t('interests.noneReceived')">
    <p>{{ t('interests.noneReceivedText') }}</p>
  </InfoPanel>
  <ul v-else class="vb-list">
    <InterestItem
      v-for="entry in waiting.items"
      :key="entry.shortlist_id"
      :entry="entry"
      :remark="t('interests.came', { time: since(entry.created_at) })"
    >
      <blockquote v-if="entry.note">{{ entry.note }}</blockquote>
      <AnswerButtons
        :interest-id="entry.shortlist_id"
        @answered="(answer) => answer === 'accepted' && router.push(`/my-interests/${entry.profile.id}`)"
      />
    </InterestItem>
  </ul>
</template>

<script lang="ts" setup>
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import { useDates } from '@/design/useDates'
import AnswerButtons from './AnswerButtons.vue'
import InterestItem from './InterestItem.vue'
import { useWaiting } from './useWaiting'

const { t } = useI18n()
const { since } = useDates()
const router = useRouter()
const { data: waiting, isError, refetch } = useWaiting()
</script>

<style scoped>
blockquote {
  margin: 0;
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--vb-pale);
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
