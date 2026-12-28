<!-- M15: one profile, on a page of its own or beside the list. -->
<template>
  <PageState
    v-if="!match"
    :failed="isError"
    :text="isGone ? t('person.gone') : undefined"
    @retry="refetch"
  />
  <article v-else :aria-label="name">
    <MemberPhotos :key="id" :name="name" :keys="match.profile.photo_keys ?? []" />
    <div class="top">
      <div class="words">
        <h2>{{ nameAndAge(name, match.profile.date_of_birth) }}</h2>
        <p>{{ words.summary(match.profile, true) }}</p>
      </div>
      <v-btn
        v-if="match.saved !== undefined"
        :variant="match.saved ? 'flat' : 'outlined'"
        color="primary"
        :aria-pressed="match.saved"
        :loading="saving"
        @click="toggleSaved"
      >
        <AppIcon name="save" :size="20" class="mr-2" />{{ t(match.saved ? 'person.saved' : 'person.save') }}
      </v-btn>
    </div>
    <p v-if="saveFailed" class="failed" role="alert">{{ t('member.failed') }}</p>

    <InterestPanel :profile="match.profile" :name="name" :interest="match.interest" @answered="changed" />
    <InfoPanel v-if="match.fit.length">
      <FitBars strong :fit="match.fit" />
      <p v-for="line in words.misses(match)" :key="line">{{ line }}</p>
    </InfoPanel>

    <section v-for="section in sections" :key="section.title">
      <h2>{{ section.title }}</h2>
      <FactList :facts="section.facts" />
    </section>
    <HoroscopeLink v-if="match.profile.horoscope_key" :file="match.profile.horoscope_key" />
    <section v-if="match.interest?.status !== 'accepted'">
      <h2>{{ t('person.contact') }}</h2>
      <p class="lock"><AppIcon name="lock" :size="22" />{{ t(hidesSome ? 'person.lockedMore' : 'person.locked') }}</p>
    </section>
    <TheirWishes :key="`wishes-${id}`" :profile-id="id" />
    <SafetyActions :key="`safety-${id}`" :profile-id="id" :name="name" @blocked="blocked" />

    <div v-if="maySend" class="foot">
      <v-btn color="primary" size="large" block @click="sending = true">{{ t('interest.send') }}</v-btn>
    </div>
    <SendInterest v-model="sending" :profile-id="id" :name="name" @sent="changed" />
  </article>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import AppIcon from '@/design/AppIcon.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import { nameAndAge } from '@/design/useDates'
import HoroscopeLink from '@/flows/today/HoroscopeLink.vue'
import MemberPhotos from '@/flows/today/MemberPhotos.vue'
import { useFacts } from '@/flows/today/useFacts'
import { useShortlistStore } from '@/stores/shortlist'
import FitBars from './FitBars.vue'
import InterestPanel from './InterestPanel.vue'
import SafetyActions from './SafetyActions.vue'
import SendInterest from './SendInterest.vue'
import TheirWishes from './TheirWishes.vue'
import { useWords } from './useWords'

const props = defineProps<{ id: string }>()
const emit = defineEmits<{ blocked: [] }>()
const { t } = useI18n()
const words = useWords()
const facts = useFacts()
const queries = useQueryClient()
const shortlist = useShortlistStore()

const { data: match, isError, error, refetch } = useQuery({
  queryKey: computed(() => ['match', props.id]),
  queryFn: () => matchesApi.get(props.id),
  staleTime: 0,
})
const isGone = computed(() => [403, 404].includes((error.value as any)?.response?.status))
const name = computed(() => match.value?.profile.full_name || '—')
// The phone has its own place, and the gender is known.
const sections = computed(() => facts.sections({ ...match.value!.profile, mobile: null, gender: null }))
const hidesSome = computed(() => {
  const p = match.value!.profile
  return !(p.professional_visible && p.family_visible && p.birth_visible && p.photo_visible && p.horoscope_visible)
})
// One's own refusal can be taken back by writing to the family after all.
const maySend = computed(() => {
  const interest = match.value!.interest
  return !interest || (interest.status === 'rejected' && !interest.sent)
})

const sending = ref(false)
const saving = ref(false)
const saveFailed = ref(false)

/** Reads again what this page changed, here and in the lists. */
async function changed() {
  shortlist.reset()
  await Promise.all([refetch(), refreshLists()])
}
const refreshLists = () =>
  Promise.all(['matches', 'saved', 'waiting'].map((key) => queries.invalidateQueries({ queryKey: [key] })))

async function toggleSaved() {
  const [id, saved] = [props.id, !match.value!.saved]
  saving.value = true
  saveFailed.value = false
  try {
    await matchesApi.setSaved(id, saved)
    queries.setQueryData(['match', id], (old: typeof match.value) => old && { ...old, saved })
    void queries.invalidateQueries({ queryKey: ['saved'] })
  } catch {
    saveFailed.value = true
  } finally {
    saving.value = false
  }
}

async function blocked() {
  emit('blocked')
  await refreshLists()
}
</script>

<style scoped>
article {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 12px;
}

.words {
  flex: 1 1 200px;
  min-width: 0;
  overflow-wrap: anywhere;
}

article p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.words p {
  color: var(--vb-quiet);
}

.lock {
  display: flex;
  gap: 10px;
}

.failed {
  color: var(--vb-rose);
  font-weight: 600;
}

/* In view while the profile is read, above the bottom menu of small screens. */
.foot {
  position: sticky;
  z-index: 2;
  bottom: 0;
  padding: 12px 0;
  border-top: 1px solid var(--vb-line);
  background: #ffffff;
}

@media (max-width: 840px) {
  .foot {
    bottom: calc(69px + env(safe-area-inset-bottom));
  }
}
</style>
