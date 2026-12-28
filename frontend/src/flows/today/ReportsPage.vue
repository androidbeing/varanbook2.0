<!-- C16: what members reported about others. -->
<template>
  <PageHeader :title="t('reports.title')" :subtitle="t('reports.text')" />
  <div class="vb-page page">
    <TabBar v-model="status" :label="t('reports.show')" :options="tabs" />
    <div role="tabpanel" :aria-labelledby="`tab-${status}`">
      <PageState v-if="isPending || isError" :failed="isError" @retry="refetch" />
      <InfoPanel v-else-if="!chosen" :title="t('reports.none')"><p>{{ t('reports.noneText') }}</p></InfoPanel>
      <SideBySide v-else>
        <template #first>
          <ul>
            <li v-for="report in reports" :key="report.id">
              <button type="button" :aria-pressed="report === chosen" @click="open(report.id)">
                <strong>{{ t('reports.aboutName', { name: report.reported_name ?? t('today.gone') }) }}</strong>
                <span>{{ reason(report) }}</span>
                <WaitTag v-if="status === 'open'" :since="report.created_at" />
              </button>
            </li>
          </ul>
        </template>
        <h2 ref="heading" tabindex="-1">{{ reason(chosen) }}</h2>
        <blockquote v-if="chosen.details">{{ chosen.details }}</blockquote>
        <FactList :facts="facts" />
        <p class="secret"><AppIcon name="lock" :size="20" />{{ t('reports.secret') }}</p>
        <template v-if="status === 'open'">
          <TextArea v-model="note" :label="t('reports.did')" :placeholder="t('reports.didExample')" :maxlength="1000" />
          <p v-if="failed" class="failed" role="alert">{{ t('member.failed') }}</p>
        </template>
        <div class="buttons">
          <v-btn
            v-if="chosen.reported_profile_id"
            variant="outlined"
            color="primary"
            :to="`/members/${chosen.reported_profile_id}`"
          >
            {{ t('reports.openProfile') }}
          </v-btn>
          <v-btn v-if="status === 'open'" color="primary" :loading="busy" @click="settle">{{ t('reports.settle') }}</v-btn>
        </div>
      </SideBySide>
    </div>
  </div>
</template>

<script lang="ts" setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import AppIcon from '@/design/AppIcon.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SideBySide from '@/design/SideBySide.vue'
import TabBar from '@/design/TabBar.vue'
import TextArea from '@/design/TextArea.vue'
import { useDates } from '@/design/useDates'
import WaitTag from '@/design/WaitTag.vue'
import type { MemberReport } from '@/types'

const { t, te } = useI18n()
const { moment } = useDates()
const route = useRoute()
const queries = useQueryClient()

const status = ref<'open' | 'resolved'>('open')
const tabs = computed(() => [
  { value: 'open' as const, title: t('reports.open') },
  { value: 'resolved' as const, title: t('reports.settled') },
])

const { data, isPending, isError, refetch } = useQuery({
  queryKey: ['reports', status],
  queryFn: () => centreApi.reports(status.value),
  staleTime: 0,
})
// Whoever waited longest is first, and the last settled.
const reports = computed(() => {
  const list = data.value?.items ?? []
  return status.value === 'open' ? [...list].reverse() : list
})

const wanted = ref(String(route.query.open ?? ''))
const chosen = computed(() => reports.value.find((r) => r.id === wanted.value) ?? reports.value[0])
const heading = ref<HTMLElement>()

async function open(id: string) {
  wanted.value = id
  // On a phone, the report stands below the list.
  await nextTick()
  heading.value?.focus()
}

const reason = (report: MemberReport) => {
  const key = `reports.reason.${report.reason}`
  return t(te(key, 'en') ? key : 'reports.reason.other')
}
const facts = computed(() => {
  const report = chosen.value!
  return [
    { name: t('reports.about'), value: report.reported_name ?? t('today.gone') },
    { name: t('reports.sentBy'), value: report.reporter_name ?? t('today.gone') },
    { name: t('reports.sent'), value: moment(report.created_at) },
    { name: t('reports.settledOn'), value: report.resolved_at && moment(report.resolved_at) },
    { name: t('reports.did'), value: status.value === 'resolved' ? report.resolution_note : null },
  ]
})

const note = ref('')
const busy = ref(false)
const failed = ref(false)
watch(
  () => chosen.value?.id,
  () => {
    note.value = ''
    failed.value = false
  },
)

async function settle() {
  busy.value = true
  failed.value = false
  try {
    await centreApi.settle(chosen.value!.id, note.value.trim())
    await queries.invalidateQueries({ queryKey: ['reports'] })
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
  gap: 20px;
}

ul {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

li button {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  width: 100%;
  padding: 14px;
  border: 1.5px solid var(--vb-line);
  border-radius: 12px;
  background: #ffffff;
  color: var(--vb-text);
  font: inherit;
  font-size: 16px;
  line-height: 1.45;
  text-align: left;
  cursor: pointer;
}

li button[aria-pressed='true'] {
  border-color: var(--vb-pale);
  background: var(--vb-pale);
}

li strong {
  font-size: 18px;
  font-weight: 600;
}

h2 {
  outline: none;
}

blockquote {
  margin: 0;
  padding: 14px 16px;
  border-radius: 12px;
  background: var(--vb-pale);
  font-size: 16px;
  line-height: 1.5;
  white-space: pre-line;
  overflow-wrap: anywhere;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.secret {
  display: flex;
  gap: 10px;
}

.secret svg {
  flex: none;
}

.failed {
  color: var(--vb-rose);
  font-weight: 600;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.buttons .v-btn {
  flex: 1 1 150px;
}
</style>
