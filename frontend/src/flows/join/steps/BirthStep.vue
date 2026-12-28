<!-- M07 -->
<template>
  <SelectField
    :model-value="profile.mother_tongue"
    :label="t('steps.motherTongue')"
    :options="withOwn(options.motherTongue.value, profile.mother_tongue)"
    @update:model-value="emit('change', { mother_tongue: $event })"
  />
  <SelectField
    v-if="castes.length"
    :model-value="profile.caste"
    :label="t('steps.community')"
    :placeholder="t('steps.fromList')"
    :options="withOwn(castes.map((c) => ({ value: c, title: c })), profile.caste)"
    @update:model-value="emit('change', { caste: $event })"
  />
  <TextField
    v-else
    :model-value="profile.caste ?? ''"
    :label="t('steps.community')"
    maxlength="100"
    @update:model-value="emit('change', { caste: $event || null })"
  />
  <div class="pair">
    <SelectField
      :model-value="profile.rashi"
      :label="t('steps.rashi')"
      :options="options.rashi.value"
      @update:model-value="emit('change', { rashi: $event as Rashi })"
    />
    <SelectField
      :model-value="profile.star"
      :label="t('steps.star')"
      :options="options.star.value"
      @update:model-value="emit('change', { star: $event as Star })"
    />
  </div>
  <TextField
    :model-value="profile.time_of_birth?.slice(0, 5) ?? ''"
    :label="t('steps.birthTime')"
    type="time"
    :disabled="unknownTime"
    @update:model-value="emit('change', { time_of_birth: $event || null })"
  />
  <label class="unknown">
    <input v-model="unknownTime" type="checkbox" />
    <span>{{ t('steps.unknownTime') }}</span>
  </label>
  <TextField
    :model-value="profile.birth_place ?? ''"
    :label="t('steps.birthPlace')"
    :placeholder="t('steps.placeExample')"
    maxlength="200"
    autocomplete="off"
    @update:model-value="emit('change', { birth_place: $event || null })"
  />

  <InfoPanel :title="t('horoscope.title')">
    <p v-if="profile.horoscope_key" class="added">
      <AppIcon name="check" :size="20" />{{ t('horoscope.added') }}
    </p>
    <p v-else>{{ t(staff ? 'horoscope.staffText' : 'horoscope.text') }}</p>
    <template v-if="!agreeing">
      <div class="pair">
        <FileButton
          :label="t('horoscope.addFile')"
          accept="image/jpeg,image/png,image/webp,image/heic,application/pdf"
          :busy="busy === 'file'"
          @chosen="upload"
        />
        <!-- The member must agree to this one. -->
        <v-btn v-if="!staff" variant="outlined" color="primary" @click="ask">{{ t('horoscope.create') }}</v-btn>
      </div>
    </template>
    <template v-else>
      <p>{{ t('horoscope.agree') }}</p>
      <v-btn color="primary" :loading="busy === 'create'" @click="create">{{ t('horoscope.agreeButton') }}</v-btn>
      <v-btn variant="text" color="primary" @click="agreeing = false">{{ t('notNow') }}</v-btn>
    </template>
    <p v-if="problem" class="problem" role="alert">{{ t(`horoscope.${problem}`) }}</p>
  </InfoPanel>
</template>

<script lang="ts" setup>
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { castesApi } from '@/api/castes'
import { profilesApi } from '@/api/profiles'
import AppIcon from '@/design/AppIcon.vue'
import FileButton from '@/design/FileButton.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import SelectField from '@/design/SelectField.vue'
import TextField from '@/design/TextField.vue'
import type { Profile, Rashi, Star } from '@/types'
import { useOptions } from '../options'
import { uploadFor } from '../upload'

const props = defineProps<{ profile: Profile; save: () => Promise<boolean>; staff?: boolean }>()
const emit = defineEmits<{ change: [part: Partial<Profile>]; stored: [part: Partial<Profile>] }>()

const { t } = useI18n()
const options = useOptions()
const castes = ref<string[]>([])
const unknownTime = ref(false)
const agreeing = ref(false)
const busy = ref<'file' | 'create'>()
const problem = ref<string>()

castesApi.list().then(
  (list) => (castes.value = list),
  () => {}, // They can write it instead.
)

watch(unknownTime, (unknown) => {
  if (unknown) emit('change', { time_of_birth: null })
})

/** Keeps an answer that is not in the list, such as one that staff wrote. */
function withOwn(list: { value: string; title: string }[], own: string | null) {
  return own && !list.some((o) => o.value === own) ? [...list, { value: own, title: own }] : list
}

async function upload(file: File) {
  busy.value = 'file'
  problem.value = undefined
  try {
    emit('stored', { horoscope_key: await uploadFor(props.profile.id, 'horoscope', file) })
  } catch {
    problem.value = 'notUploaded'
  } finally {
    busy.value = undefined
  }
}

function ask() {
  const { date_of_birth, time_of_birth, birth_place } = props.profile
  const complete = date_of_birth && time_of_birth && birth_place
  problem.value = complete ? undefined : 'incomplete'
  agreeing.value = !!complete
}

async function create() {
  busy.value = 'create'
  problem.value = undefined
  try {
    // It is made from the birth details on the server.
    if (!(await props.save())) throw new Error('not saved')
    emit('stored', { horoscope_key: (await profilesApi.createHoroscope()).horoscope_key })
    agreeing.value = false
  } catch (error: any) {
    const code = error?.response?.data?.code
    problem.value = code === 'place_not_found' ? 'placeNotFound' : 'notCreated'
  } finally {
    busy.value = undefined
  }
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

.unknown {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 44px;
}

.unknown input {
  flex: none;
  width: 24px;
  height: 24px;
  margin: 0;
  accent-color: var(--vb-blue);
}

.added {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--vb-green);
  font-weight: 600;
}

.problem {
  color: var(--vb-rose);
}
</style>
