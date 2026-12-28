<template>
  <PageState v-if="!data" :failed="isError" @retry="refetch" />
  <template v-else>
    <ToggleRow :label="t('settings.mayJoin')" :text="t('settings.approval')" :value="data.enabled" :busy="busy" @change="allow" />
    <p v-if="failed" class="error" role="alert">{{ t('member.failed') }}</p>
    <template v-if="data.enabled">
      <div>
        <h3>{{ t('settings.link') }}</h3>
        <p class="link">{{ link }}</p>
      </div>
      <div class="buttons">
        <v-btn color="primary" @click="copy">{{ t(copied ? 'plan.copied' : 'settings.copy') }}</v-btn>
        <v-btn variant="outlined" color="primary" :href="whatsapp" target="_blank" rel="noopener">{{ t('settings.share') }}</v-btn>
      </div>
      <InfoPanel>
        <div class="poster">
          <QrCode :text="link" :label="t('settings.posterCode')" />
          <div>
            <h3>{{ t('settings.poster') }}</h3>
            <p>{{ t('settings.posterText') }}</p>
            <v-btn variant="outlined" color="primary" @click="print">{{ t('settings.print') }}</v-btn>
          </div>
        </div>
      </InfoPanel>
      <PrintedPoster :link="link" :centre="centre?.tenant_name ?? ''" />
    </template>
    <p v-else>{{ t('settings.closed') }}</p>
  </template>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { joinLinkApi } from '@/api/joinLink'
import InfoPanel from '@/design/InfoPanel.vue'
import PageState from '@/design/PageState.vue'
import ToggleRow from '@/design/ToggleRow.vue'
import { useCentre } from '@/flows/matches/useCentre'
import PrintedPoster from './PrintedPoster.vue'
import QrCode from './QrCode.vue'

const { t } = useI18n()
const queries = useQueryClient()
const centre = useCentre()
const { data, isError, refetch } = useQuery({ queryKey: ['join-link'], queryFn: joinLinkApi.get })

const link = computed(() => `${location.origin}/join/${data.value?.join_url_slug}`)
const whatsapp = computed(() => {
  const message = t('settings.message', { centre: centre.value?.tenant_name ?? t('add.ourCentre'), link: link.value })
  return `https://wa.me/?text=${encodeURIComponent(message)}`
})

const busy = ref(false)
const failed = ref(false)
async function allow(enabled: boolean) {
  busy.value = true
  failed.value = false
  try {
    queries.setQueryData(['join-link'], await joinLinkApi.set(enabled))
    void queries.invalidateQueries({ queryKey: ['today'] })
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}

const copied = ref(false)
async function copy() {
  // Some browsers refuse. The link stands above the button.
  copied.value = await navigator.clipboard.writeText(link.value).then(
    () => true,
    () => false,
  )
}

const print = () => window.print()
</script>

<style scoped>
h3 {
  margin: 0;
  font-size: 18px;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.link {
  margin-top: 6px;
  padding: 12px 16px;
  border: 1.5px solid #8c9bb1;
  border-radius: 12px;
  font-size: 17px;
  overflow-wrap: anywhere;
}

.buttons,
.poster {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.poster {
  align-items: center;
  gap: 20px;
}

.poster > svg {
  flex: none;
  width: 150px;
}

.poster > div {
  flex: 1 1 200px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
