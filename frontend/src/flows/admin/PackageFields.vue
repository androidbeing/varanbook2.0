<!-- A09: the package, which fills in the limits. They can still be changed. -->
<template>
  <RadioCards v-model="plan" class="packages" :label="t('centres.packageName')" :options="options" />
  <div class="limits">
    <TextField v-model="values.members" :label="t('centres.mostMembers')" inputmode="numeric" maxlength="6" autocomplete="off" :error-messages="tried && wrong.has('members') ? t('centres.between', { least: 10, most: '1,00,000' }) : undefined" />
    <TextField v-model="values.staff" :label="t('centres.mostStaff')" inputmode="numeric" maxlength="3" autocomplete="off" :error-messages="tried && wrong.has('staff') ? t('centres.between', { least: 1, most: 500 }) : undefined" />
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import RadioCards from '@/design/RadioCards.vue'
import TextField from '@/design/TextField.vue'
import type { CentrePackage } from '@/types'
import { PACKAGES, wrongLimits, type PackageValues } from './centreForm'

defineProps<{ tried: boolean }>()
const values = defineModel<PackageValues>({ required: true })
const { t } = useI18n()
const wrong = computed(() => wrongLimits(values.value))

const plan = computed({
  get: () => values.value.plan,
  set: (name: CentrePackage) => {
    values.value.plan = name
    const limits = PACKAGES[name]
    if (!limits) return
    values.value.members = String(limits.members)
    values.value.staff = String(limits.staff)
  },
})
const options = computed(() =>
  (Object.keys(PACKAGES) as CentrePackage[]).map((value) => {
    const limits = PACKAGES[value]
    const text = limits
      ? `${t('centres.members', { n: limits.members }, limits.members)} · ${t('centres.staff', { n: limits.staff }, limits.staff)}`
      : t('centres.ownLimits')
    return { value, title: t(`centres.package.${value}`), text }
  }),
)
</script>

<style scoped>
.packages {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
}

.limits {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 16px;
}
</style>
