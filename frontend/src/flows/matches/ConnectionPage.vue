<!-- M20 -->
<template>
  <PageHeader :title="t(isConnected || !match ? 'connection.title' : 'person.title')" :back="back" />
  <div class="vb-page page">
    <PageState v-if="!match" :failed="isError" :text="isGone ? t('person.gone') : undefined" @retry="refetch" />
    <InfoPanel v-else-if="!isConnected" :title="t('connection.none', { name })">
      <div><v-btn color="primary" :to="`/profiles/${id}`">{{ t('connection.open') }}</v-btn></div>
    </InfoPanel>
    <template v-else>
      <div class="two" aria-hidden="true">
        <PersonPhoto class="photo" :file="me?.photo_keys?.[0]" />
        <AppIcon name="heart" :size="36" />
        <PersonPhoto class="photo" :url="match.photo_url" :file="match.profile.photo_keys?.[0]" />
      </div>
      <InfoPanel class="good" :title="t('person.bothAccepted', { name })">
        <p>{{ t('person.mayTalk') }}</p>
      </InfoPanel>
      <router-link class="open" :to="`/profiles/${id}`">
        <span>
          <strong>{{ nameAndAge(name, match.profile.date_of_birth) }}</strong>
          <span>{{ words.summary(match.profile) }}</span>
        </span>
        <AppIcon name="next" :size="20" />
      </router-link>
      <ContactButtons :profile="match.profile" />
      <InfoPanel v-if="centreLink" :title="t('connection.help')">
        <p>{{ t('connection.helpText') }}</p>
        <div>
          <v-btn variant="outlined" color="primary" :href="centreLink" target="_blank" rel="noopener">{{ t('connection.ask') }}</v-btn>
        </div>
      </InfoPanel>
      <div v-if="mayEnd"><v-btn variant="text" color="error" @click="ending = true">{{ t('connection.end') }}</v-btn></div>
    </template>
  </div>
  <AskDialog
    v-model="ending"
    serious
    :title="t('connection.endTitle', { name })"
    :text="t('connection.endText')"
    :button="t('connection.end')"
    :busy="busy"
    :error="failed ? t('member.failed') : undefined"
    @confirm="end"
  />
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { matchesApi } from '@/api/matches'
import { shortlistApi } from '@/api/shortlist'
import AppIcon from '@/design/AppIcon.vue'
import AskDialog from '@/design/AskDialog.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import { nameAndAge } from '@/design/useDates'
import ContactButtons from './ContactButtons.vue'
import PersonPhoto from './PersonPhoto.vue'
import { useCentre } from './useCentre'
import { useMe } from './useMe'
import { useRefresh } from './useRefresh'
import { useWords } from './useWords'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const router = useRouter()
const words = useWords()
const refresh = useRefresh()
const { me } = useMe()
const centre = useCentre()

const { data: match, isError, error, refetch } = useQuery({
  queryKey: computed(() => ['match', props.id]),
  queryFn: () => matchesApi.get(props.id),
  staleTime: 0,
})
const isGone = computed(() => [403, 404].includes((error.value as any)?.response?.status))
const name = computed(() => match.value?.profile.full_name || '—')
const isConnected = computed(() => match.value?.interest?.status === 'accepted')
const back = computed(() => ({ title: t('nav.interests'), to: '/my-interests?tab=connected' }))

/** The centre arranges meetings itself, so it is written to or called. */
const centreLink = computed(() => {
  const { payment_whatsapp: whatsapp, contact_number: phone } = centre.value ?? {}
  if (whatsapp) {
    const text = t('connection.message', { me: me.value?.full_name ?? '', name: name.value })
    return `https://wa.me/${whatsapp.replace(/\D/g, '')}?text=${encodeURIComponent(text)}`
  }
  return phone ? `tel:${phone}` : null
})

const ending = ref(false)
const busy = ref(false)
const failed = ref(false)
watch(ending, () => (failed.value = false))

// On older servers, which cannot save either, only the family that wrote can take it back.
const isOldServer = computed(() => match.value?.saved === undefined)
const mayEnd = computed(() => !isOldServer.value || match.value?.interest?.sent)

async function end() {
  busy.value = true
  failed.value = false
  try {
    await (isOldServer.value
      ? shortlistApi.delete(match.value!.interest!.id)
      : shortlistApi.endConnection(props.id))
    await router.push(back.value.to)
    void refresh()
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: 620px;
}

.two {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  color: var(--vb-rose);
}

.photo {
  width: 112px;
  height: 138px;
}

.good {
  background: #e2f3e8;
}

.good :deep(h2) {
  color: var(--vb-green);
}

.open {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--vb-line);
  color: var(--vb-text);
  text-decoration: none;
}

.open > span {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.open strong {
  font-size: 19px;
  font-weight: 600;
}

.open span span {
  color: var(--vb-quiet);
  font-size: 16px;
}
</style>
