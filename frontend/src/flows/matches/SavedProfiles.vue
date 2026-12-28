<!-- M21 -->
<template>
  <p class="lock"><AppIcon name="lock" :size="22" />{{ t('matches.savedPrivate') }}</p>
  <PageState v-if="saved === undefined" :failed="isError" @retry="refetch" />
  <InfoPanel v-else-if="!saved?.length" :title="t('matches.savedNone')">
    <p>{{ t('matches.savedNoneText') }}</p>
  </InfoPanel>
  <ul v-else class="vb-list">
    <li v-for="match in saved" :key="match.profile.id">
      <PersonRow :match="match" :to="`/profiles/${match.profile.id}`" :remark="t('matches.savedOn', { time: since(match.saved_at) })" />
    </li>
  </ul>
</template>

<script lang="ts" setup>
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import { useDates } from '@/design/useDates'
import PersonRow from './PersonRow.vue'

const { t } = useI18n()
const { since } = useDates()
const { data: saved, isError, refetch } = useQuery({ queryKey: ['saved'], queryFn: matchesApi.saved, staleTime: 0 })
</script>

<style scoped>
.lock {
  display: flex;
  gap: 10px;
  margin: 0 0 8px;
  font-size: 16px;
  line-height: 1.5;
}
</style>
