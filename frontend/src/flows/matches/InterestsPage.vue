<!-- M18, M19 and M21, with the families who both accepted. -->
<template>
  <PageHeader :title="t('nav.interests')" />
  <div class="vb-page page">
    <TabBar v-model="tab" :label="t('nav.interests')" :options="tabs" />
    <div class="panel" role="tabpanel" :aria-labelledby="`tab-${tab}`">
      <ReceivedInterests v-if="tab === 'received'" />
      <SentInterests v-else-if="tab === 'sent'" />
      <ConnectedFamilies v-else-if="tab === 'connected'" />
      <SavedProfiles v-else />
    </div>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import PageHeader from '@/design/PageHeader.vue'
import TabBar from '@/design/TabBar.vue'
import ConnectedFamilies from './ConnectedFamilies.vue'
import ReceivedInterests from './ReceivedInterests.vue'
import SavedProfiles from './SavedProfiles.vue'
import SentInterests from './SentInterests.vue'
import { useWaiting } from './useWaiting'

const TABS = ['received', 'sent', 'connected', 'saved'] as const
type Tab = (typeof TABS)[number]

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { data: waiting } = useWaiting()

// In the address, so that "back" returns to the same list.
const tab = computed<Tab>({
  get: () => TABS.find((name) => name === route.query.tab) ?? 'received',
  set: (name) => void router.replace({ query: name === 'received' ? {} : { tab: name } }),
})
const tabs = computed(() =>
  TABS.map((value) => ({
    value,
    title:
      value === 'received' && waiting.value?.total
        ? t('interests.receivedCount', { n: waiting.value.total })
        : t(`interests.${value}`),
  })),
)
</script>

<style scoped>
.page {
  max-width: 760px;
}

.panel {
  padding-top: 16px;
}
</style>
