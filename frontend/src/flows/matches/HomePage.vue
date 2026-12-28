<!-- M12, and W01 on a computer. -->
<template>
  <PageHeader :title="greeting" :subtitle="centre?.tenant_name ?? undefined" />
  <div class="vb-page page">
    <InfoPanel v-if="hasNone" :title="t('home.noProfile')">
      <p>{{ t('home.noProfileText') }}</p>
      <div><v-btn color="primary" to="/profile-steps/1">{{ t('home.start') }}</v-btn></div>
    </InfoPanel>
    <ApprovalNotice v-if="me && isUnapproved" :profile="me" @asked="refetchMe()" />

    <router-link v-if="waiting?.total" class="answer" to="/my-interests?tab=received">
      <AppIcon name="heart" :size="28" />
      <span class="words">
        <strong>{{ t('home.waiting', { n: waiting.total }, waiting.total) }}</strong>
        <span v-if="oldest">{{ t('home.oldest', { time: since(oldest) }) }}</span>
      </span>
      <AppIcon name="next" :size="22" />
    </router-link>

    <section v-if="mayLook && !hasNone">
      <div class="head">
        <h2>{{ t('home.matches') }}</h2>
        <router-link class="vb-link" to="/profiles">{{ t('home.all') }}</router-link>
      </div>
      <PageState v-if="!page" :failed="isError" @retry="refetch" />
      <p v-else-if="!page.items.length">{{ t('matches.nobodyText') }}</p>
      <ul v-else>
        <li v-for="match in page.items" :key="match.profile.id">
          <PersonRow tile :match="match" :to="`/profiles/${match.profile.id}`" />
        </li>
      </ul>
    </section>

    <InfoPanel v-if="me && done < 100" :title="t(me.horoscope_key ? 'home.improve' : 'home.horoscope')">
      <p>{{ t(me.horoscope_key ? 'home.improveText' : 'home.horoscopeText') }}</p>
      <div class="done">
        <v-progress-linear :model-value="done" color="primary" height="10" rounded aria-hidden="true" />
        <strong>{{ t('home.done', { n: done }) }}</strong>
      </div>
      <div><v-btn color="primary" :to="step ? `/profile-steps/${step}` : '/my-profile'">{{ t('home.add') }}</v-btn></div>
    </InfoPanel>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import { membershipApi } from '@/api/membership_plans'
import { shortlistApi } from '@/api/shortlist'
import ApprovalNotice from '@/components/profiles/ApprovalNotice.vue'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import { useDates } from '@/design/useDates'
import { completion, nextStep } from '@/flows/join/progress'
import { useAuthStore } from '@/stores/auth'
import PersonRow from './PersonRow.vue'
import { useMe } from './useMe'

const { t } = useI18n()
const { since } = useDates()
const auth = useAuthStore()
const { me, refetchMe, hasNone, isUnapproved, mayLook } = useMe()

const greeting = computed(() => {
  const hour = new Date().getHours()
  const part = hour < 12 ? 'morning' : hour < 17 ? 'afternoon' : 'evening'
  return t(`home.${part}`, { name: auth.user?.full_name?.split(' ')[0] ?? '' })
})
const done = computed(() => (me.value ? completion(me.value) : 100))
const step = computed(() => (me.value ? nextStep(me.value) : null))
const looking = computed(() => mayLook.value && !hasNone.value)

// The page does without the name.
const { data: centre } = useQuery({ queryKey: ['payment-info'], queryFn: membershipApi.getPaymentInfo })
const { data: waiting } = useQuery({
  queryKey: ['waiting'],
  queryFn: () => shortlistApi.receivedInterests(1, 100, 'shortlisted'),
  enabled: looking,
  staleTime: 0,
})
// The newest come first, so the oldest is known only if all of them are here.
const oldest = computed(() => {
  const { items = [], total } = waiting.value ?? {}
  return items.length === total ? items[items.length - 1]?.created_at : undefined
})
const { data: page, isError, refetch } = useQuery({
  queryKey: ['matches', 'home'],
  queryFn: () => matchesApi.list({ page: 1, size: 4 }),
  enabled: looking,
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.answer {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 18px 20px;
  border-radius: 16px;
  background: var(--vb-rose);
  color: #ffffff;
  font-size: 16px;
  line-height: 1.4;
  text-decoration: none;
}

.words {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.words strong {
  font-size: 19px;
  line-height: 1.3;
  font-weight: 600;
}

.head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 4px 16px;
}

.head .vb-link {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  font-size: 16px;
}

section p {
  margin: 8px 0 0;
  font-size: 16px;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

.done {
  display: flex;
  align-items: center;
  gap: 12px;
}

.done strong {
  flex: none;
  max-width: 55%;
  font-size: 14px;
  font-weight: 600;
}

@media (min-width: 1100px) {
  ul {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 20px;
    margin-top: 12px;
  }
}
</style>
