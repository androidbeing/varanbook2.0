<!-- M06 to M10: five steps that save by themselves. -->
<template>
  <FlowPage ref="page" :title="t(`steps.title${step}`)" :back="step > 1" @back="go(step - 1)">
    <template #header>
      <div class="progress">
        <span>{{ t('steps.count', { step }) }}</span>
        <span class="bars" aria-hidden="true">
          <i v-for="n in STEPS" :key="n" :class="{ done: n <= step }" />
        </span>
      </div>
    </template>

    <BasicStep v-if="step === 1" :profile="form" :gender-fixed="genderFixed" :tried="tried" @change="change" />
    <BirthStep v-else-if="step === 2" :profile="form" :save="profileSaver.flush" @change="change" @stored="stored" />
    <WorkStep v-else-if="step === 3" :profile="form" @change="change" />
    <PhotosStep v-else-if="step === 4" :profile="form" @change="change" @stored="stored" />
    <WishesStep v-else :wishes="wanted" :community="form.caste" @change="changeWishes" />

    <template #foot>
      <SaveNote :state="state" />
      <v-btn color="primary" size="large" :loading="busy" @click="next">
        {{ t(step < STEPS ? 'steps.next' : isWaiting ? 'steps.send' : 'steps.finish') }}
      </v-btn>
      <v-btn variant="text" color="primary" :to="{ name: 'dashboard' }">{{ t('steps.later') }}</v-btn>
    </template>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { preferencesApi, profilesApi } from '@/api/profiles'
import FlowPage from '@/design/FlowPage.vue'
import SaveNote from '@/design/SaveNote.vue'
import { useAutosave } from '@/design/useAutosave'
import type { PartnerPreference, Profile } from '@/types'
import { basicsProblem, STEPS } from './progress'
import BasicStep from './steps/BasicStep.vue'
import BirthStep from './steps/BirthStep.vue'
import PhotosStep from './steps/PhotosStep.vue'
import WishesStep from './steps/WishesStep.vue'
import WorkStep from './steps/WorkStep.vue'

const props = defineProps<{ step: number; profile: Profile; wishes: PartnerPreference | null }>()

const { t } = useI18n()
const router = useRouter()
const queries = useQueryClient()
const page = ref<InstanceType<typeof FlowPage>>()
const tried = ref(false)
const busy = ref(false)

const profileSaver = useAutosave<Profile>(`profile:${props.profile.id}`, (changes) =>
  profilesApi.updateMe(changes),
)
const form = reactive({ ...props.profile, ...profileSaver.unsent }) as Profile

const wishSaver = useAutosave<PartnerPreference>(`wishes:${props.profile.id}`, () =>
  // The server replaces them all.
  preferencesApi.upsert(props.profile.id, wanted),
)
const wanted = reactive({ ...props.wishes, ...wishSaver.unsent }) as Partial<PartnerPreference>

const isWaiting = computed(() => form.status === 'pending')
// The server keeps the gender once the person has finished the steps.
const isJoining = props.profile.join_step != null && props.profile.join_step < STEPS
const genderFixed = !!props.profile.gender && !isJoining

const state = computed(() => {
  const states = [profileSaver.state.value, wishSaver.state.value]
  const worst = (['refused', 'waiting', 'saving', 'saved'] as const).find((s) => states.includes(s))
  return worst ?? 'idle'
})

function change(part: Partial<Profile>) {
  Object.assign(form, part)
  profileSaver.change(part)
}

/** For files, which the server has saved already. */
function stored(part: Partial<Profile>) {
  Object.assign(form, part)
}

function changeWishes(part: Partial<PartnerPreference>) {
  Object.assign(wanted, part)
  wishSaver.change(part)
}

const go = (step: number) => router.push({ name: 'profile-steps', params: { step } })

async function next() {
  const problem = basicsProblem(form)
  if ((props.step === 1 || props.step === STEPS) && (problem.gender || problem.born)) {
    tried.value = true
    if (props.step === STEPS) await go(1)
    return
  }
  busy.value = true
  try {
    if (form.join_step != null && form.join_step < props.step) change({ join_step: props.step })
    const saved = (await Promise.all([profileSaver.flush(), wishSaver.flush()])).every(Boolean)
    if (props.step < STEPS) {
      // Without a connection people can go on, and it is sent later.
      if (state.value !== 'refused') await go(props.step + 1)
    } else if (saved) {
      await router.push({ name: isWaiting.value ? 'profile-sent' : 'dashboard' })
    }
  } finally {
    busy.value = false
  }
}

watch(
  () => props.step,
  async () => {
    await nextTick()
    page.value?.toTop()
  },
)

// The other pages keep a copy of the profile for a while.
onBeforeUnmount(() => queries.invalidateQueries({ queryKey: ['my-profile'] }))
</script>

<style scoped>
.progress {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 14px;
  font-size: 15px;
  font-weight: 600;
}

.bars {
  display: flex;
  gap: 5px;
}

i {
  flex: 1;
  height: 6px;
  border-radius: 3px;
  background: #5a93d2;
}

.done {
  background: #ffffff;
}
</style>
