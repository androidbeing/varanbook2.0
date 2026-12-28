<template>
  <PageState v-if="!list.data.value || !lock.data.value" :failed="list.isError.value || lock.isError.value" @retry="retry" />
  <template v-else>
    <p>{{ t('settings.communitiesText') }}</p>
    <form novalidate @submit.prevent="add">
      <div class="name">
        <TextField v-model="typed" :label="t('settings.community')" maxlength="100" autocomplete="off" :error-messages="problem" />
      </div>
      <v-btn type="submit" color="primary" :loading="busy === ADDING">{{ t('settings.addCommunity') }}</v-btn>
    </form>
    <ul v-if="list.data.value.length" class="vb-list">
      <li v-for="name in list.data.value" :key="name">
        <span>{{ name }}</span>
        <v-btn variant="text" color="primary" :loading="busy === name" :aria-label="`${t('member.removeNote')}: ${name}`" @click="remove(name)">
          {{ t('member.removeNote') }}
        </v-btn>
      </li>
    </ul>
    <p v-else class="quiet">{{ t('settings.noCommunities') }}</p>
    <ToggleRow :label="t('settings.sameOnly')" :text="t('settings.sameOnlyText')" :value="lock.data.value.caste_locked" :busy="busy === LOCK" @change="setLock" />
    <p v-if="failed" class="error" role="alert">{{ t('member.failed') }}</p>
  </template>
</template>

<script lang="ts" setup>
import { ref, watch } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { castesApi } from '@/api/castes'
import PageState from '@/design/PageState.vue'
import TextField from '@/design/TextField.vue'
import ToggleRow from '@/design/ToggleRow.vue'

const ADDING = Symbol('adding')
const LOCK = Symbol('lock')

const { t } = useI18n()
const queries = useQueryClient()
const list = useQuery({ queryKey: ['communities'], queryFn: castesApi.list, staleTime: 0 })
const lock = useQuery({ queryKey: ['same-community-only'], queryFn: castesApi.getLockStatus, staleTime: 0 })
const retry = () => Promise.all([list.refetch(), lock.refetch()])

const typed = ref('')
const problem = ref<string>()
const busy = ref<string | symbol>()
const failed = ref(false)
watch(typed, () => (problem.value = undefined))

async function change(what: string | symbol, work: () => Promise<void>) {
  busy.value = what
  failed.value = false
  try {
    await work()
  } catch {
    failed.value = true
  } finally {
    busy.value = undefined
  }
}

function keep(names: string[]) {
  queries.setQueryData(['communities'], names)
  void queries.invalidateQueries({ queryKey: ['today'] })
}

function add() {
  const name = typed.value.trim()
  const isKnown = list.data.value!.some((one) => one.toLowerCase() === name.toLowerCase())
  if (!name || isKnown) {
    problem.value = t(name ? 'settings.known' : 'required')
    return
  }
  void change(ADDING, async () => {
    keep(await castesApi.add(name))
    typed.value = ''
  })
}

const remove = (name: string) => change(name, async () => keep(await castesApi.remove(name)))
const setLock = (on: boolean) =>
  change(LOCK, async () => void queries.setQueryData(['same-community-only'], await castesApi.setLockStatus(on)))
</script>

<style scoped>
p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 12px;
}

.name {
  flex: 1 1 220px;
}

li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 52px;
  border-bottom: 1px solid var(--vb-line);
  font-size: 17px;
  overflow-wrap: anywhere;
}

.quiet {
  color: var(--vb-quiet);
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
