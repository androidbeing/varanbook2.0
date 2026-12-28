<!-- Overview, profile, interests and payments of one member. -->
<template>
  <InfoPanel v-if="profile.status === 'declined'" :title="t('member.told')">
    <p class="typed">{{ profile.decline_reason }}</p>
    <p>{{ t(profile.decline_final ? 'member.mayNotAsk' : 'member.mayAsk') }}</p>
  </InfoPanel>
  <TabBar v-model="tab" :label="t('member.tabs')" :options="tabs" />
  <div class="panel" role="tabpanel" :aria-labelledby="`tab-${tab}`">
    <template v-if="tab === 'profile'">
      <section v-for="section in facts.sections(profile, overview)" :key="section.title">
        <h2>{{ section.title }}</h2>
        <FactList :facts="section.facts" />
      </section>
      <HoroscopeLink v-if="profile.horoscope_key" :file="profile.horoscope_key" />
      <div>
        <v-btn variant="outlined" color="primary" :to="`/members/${profile.id}/steps/1`">{{ t('member.edit') }}</v-btn>
      </div>
      <div><v-btn variant="text" color="error" @click="deleting = true">{{ t('member.delete') }}</v-btn></div>
    </template>

    <InfoPanel v-else-if="!overview"><p>{{ t('member.later') }}</p></InfoPanel>

    <template v-else-if="tab === 'overview'">
      <FactList :facts="summary" />
      <section>
        <h2>{{ t('member.activity') }}</h2>
        <FactList v-if="activity.length" :facts="activity" />
        <p v-else>{{ t('member.noActivity') }}</p>
      </section>
      <StaffNotes :profile-id="profile.id" :notes="overview.notes" />
    </template>

    <template v-else-if="tab === 'interests'">
      <ul v-if="overview.interests.length">
        <li v-for="interest in overview.interests" :key="interest.id">
          <router-link class="vb-link" :to="`/members/${interest.profile_id}`">
            {{ t(interest.sent ? 'member.sentTo' : 'member.gotFrom', { name: interest.name }) }}
          </router-link>
          <span>{{ t(`member.interest.${interest.status}`) }} · {{ day(interest.created_at) }}</span>
        </li>
      </ul>
      <p v-else>{{ t('member.noActivity') }}</p>
    </template>

    <template v-else>
      <ul v-if="overview.plans.length">
        <li v-for="plan in overview.plans" :key="plan.id">
          <strong>{{ planName(plan) }} · {{ rupees(plan.price_paid_inr) }}</strong>
          <span>{{ t(`member.planStatus.${plan.status}`, { date: day(plan.expires_at) }) }}</span>
        </li>
      </ul>
      <p v-else>{{ t('member.noActivity') }}</p>
      <div><v-btn variant="outlined" color="primary" :to="`/payments/cash?member=${profile.user_id}`">{{ t('payments.cash') }}</v-btn></div>
    </template>
  </div>

  <AskDialog
    v-model="deleting"
    serious
    :title="t('member.deleteTitle', { name })"
    :text="t('member.deleteText')"
    :button="t('member.delete')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @confirm="remove"
  />
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { profilesApi } from '@/api/profiles'
import AskDialog from '@/design/AskDialog.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import TabBar from '@/design/TabBar.vue'
import { useDates } from '@/design/useDates'
import type { MemberOverview, MemberPlan, Profile } from '@/types'
import { rupees, usePlanWords } from '@/flows/payments/useMoney'
import HoroscopeLink from './HoroscopeLink.vue'
import StaffNotes from './StaffNotes.vue'
import { useFacts } from './useFacts'

const props = defineProps<{ profile: Profile; name: string; overview: MemberOverview | null }>()
const { t } = useI18n()
const { day } = useDates()
const facts = useFacts()
const router = useRouter()

const TABS = ['overview', 'profile', 'interests', 'payments'] as const
// An older server only knows the profile.
const tab = ref<(typeof TABS)[number]>(props.overview ? 'overview' : 'profile')
const tabs = computed(() => TABS.map((value) => ({ value, title: t(`member.tab.${value}`) })))

const words = usePlanWords()
const planName = (plan: MemberPlan) => words.named(plan.name, plan.months)

const summary = computed(() => {
  const { plans, interests_used: used, interests_allowed: allowed } = props.overview!
  const active = plans.find((plan) => plan.status === 'active')
  return [
    { name: t('member.plan'), value: active ? planName(active) : t('member.noPlan') },
    { name: t('member.ends'), value: active && day(active.expires_at) },
    {
      name: t('member.used'),
      value:
        used === null
          ? null
          : allowed === null
            ? t('member.noLimit', { used })
            : t('member.usedOf', { used, allowed }),
    },
    { name: t('member.joined'), value: day(props.profile.created_at) },
  ]
})

const activity = computed(() => {
  const { interests, plans } = props.overview!
  return [
    ...interests.map((i) => ({
      at: i.created_at,
      value: t(i.sent ? 'member.sentTo' : 'member.gotFrom', { name: i.name }),
    })),
    ...plans.map((plan) => ({
      at: plan.starts_at,
      value: t('member.planStarted', { name: plan.name, price: rupees(plan.price_paid_inr) }),
    })),
  ]
    .sort((a, b) => b.at.localeCompare(a.at))
    .slice(0, 5)
    .map(({ at, value }) => ({ name: day(at), value }))
})

const deleting = ref(false)
const busy = ref(false)
const failed = ref(false)

async function remove() {
  busy.value = true
  failed.value = false
  try {
    await profilesApi.delete(props.profile.id)
    await router.replace({ path: '/today', state: { done: t('member.deleted', { name: props.name }) } })
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  gap: 20px;
  font-size: 16px;
  line-height: 1.5;
}

section h2 {
  margin-bottom: 4px;
}

p {
  margin: 0;
}

.typed {
  white-space: pre-line;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 12px 0;
  border-bottom: 1px solid var(--vb-line);
}

li span {
  color: var(--vb-quiet);
}
</style>
