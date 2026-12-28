<!-- M06 -->
<template>
  <ChoiceChips
    v-if="!staff"
    :model-value="profile.filled_for ?? null"
    :label="t('steps.filledFor')"
    :options="options.filledFor.value"
    @update:model-value="chooseWho($event as ProfileFor)"
  />
  <ChoiceChips
    :model-value="profile.gender"
    :label="t('steps.gender')"
    :options="options.gender.value"
    :disabled="genderFixed"
    :error="tried && problem.gender ? t(`steps.${problem.gender}`) : undefined"
    @update:model-value="emit('change', { gender: $event as Gender })"
  />
  <TextField
    :model-value="born"
    :label="t('steps.born')"
    type="date"
    autocomplete="off"
    :error-messages="bornError"
    @update:model-value="setBorn"
  />
  <SelectField
    :model-value="profile.height_cm"
    :label="t('steps.height')"
    :options="options.heights.value"
    @update:model-value="emit('change', { height_cm: $event })"
  />
  <ChoiceChips
    :model-value="profile.marital_status"
    :label="t('steps.marital')"
    :options="options.marital.value"
    @update:model-value="emit('change', { marital_status: $event as MaritalStatus })"
  />
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import ChoiceChips from '@/design/ChoiceChips.vue'
import SelectField from '@/design/SelectField.vue'
import TextField from '@/design/TextField.vue'
import type { Gender, MaritalStatus, Profile, ProfileFor } from '@/types'
import { useOptions } from '../options'
import { basicsProblem, bornProblem } from '../progress'

const props = defineProps<{ profile: Profile; genderFixed: boolean; staff?: boolean; tried: boolean }>()
const emit = defineEmits<{ change: [part: Partial<Profile>] }>()

const { t } = useI18n()
const options = useOptions()

// Kept here while it is half typed or cannot be right, and saved after that.
const born = ref(props.profile.date_of_birth ?? '')
const problem = computed(() => basicsProblem({ ...props.profile, date_of_birth: born.value }))
const bornError = computed(() =>
  problem.value.born && (props.tried || born.value) ? t(`steps.${problem.value.born}`) : undefined,
)

function setBorn(value: string) {
  born.value = value ?? ''
  emit('change', { date_of_birth: bornProblem(born.value) ? null : born.value })
}

const GENDERS: Partial<Record<ProfileFor, Gender>> = { daughter: 'female', son: 'male' }

function chooseWho(who: ProfileFor) {
  const gender = GENDERS[who]
  emit('change', { filled_for: who, ...(gender && !props.genderFixed ? { gender } : {}) })
}
</script>
