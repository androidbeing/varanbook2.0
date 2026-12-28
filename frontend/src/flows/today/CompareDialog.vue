<!-- Two profiles next to each other, to see whether someone has joined twice. -->
<template>
  <v-dialog
    :model-value="true"
    max-width="720"
    :aria-label="t('member.compareTitle')"
    @update:model-value="emit('close')"
  >
    <section class="vb-dialog">
      <h2>{{ t('member.compareTitle') }}</h2>
      <PageState v-if="!other" :failed="isError" @retry="refetch" />
      <table v-else>
        <thead>
          <tr>
            <td></td>
            <th scope="col">{{ t('member.newOne') }}</th>
            <th scope="col">{{ t('member.oldOne') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.name">
            <th scope="row">{{ row.name }}</th>
            <td>{{ row.one ?? '—' }}</td>
            <td>{{ row.two ?? '—' }}</td>
          </tr>
        </tbody>
      </table>
      <div>
        <v-btn color="primary" @click="emit('close')">{{ t('member.close') }}</v-btn>
      </div>
    </section>
  </v-dialog>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { profilesApi } from '@/api/profiles'
import PageState from '@/design/PageState.vue'
import { useDates } from '@/design/useDates'
import type { MemberOverview, Profile } from '@/types'
import { useFacts } from './useFacts'

const props = defineProps<{ profile: Profile; overview: MemberOverview | null; otherId: string }>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
const { day } = useDates()
const facts = useFacts()

const { data: other, isError, refetch } = useQuery({
  queryKey: ['profile', props.otherId],
  queryFn: () => profilesApi.get(props.otherId),
})

const rows = computed(() => {
  const both = [props.profile, other.value!]
  const [one, two] = both.map((p) =>
    [
      { name: t('members.name'), value: p.full_name },
      { name: t('members.joined'), value: day(p.created_at) },
      { name: t('members.profile'), value: t(`members.status.${p.status}`) },
      ...facts.sections(p).flatMap((section) => section.facts),
    ].map((f) => [f.name, f.value || null] as const),
  )
  const right = new Map(two)
  const names = [...new Set([...one, ...two].map(([name]) => name))]
  const left = new Map(one)
  return names
    .map((name) => ({ name, one: left.get(name), two: right.get(name) }))
    .filter((row) => row.one || row.two)
})
</script>

<style scoped>
section {
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow-y: auto;
  padding: 24px 20px 20px;
  border-radius: 16px;
  background: #ffffff;
  color: var(--vb-text);
}

h2 {
  margin: 0;
  font-size: 21px;
  line-height: 1.3;
}

table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 15px;
  line-height: 1.4;
}

th,
td {
  padding: 9px 8px 9px 0;
  border-bottom: 1px solid var(--vb-line);
  text-align: left;
  vertical-align: top;
  overflow-wrap: anywhere;
}

tbody th {
  color: var(--vb-quiet);
  font-weight: 500;
}

tbody td {
  font-weight: 600;
}
</style>
