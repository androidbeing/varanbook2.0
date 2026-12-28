<!-- M08 -->
<template>
  <SelectField
    :model-value="profile.qualification"
    :label="t('steps.education')"
    :options="options.qualification.value"
    @update:model-value="emit('change', { qualification: $event as Qualification })"
  />
  <TextField
    :model-value="profile.profession ?? ''"
    :label="t('steps.work')"
    maxlength="200"
    @update:model-value="emit('change', { profession: $event || null })"
  />
  <TextField
    v-model="livesIn"
    :label="t('steps.livesIn')"
    :placeholder="t('steps.livesInExample')"
    maxlength="100"
  />
  <SelectField
    :model-value="profile.income_range"
    :label="t('steps.income')"
    :placeholder="t('steps.chooseRange')"
    :options="options.income.value"
    @update:model-value="emit('change', { income_range: $event as IncomeRange })"
  />
  <TextField
    v-for="field in FAMILY"
    :key="field"
    :model-value="profile[field] ?? ''"
    :label="t(`steps.${field}`)"
    maxlength="200"
    autocomplete="off"
    @update:model-value="emit('change', { [field]: $event || null })"
  />
  <TextField
    :model-value="profile.siblings_details ?? ''"
    :label="t('steps.siblings')"
    :placeholder="t('steps.siblingsExample')"
    maxlength="1000"
    autocomplete="off"
    @update:model-value="emit('change', { siblings_details: $event || null })"
  />
</template>

<script lang="ts" setup>
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import SelectField from '@/design/SelectField.vue'
import TextField from '@/design/TextField.vue'
import type { IncomeRange, Profile, Qualification } from '@/types'
import { useOptions } from '../options'

const props = defineProps<{ profile: Profile }>()
const emit = defineEmits<{ change: [part: Partial<Profile>] }>()

const { t } = useI18n()
const options = useOptions()
const FAMILY = [
  'father_name',
  'father_occupation',
  'mother_name',
  'mother_occupation',
] as const

// Written as "Chennai, Tamil Nadu", and stored as a town and a state.
const livesIn = ref([props.profile.city, props.profile.state].filter(Boolean).join(', '))
watch(livesIn, (typed) => {
  const [city, ...state] = (typed ?? '').split(',').map((part) => part.trim())
  emit('change', { city: city || null, state: state.join(', ') || null })
})
</script>
