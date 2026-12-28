<!-- M10 -->
<template>
  <RangeFields
    :from="wishes.age_min ?? null"
    :to="wishes.age_max ?? null"
    :from-label="t('wishes.ageFrom')"
    :to-label="t('wishes.ageTo')"
    :options="AGES"
    @change="(age_min, age_max) => emit('change', { age_min, age_max })"
  />
  <RangeFields
    :from="wishes.height_min_cm ?? null"
    :to="wishes.height_max_cm ?? null"
    :from-label="t('wishes.heightFrom')"
    :to-label="t('wishes.heightTo')"
    :options="options.heights.value"
    @change="(height_min_cm, height_max_cm) => emit('change', { height_min_cm, height_max_cm })"
  />
  <ChoiceChips
    :model-value="wishes.marital_statuses ?? []"
    :label="t('steps.marital')"
    :any="t('any')"
    :options="options.marital.value"
    @update:model-value="emit('change', { marital_statuses: $event as MaritalStatus[] })"
  />
  <ChoiceChips
    :model-value="wishes.qualifications ?? []"
    :label="t('steps.education')"
    :any="t('any')"
    :options="educations"
    @update:model-value="emit('change', { qualifications: $event as Qualification[] })"
  />
  <TextField
    v-model="places"
    :label="t('steps.livesIn')"
    :placeholder="t('wishes.anywhere')"
    :hint="t('wishes.placesHint')"
    persistent-hint
  />
  <ChoiceChips
    v-if="communities.length"
    :model-value="wishes.castes ?? []"
    :label="t('steps.community')"
    :any="t('any')"
    :options="communities"
    @update:model-value="emit('change', { castes: $event as string[] })"
  />
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import ChoiceChips from '@/design/ChoiceChips.vue'
import RangeFields, { AGES } from '@/design/RangeFields.vue'
import TextField from '@/design/TextField.vue'
import type { MaritalStatus, PartnerPreference, Qualification } from '@/types'
import { useOptions } from '../options'

const props = defineProps<{ wishes: Partial<PartnerPreference>; community: string | null }>()
const emit = defineEmits<{ change: [part: Partial<PartnerPreference>] }>()

const { t } = useI18n()
const options = useOptions()

// The usual answers, and any other that this person chose before.
const COMMON: Qualification[] = ['bachelor', 'master', 'professional']
const educations = computed(() =>
  options.qualification.value.filter(
    ({ value }) => COMMON.includes(value) || props.wishes.qualifications?.includes(value),
  ),
)
const communities = computed(() => {
  const own = props.community
  const others = (props.wishes.castes ?? []).filter((caste) => caste !== own)
  return [
    ...(own ? [{ value: own, title: t('wishes.sameAsMine') }] : []),
    ...others.map((caste) => ({ value: caste, title: caste })),
  ]
})

const places = ref((props.wishes.current_locations ?? []).join(', '))
watch(places, (typed) => {
  const list = (typed ?? '').split(',').map((place) => place.trim())
  emit('change', { current_locations: list.filter(Boolean) })
})
</script>
