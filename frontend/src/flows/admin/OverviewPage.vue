<!-- A01: how many centres there are, and which of them need someone. -->
<template>
  <PageHeader :title="t('nav.overview')">
    <v-btn to="/admin/tenants/new"><AppIcon name="plus" :size="20" class="mr-2" />{{ t('centres.new') }}</v-btn>
    <template v-if="centres" #below>
      <dl class="counts">
        <div v-for="count in counts" :key="count.text">
          <dt>{{ count.text }}</dt>
          <dd>{{ count.n.toLocaleString('en-IN') }}</dd>
        </div>
      </dl>
    </template>
  </PageHeader>
  <div class="vb-page page">
    <PageState v-if="!centres" :failed="isError" @retry="refetch" />
    <InfoPanel v-else-if="!needing.length" :title="t('centres.allWell')"><p>{{ t('centres.allWellText') }}</p></InfoPanel>
    <template v-else>
      <h2>{{ t('centres.attention') }}</h2>
      <StaffTable :heads="[t('centres.centre'), t('centres.why'), t('today.action')]">
        <StaffRow v-for="{ centre, why } in needing" :key="centre.id">
          <th scope="row" role="rowheader" class="line">{{ centre.name }}</th>
          <td role="cell">
            {{ why }}
            <span v-if="isNearLimit(centre)" class="bar"><span :style="{ width: `${Math.min(100, used(centre) * 100)}%` }" /></span>
          </td>
          <td role="cell" class="end">
            <v-btn :to="`/admin/tenants/${centre.id}`" color="primary" :aria-label="`${t('centres.open')}: ${centre.name}`">
              {{ t('centres.open') }}
            </v-btn>
          </td>
        </StaffRow>
      </StaffTable>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import type { Tenant } from '@/types'
import { daysSince, isNearLimit, isQuiet, stateOf, used, useCentres } from './useCentres'

const { t } = useI18n()
const { data: centres, isError, refetch } = useCentres()

const running = computed(() => centres.value?.filter((one) => one.is_active) ?? [])
const counts = computed(() => {
  const state = (wanted: string) => running.value.filter((one) => stateOf(one) === wanted).length
  const near = running.value.filter(isNearLimit).length
  const members = running.value.reduce((sum, one) => sum + one.active_members_count, 0)
  return [
    { n: state('active'), text: t('centres.countActive', state('active')) },
    { n: state('setup'), text: t('centres.countSetup') },
    { n: near, text: t('centres.countNear') },
    { n: members, text: t('centres.countMembers') },
  ]
})

function reason(centre: Tenant): string | undefined {
  if (isNearLimit(centre)) return t('centres.limitUsed', { n: Math.floor(used(centre) * 100) })
  const age = daysSince(centre.created_at)
  if (stateOf(centre) === 'setup' && age >= 14) return t('centres.noMembers', { n: age })
  if (isQuiet(centre)) return t('centres.noVisit', { n: daysSince(centre.staff_seen_at!) })
}
const needing = computed(() =>
  running.value
    .flatMap((centre) => {
      const why = reason(centre)
      return why ? [{ centre, why }] : []
    })
    .sort((a, b) => used(b.centre) - used(a.centre)),
)
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.counts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 18px 20px;
  margin: 0;
}

.counts div {
  display: flex;
  flex-direction: column-reverse;
  justify-content: flex-end;
  gap: 4px;
  padding-top: 12px;
  border-top: 2px solid #8fb6e4;
  font-size: 16px;
  line-height: 1.4;
}

.counts dd {
  margin: 0;
  font-size: 40px;
  line-height: 1.1;
  font-weight: 700;
}

.bar {
  display: block;
  max-width: 280px;
  height: 8px;
  margin-top: 8px;
  border-radius: 4px;
  background: var(--vb-line);
  overflow: hidden;
}

.bar span {
  display: block;
  height: 100%;
  background: var(--vb-rose);
}
</style>
