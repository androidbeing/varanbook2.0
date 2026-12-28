<!-- C04, or C07 while the person waits for the centre's decision. -->
<template>
  <PageHeader :title="title" :subtitle="subtitle" :back="{ title: t('member.back'), to: back }" />
  <div class="vb-page">
    <PageState
      v-if="!profile || overviewPending"
      :failed="isError || overviewFailed"
      :text="isMissing ? t('member.notFound') : undefined"
      @retry="refetchAll"
    />
    <SideBySide v-else>
      <template #first>
        <MemberPhotos :key="profile.id" :name="name" :keys="profile.photo_keys ?? []" />
        <MemberActions v-if="!isWaiting" :profile="profile" :name="name" />
      </template>
      <ReviewPanel v-if="isWaiting" :profile="profile" :name="name" :overview="overview ?? null" />
      <MemberTabs v-else :profile="profile" :name="name" :overview="overview ?? null" />
    </SideBySide>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import { profilesApi } from '@/api/profiles'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SideBySide from '@/design/SideBySide.vue'
import { nameAndAge, useDates } from '@/design/useDates'
import MemberActions from './MemberActions.vue'
import MemberPhotos from './MemberPhotos.vue'
import MemberTabs from './MemberTabs.vue'
import ReviewPanel from './ReviewPanel.vue'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const { waited } = useDates()

const {
  data: profile,
  isError,
  error,
  refetch,
} = useQuery({
  queryKey: computed(() => ['profile', props.id]),
  queryFn: () => profilesApi.get(props.id),
  staleTime: 0,
})
const {
  data: overview,
  isPending: overviewPending,
  isError: overviewFailed,
  refetch: refetchOverview,
} = useQuery({
  queryKey: computed(() => ['member', props.id]),
  queryFn: () => centreApi.member(props.id),
  staleTime: 0,
})
const refetchAll = () => Promise.all([refetch(), refetchOverview()])

const isMissing = computed(() => (error.value as any)?.response?.status === 404)
const isWaiting = computed(() => profile.value?.status === 'pending')
const name = computed(() => profile.value?.full_name || '—')
const title = computed(() =>
  profile.value ? nameAndAge(name.value, profile.value.date_of_birth) : t('members.title'),
)
const subtitle = computed(() =>
  isWaiting.value
    ? `${t('member.new')} · ${t('member.waited', { time: waited(profile.value!.created_at) })}`
    : undefined,
)

// The list as it was, with its search and page.
const previous = history.state?.back
const back = typeof previous === 'string' && previous.startsWith('/members?') ? previous : '/members'
</script>
