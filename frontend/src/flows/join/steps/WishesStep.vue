<!-- M10 -->
<template>
  <div class="pair">
    <SelectField
      :model-value="wishes.age_min ?? null"
      :label="t('wishes.ageFrom')"
      :placeholder="t('any')"
      :options="ages"
      @update:model-value="setRange('age_min', $event)"
    />
    <SelectField
      :model-value="wishes.age_max ?? null"
      :label="t('wishes.ageTo')"
      :placeholder="t('any')"
      :options="ages"
      @update:model-value="setRange('age_max', $event)"
    />
  </div>
  <div class="pair">
    <SelectField
      :model-value="wishes.height_min_cm ?? null"
      :label="t('wishes.heightFrom')"
      :placeholder="t('any')"
      :options="options.heights.value"
      @update:model-value="setRange('height_min_cm', $event)"
    />
    <SelectField
      :model-value="wishes.height_max_cm ?? null"
      :label="t('wishes.heightTo')"
      :placeholder="t('any')"
      :options="options.heights.value"
      @update:model-value="setRange('height_max_cm', $event)"
    />
  </div>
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
import SelectField from '@/design/SelectField.vue'
import TextField from '@/design/TextField.vue'
import type { MaritalStatus, PartnerPreference, Qualification } from '@/types'
import { useOptions } from '../options'

const props = defineProps<{ wishes: Partial<PartnerPreference>; community: string | null }>()
const emit = defineEmits<{ change: [part: Partial<PartnerPreference>] }>()

const { t } = useI18n()
const options = useOptions()
const ages = Array.from({ length: 53 }, (_, i) => ({ value: 18 + i, title: String(18 + i) }))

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

type Bound = 'age_min' | 'age_max' | 'height_min_cm' | 'height_max_cm'
const OTHER: Record<Bound, Bound> = {
  age_min: 'age_max',
  age_max: 'age_min',
  height_min_cm: 'height_max_cm',
  height_max_cm: 'height_min_cm',
}

/** Moves the other end along when they would cross. */
function setRange(bound: Bound, value: number | null) {
  const other = props.wishes[OTHER[bound]]
  const crossed =
    value != null && other != null && (bound.includes('min') ? value > other : value < other)
  emit('change', { [bound]: value, ...(crossed && { [OTHER[bound]]: value }) })
}
</script>

<style scoped>
.pair {
  display: flex;
  gap: 10px;
}

.pair > * {
  flex: 1 1 0;
}
</style>
