<!-- What the other family is looking for, asked for only when someone wants to know. -->
<template>
  <section>
    <h2>{{ t('person.theyWant') }}</h2>
    <div v-if="!asked"><v-btn variant="outlined" color="primary" @click="asked = true">{{ t('person.seeWishes') }}</v-btn></div>
    <PageState v-else-if="isPending || isError" :failed="isError" @retry="refetch" />
    <FactList v-else-if="facts.length" :facts="facts" />
    <p v-else>{{ t('person.noWishes') }}</p>
  </section>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { preferencesApi } from '@/api/profiles'
import FactList from '@/design/FactList.vue'
import PageState from '@/design/PageState.vue'
import { useFacts } from '@/flows/today/useFacts'

const props = defineProps<{ profileId: string }>()
const { t } = useI18n()
const { option } = useFacts()
const asked = ref(false)

const { data, isPending, isError, refetch } = useQuery({
  queryKey: computed(() => ['wishes', props.profileId]),
  queryFn: () => preferencesApi.get(props.profileId),
  enabled: asked,
})

const range = (from: number | null, to: number | null) =>
  from && to ? t('filters.fromTo', { from, to }) : from ? t('filters.from', { from }) : to ? t('filters.upTo', { to }) : null
const list = (group: string, values: string[]) => values.map((v) => option(group, v)).join(', ')

const facts = computed(() => {
  const w = data.value
  if (!w) return []
  const height = range(w.height_min_cm, w.height_max_cm)
  return [
    { name: t('person.choice.age'), value: range(w.age_min, w.age_max) },
    { name: t('person.choice.height'), value: height && t('filters.heights', { range: height }) },
    { name: t('person.choice.marital'), value: list('marital', w.marital_statuses) },
    { name: t('person.choice.education'), value: list('qualification', w.qualifications) },
    { name: t('person.choice.lives_in'), value: w.current_locations.join(', ') },
    { name: t('person.choice.community'), value: w.castes.join(', ') },
    { name: t('person.choice.dhosam'), value: list('dhosam', w.dhosam) },
    { name: t('person.choice.rashi'), value: list('rashi', w.rashi) },
    { name: t('person.choice.star'), value: list('star', w.star) },
  ].filter((f) => f.value)
})
</script>

<style scoped>
section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

p {
  margin: 0;
  color: var(--vb-quiet);
  font-size: 16px;
}
</style>
