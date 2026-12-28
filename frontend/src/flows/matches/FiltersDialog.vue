<!-- M14 -->
<template>
  <v-dialog v-model="open" :fullscreen="narrow" max-width="560" scrollable :aria-label="t('filters.title')">
    <form class="vb-dialog" @submit.prevent="apply(draft)">
      <header>
        <h2>{{ t('filters.title') }}</h2>
        <v-btn variant="text" color="primary" @click="open = false">{{ t('member.close') }}</v-btn>
      </header>
      <div class="fields">
        <RangeFields
          :from="draft.age_min"
          :to="draft.age_max"
          :from-label="t('wishes.ageFrom')"
          :to-label="t('wishes.ageTo')"
          :options="AGES"
          @change="(age_min, age_max) => Object.assign(draft, { age_min, age_max })"
        />
        <RangeFields
          :from="draft.height_min"
          :to="draft.height_max"
          :from-label="t('wishes.heightFrom')"
          :to-label="t('wishes.heightTo')"
          :options="options.heights.value"
          @change="(height_min, height_max) => Object.assign(draft, { height_min, height_max })"
        />
        <ChoiceChips v-model="draft.marital" :label="t('steps.marital')" :any="t('any')" :options="options.marital.value" />
        <ChoiceChips
          v-model="draft.education"
          :label="t('steps.education')"
          :any="t('any')"
          :options="options.qualification.value"
        />
        <TextField
          v-model="places"
          :label="t('steps.livesIn')"
          :placeholder="t('wishes.anywhere')"
          :hint="t('wishes.placesHint')"
          persistent-hint
        />
        <ChoiceChips v-model="draft.dhosam" :label="t('member.dhosam')" :any="t('any')" :options="options.dhosam.value" />
        <ChoiceChips
          v-if="community"
          :model-value="draft.same_community ? ['same'] : []"
          :label="t('steps.community')"
          :any="t('any')"
          :options="[{ value: 'same', title: t('wishes.sameAsMine') }]"
          @update:model-value="draft.same_community = !!$event?.length"
        />
        <ChoiceChips v-model="only" :label="t('filters.only')" :options="ONLY.map((value) => ({ value, title: t(`filters.${value}`) }))" />
        <p>{{ t('filters.hiddenOnes') }}</p>
      </div>
      <footer>
        <v-btn type="submit" color="primary" size="large">{{ t('filters.show') }}</v-btn>
        <v-btn variant="text" color="primary" @click="apply(noFilters())">{{ t('filters.clear') }}</v-btn>
      </footer>
    </form>
  </v-dialog>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useDisplay } from 'vuetify'
import ChoiceChips from '@/design/ChoiceChips.vue'
import RangeFields, { AGES } from '@/design/RangeFields.vue'
import TextField from '@/design/TextField.vue'
import { useOptions } from '@/flows/join/options'
import { noFilters, ONLY, type Filters } from './filters'

const props = defineProps<{ filters: Filters; community: boolean }>()
const emit = defineEmits<{ change: [filters: Filters] }>()
const open = defineModel<boolean>({ required: true })

const { t } = useI18n()
const { width } = useDisplay()
const narrow = computed(() => width.value <= 600)
const options = useOptions()

const draft = ref(noFilters())
const places = ref('')
const only = computed({
  get: () => ONLY.filter((name) => draft.value[name]),
  set: (chosen) => ONLY.forEach((name) => (draft.value[name] = chosen.includes(name))),
})

watch(open, (isOpen) => {
  if (!isOpen) return
  draft.value = { ...props.filters }
  places.value = props.filters.lives_in.join(', ')
}, { immediate: true })
watch(places, (typed) => {
  draft.value.lives_in = (typed ?? '').split(',').map((place) => place.trim()).filter(Boolean)
})

function apply(filters: Filters) {
  emit('change', filters)
  open.value = false
}
</script>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border-radius: 16px;
  background: #ffffff;
  color: var(--vb-text);
}

:deep(.v-dialog--fullscreen) form,
.v-dialog--fullscreen form {
  height: 100%;
  border-radius: 0;
}

header,
footer {
  flex: none;
  padding: 14px 20px;
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--vb-line);
}

h2 {
  margin: 0;
  font-size: 22px;
}

.fields {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-height: 0;
  overflow-y: auto;
  padding: 20px;
}

p {
  margin: 0;
  color: var(--vb-quiet);
  font-size: 15px;
  line-height: 1.5;
}

footer {
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-top: 1px solid var(--vb-line);
}
</style>
