<!-- M22 -->
<template>
  <PageHeader :title="t('messages.title')" :back="{ title: t('nav.home'), to: '/home' }" />
  <div class="vb-page page">
    <ApprovalNotice v-if="me && isUnapproved" :profile="me" @asked="refetchMe()" />
    <PageState v-else-if="messages === undefined" :failed="isError" @retry="refetch" />
    <InfoPanel v-else-if="!groups.length" :title="t('messages.none')"><p>{{ t('messages.noneText') }}</p></InfoPanel>
    <section v-for="group in groups" v-else :key="group.title">
      <h2>{{ group.title }}</h2>
      <ul class="vb-list">
        <li v-for="(line, n) in group.lines" :key="n">
          <component :is="line.to ? RouterLink : 'div'" class="line" :to="line.to">
            <AppIcon :name="line.icon" :size="24" />
            <span>
              <strong>{{ line.title }}</strong>
              <span v-if="line.body" class="body">{{ line.body }}</span>
              <span class="time">{{ line.time }}</span>
            </span>
            <AppIcon v-if="line.to" name="next" :size="20" />
          </component>
        </li>
      </ul>
    </section>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import ApprovalNotice from '@/components/profiles/ApprovalNotice.vue'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import type { IconName } from '@/design/icons'
import { useDates } from '@/design/useDates'
import type { Message } from '@/types'
import { useMe } from './useMe'

const { t } = useI18n()
const { day, since } = useDates()
const { me, refetchMe, isUnapproved, mayLook } = useMe()

const { data: messages, isError, refetch } = useQuery({
  queryKey: ['messages'],
  queryFn: matchesApi.messages,
  enabled: mayLook,
  staleTime: 0,
})

interface Line {
  icon: IconName
  title: string
  body?: string | null
  to?: string
}

function lineOf(m: Message): Line | null {
  const name = m.name || '—'
  const date = m.ends_at ? day(m.ends_at) : ''
  switch (m.kind) {
    case 'interest_received':
      return { icon: 'heart', title: t('messages.received', { name }), to: `/profiles/${m.profile_id}` }
    case 'interest_accepted':
      return { icon: 'check', title: t('messages.accepted', { name }), to: `/my-interests/${m.profile_id}` }
    case 'announcement':
      return { icon: 'building', title: m.title ?? '', body: m.body }
    case 'plan_started':
      return { icon: 'check', title: t('messages.planStarted', { date }), to: '/membership' }
    case 'payment_not_found':
      return { icon: 'pay', title: t('messages.paymentNotFound'), to: '/membership' }
    case 'plan_ending':
      return { icon: 'clock', title: t('messages.planEnding', { date }), to: '/membership' }
    case 'plan_ended':
      return { icon: 'clock', title: t('messages.planEnded', { date }), to: '/membership' }
    default:
      return null // from a newer server
  }
}

const isToday = (moment: string) => new Date(moment).toDateString() === new Date().toDateString()

const groups = computed(() => {
  const parts = [
    { title: t('messages.today'), lines: [] as (Line & { time: string })[] },
    { title: t('messages.earlier'), lines: [] as (Line & { time: string })[] },
  ]
  for (const message of messages.value ?? []) {
    const line = lineOf(message)
    const today = isToday(message.at)
    if (line) parts[today ? 0 : 1].lines.push({ ...line, time: today ? since(message.at) : day(message.at) })
  }
  return parts.filter((part) => part.lines.length)
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 24px;
  max-width: 760px;
}

.line {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 14px 0;
  border-bottom: 1px solid var(--vb-line);
  color: var(--vb-text);
  font-size: 16px;
  line-height: 1.45;
  text-decoration: none;
}

.line :deep(svg:first-child) {
  flex: none;
  color: var(--vb-blue);
}

.line > span {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  overflow-wrap: anywhere;
}

strong {
  font-size: 17px;
  font-weight: 600;
}

.body {
  white-space: pre-line;
}

.time {
  color: var(--vb-quiet);
  font-size: 15px;
}
</style>
