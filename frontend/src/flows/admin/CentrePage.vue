<!-- A05: numbers and staff. Who the members are, only the centre sees. -->
<template>
  <PageHeader :title="centre?.name ?? t('centres.centre')" :subtitle="contact" :back="{ title: t('centres.back'), to: '/admin/tenants' }">
    <v-btn v-if="centre?.is_active" class="off" :to="`/admin/tenants/${id}/turn-off`">{{ t('centres.turnOff') }}</v-btn>
  </PageHeader>
  <div class="vb-page page">
    <PageState v-if="!centre" :failed="failed" @retry="refetch" />
    <template v-else>
      <p v-if="done" class="done" role="status"><AppIcon name="check" :size="20" />{{ done }}</p>
      <InfoPanel v-if="!centre.is_active" :title="t('centres.isOff')">
        <p v-if="centre.turned_off_reason">{{ centre.turned_off_reason }}</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <div><v-btn color="primary" :loading="busy" @click="turnOn">{{ t('centres.turnOn') }}</v-btn></div>
      </InfoPanel>
      <dl class="counts">
        <div :class="{ late: isNearLimit(centre) }">
          <dt>{{ t('centres.countMembers') }}</dt>
          <dd>{{ t('centres.of', { n: centre.active_members_count, most: centre.max_users }) }}</dd>
        </div>
        <div v-if="centre.staff_count !== undefined">
          <dt>{{ t('centres.staffAccounts') }}</dt>
          <dd>{{ t('centres.of', { n: centre.staff_count, most: centre.max_admins }) }}</dd>
        </div>
        <div v-if="centre.staff_seen_at !== undefined">
          <dt>{{ t('centres.lastVisit') }}</dt>
          <dd>{{ centre.staff_seen_at ? visit(centre.staff_seen_at) : t('centres.never') }}</dd>
        </div>
      </dl>
      <InfoPanel v-if="centre.is_active && isNearLimit(centre)" late>
        <div class="limit">
          <strong>{{ t(used(centre) >= 1 ? 'centres.full' : 'centres.nearLimit') }}</strong>
          <v-btn color="primary" :to="`/admin/tenants/${id}/package`">{{ t('centres.raise') }}</v-btn>
        </div>
      </InfoPanel>
      <SideBySide>
        <template #first>
          <h2>{{ t('centres.details') }}</h2>
          <FactList :facts="facts" />
          <ToggleRow :label="t('centres.ownPrices')" :text="t('centres.ownPricesText')" :value="centre.can_override_plan_prices" :busy="busy" @change="allowPrices" />
          <p v-if="error && centre.is_active" class="error" role="alert">{{ error }}</p>
          <div class="buttons">
            <v-btn variant="outlined" color="primary" :to="`/admin/tenants/${id}/details`">{{ t('centres.changeDetails') }}</v-btn>
            <v-btn variant="outlined" color="primary" :to="`/admin/tenants/${id}/package`">{{ t('centres.changePackage') }}</v-btn>
          </div>
        </template>
        <h2>{{ t('staff.title') }}</h2>
        <StaffAccounts :centre-id="id" :centre="centre.name" @changed="refresh" />
        <div v-if="centre.is_active"><v-btn variant="outlined" color="primary" :to="`/admin/tenants/${id}/staff`">{{ t('staff.invite') }}</v-btn></div>
      </SideBySide>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { centresApi } from '@/api/centres'
import AppIcon from '@/design/AppIcon.vue'
import FactList from '@/design/FactList.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import SideBySide from '@/design/SideBySide.vue'
import ToggleRow from '@/design/ToggleRow.vue'
import { useDates } from '@/design/useDates'
import StaffAccounts from '@/flows/staff/StaffAccounts.vue'
import type { TenantUpdate } from '@/types'
import { daysSince, isNearLimit, used, useCentre, useRefreshCentres } from './useCentres'

const props = defineProps<{ id: string }>()
const { t } = useI18n()
const dates = useDates()
const { centre, failed, refetch } = useCentre(() => props.id)
const refresh = useRefreshCentres()

const contact = computed(() => [centre.value?.contact_person, centre.value?.contact_number].filter(Boolean).join(' · '))
/** It is known to the day only. */
const visit = (moment: string) => (daysSince(moment) < 1 ? t('today.title') : dates.day(moment))
const facts = computed(() => [
  { name: t('centres.packageName'), value: t(`centres.package.${centre.value!.plan}`) },
  { name: t('centres.started'), value: dates.day(centre.value!.created_at) },
  { name: t('centres.joinByLink'), value: t(centre.value!.self_registration_enabled ? 'centres.on' : 'centres.off') },
  { name: t('centres.link'), value: `/join/${centre.value!.slug}` },
  { name: t('email'), value: centre.value!.contact_email },
  { name: t('centres.address'), value: [centre.value!.address, centre.value!.pin].filter(Boolean).join(', ') },
])

const busy = ref(false)
const error = ref<string>()
async function save(changes: TenantUpdate) {
  busy.value = true
  error.value = undefined
  try {
    await centresApi.update(props.id, changes)
    await refresh()
  } catch {
    error.value = t('member.failed')
  } finally {
    busy.value = false
  }
}
const turnOn = () => save({ is_active: true })
const allowPrices = (on: boolean) => save({ can_override_plan_prices: on })

// Said by the page where something was changed.
const done: string | undefined = history.state?.done
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.off.v-btn {
  color: var(--vb-rose);
}

.done {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--vb-green);
  font-weight: 600;
}

p {
  margin: 0;
  font-size: 16px;
}

.counts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 14px;
  margin: 0;
}

.counts div {
  display: flex;
  flex-direction: column-reverse;
  justify-content: flex-end;
  padding-top: 8px;
  border-top: 3px solid var(--vb-blue);
  font-size: 16px;
}

.counts dd {
  margin: 0;
  font-size: 26px;
  line-height: 1.3;
  font-weight: 700;
}

.counts .late {
  border-top-color: var(--vb-rose);
}

.counts .late dd {
  color: var(--vb-rose);
}

.limit,
.buttons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
}

.limit strong {
  flex: 1 1 240px;
  color: var(--vb-rose);
  font-size: 18px;
  font-weight: 600;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
