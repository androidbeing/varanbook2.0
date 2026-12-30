<!-- A03, A09 and A04. The browser's back button goes one step back. -->
<template>
  <PageHeader :title="t('centres.new')" :subtitle="t(`centres.step${step}`)" :back="back" />
  <div class="vb-page narrow">
    <form v-if="step < 3" novalidate @submit.prevent="next">
      <CentreFields v-if="step === 1" v-model="centre" :tried="tried" :taken="taken === centre.slug" is-new knows-address />
      <PackageFields v-else v-model="limits" :tried="tried" />
      <div class="buttons">
        <v-btn variant="outlined" color="primary" :to="back.to">{{ t(step === 1 ? 'member.cancel' : 'back') }}</v-btn>
        <v-btn type="submit" color="primary">{{ t(`centres.next${step}`) }}</v-btn>
      </div>
    </form>
    <template v-else-if="invited">
      <h2 ref="heading" tabindex="-1">{{ t('centres.created', { centre: made!.name }) }}</h2>
      <InvitedPanel :invited="invited" :centre="made!.name" />
      <div><v-btn variant="outlined" color="primary" :to="`/admin/tenants/${made!.id}`">{{ t('centres.openCentre') }}</v-btn></div>
    </template>
    <template v-else>
      <InviteForm :start="{ name: centre.contact_person, phone: centre.contact_number }" :button="t('centres.create')" :send="create" @invited="show" />
      <InfoPanel v-if="made">
        <p>{{ t('centres.madeOnly') }}</p>
        <div><v-btn variant="outlined" color="primary" :to="`/admin/tenants/${made.id}`">{{ t('centres.openCentre') }}</v-btn></div>
      </InfoPanel>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { centresApi } from '@/api/centres'
import { staffApi, type Invited } from '@/api/staff'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import InvitedPanel from '@/flows/staff/InvitedPanel.vue'
import InviteForm from '@/flows/staff/InviteForm.vue'
import type { StaffPerson, Tenant } from '@/types'
import CentreFields from './CentreFields.vue'
import { centreToSend, packageOf, packageToSend, valuesOf, wrongFields, wrongLimits } from './centreForm'
import PackageFields from './PackageFields.vue'
import { useRefreshCentres } from './useCentres'

const PAGE = '/admin/tenants/new'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const refresh = useRefreshCentres()

const centre = ref(valuesOf())
const limits = ref(packageOf())
/** Once it exists, only the invitation can be tried again. */
const made = ref<Tenant>()
const invited = ref<Invited>()
/** A link that the server refused, because another centre has it. */
const taken = ref<string>()

// Whoever reloads the page starts again, as nothing is saved before the end.
const step = computed(() => {
  if (made.value) return 3
  if (wrongFields(centre.value).size) return 1
  if (wrongLimits(limits.value).size) return Math.min(2, Number(route.query.step ?? 1))
  return Math.min(3, Number(route.query.step ?? 1))
})
const back = computed(() =>
  step.value === 1 || made.value
    ? { title: t('centres.back'), to: '/admin/tenants' }
    : step.value === 2
      ? { title: t('centres.backToDetails'), to: PAGE }
      : { title: t('centres.backToPackage'), to: `${PAGE}?step=2` },
)

const tried = ref(false)
watch(step, () => {
  tried.value = false
  window.scrollTo(0, 0)
})
async function next() {
  tried.value = true
  const wrong = step.value === 1 ? wrongFields(centre.value) : wrongLimits(limits.value)
  if (!wrong.size && taken.value !== centre.value.slug) await router.push(`${PAGE}?step=${step.value + 1}`)
}

async function create(person: StaffPerson): Promise<Invited> {
  if (!made.value) {
    try {
      made.value = await centresApi.create({
        ...centreToSend(centre.value),
        ...packageToSend(limits.value),
        slug: centre.value.slug,
      })
    } catch (error: any) {
      if (error?.response?.status === 409) {
        taken.value = centre.value.slug
        await router.push(PAGE)
      }
      throw error
    }
    void refresh()
  }
  return staffApi(made.value.id).invite(person)
}

const heading = ref<HTMLElement>()
async function show(person: Invited) {
  invited.value = person
  await nextTick()
  heading.value?.focus()
}
</script>

<style scoped>
.narrow,
form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.narrow {
  max-width: 760px;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

h2 {
  outline: none;
}
</style>
