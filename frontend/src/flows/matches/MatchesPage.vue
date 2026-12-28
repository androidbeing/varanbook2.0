<!-- M13 and M17, with M15 on a page of its own, or beside the list where both fit (T01). -->
<template>
  <PageHeader v-if="alone" :title="t('person.title')" :back="{ title: t('nav.matches'), to: list }" />
  <PageHeader v-else :title="t('nav.matches')">
    <v-btn v-if="page && !page.basic" to="/my-interests?tab=saved"><AppIcon name="save" :size="20" class="mr-2" />{{ t('matches.saved') }}</v-btn>
  </PageHeader>
  <div class="vb-page">
    <InfoPanel v-if="!online" class="offline" :title="t('matches.offline')" role="status">
      <p>{{ t('matches.offlineText') }}</p>
    </InfoPanel>
    <MatchView v-if="alone" :id="id!" @blocked="router.replace(list)" />
    <ApprovalNotice v-else-if="me && isUnapproved" :profile="me" @asked="refetchMe()" />
    <div v-else class="both">
      <div class="list">
        <TextField
          v-model="typed"
          type="search"
          :label="t('matches.search')"
          :placeholder="t('matches.name')"
          maxlength="100"
          autocomplete="off"
        />
        <div v-if="!page?.basic" class="tools">
          <v-btn variant="outlined" color="primary" @click="choosing = true">
            <AppIcon name="filter" :size="20" class="mr-2" />{{ chips.length ? t('filters.count', { n: chips.length }) : t('filters.title') }}
          </v-btn>
          <v-menu>
            <template #activator="{ props: menu }">
              <v-btn v-bind="menu" variant="outlined" color="primary">{{ t(`matches.sort.${sort}`) }}</v-btn>
            </template>
            <v-list>
              <v-list-item
                v-for="order in SORTS"
                :key="order"
                :title="t(`matches.sort.${order}`)"
                :active="order === sort"
                color="primary"
                @click="go({ sort: order })"
              />
            </v-list>
          </v-menu>
        </div>
        <ul v-if="chips.length" class="chips" :aria-label="t('filters.title')">
          <li v-for="chip in chips" :key="chip.title">
            <button type="button" :aria-label="t('filters.remove', { name: chip.title })" @click="go({ filters: chip.without })">
              {{ chip.title }}<span aria-hidden="true">×</span>
            </button>
          </li>
        </ul>

        <PageState v-if="!page" :failed="isError" @retry="refetch" />
        <InfoPanel v-else-if="page.caste_missing" :title="t('matches.communityFirst')">
          <p>{{ t('matches.communityText') }}</p>
          <div><v-btn color="primary" to="/my-profile">{{ t('sent.improve') }}</v-btn></div>
        </InfoPanel>
        <InfoPanel v-else-if="!page.total" :title="t(isNarrowed ? 'matches.noFit' : 'matches.nobody')">
          <p v-if="page.wider_ages">{{ t('matches.widerText', { n: page.wider_ages.more }, page.wider_ages.more) }}</p>
          <p v-else>{{ t(isNarrowed ? 'matches.noFitText' : 'matches.nobodyText') }}</p>
          <div v-if="page.wider_ages">
            <v-btn color="primary" @click="widen(page.wider_ages)">{{ widerLabel(page.wider_ages) }}</v-btn>
          </div>
          <div v-if="chips.length"><v-btn variant="outlined" color="primary" @click="choosing = true">{{ t('matches.change') }}</v-btn></div>
        </InfoPanel>
        <template v-else>
          <p class="count" role="status">{{ t('matches.count', { n: page.total }, page.total) }}</p>
          <ul class="people">
            <li v-for="match in page.items" :key="match.profile.id">
              <PersonRow :match="match" :on="wide && match.profile.id === shown" :to="{ path: `/profiles/${match.profile.id}`, query: route.query }" />
            </li>
          </ul>
          <nav v-if="page.pages > 1" :aria-label="t('nav.matches')">
            <v-btn variant="outlined" color="primary" :disabled="number === 1" @click="go({ page: number - 1 })">{{ t('members.before') }}</v-btn>
            <span>{{ t('members.page', { page: number, pages: page.pages }) }}</span>
            <v-btn variant="outlined" color="primary" :disabled="number >= page.pages" @click="go({ page: number + 1 })">{{ t('members.after') }}</v-btn>
          </nav>
        </template>
      </div>
      <div v-if="wide && shown" class="one"><MatchView :id="shown" @blocked="router.replace(list)" /></div>
    </div>
  </div>
  <FiltersDialog v-model="choosing" :filters="filters" :community="!!me?.caste" @change="go({ filters: $event })" />
</template>

<script lang="ts" setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { useDisplay } from 'vuetify'
import { matchesApi } from '@/api/matches'
import ApprovalNotice from '@/components/profiles/ApprovalNotice.vue'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import TextField from '@/design/TextField.vue'
import type { MatchPage } from '@/types'
import FiltersDialog from './FiltersDialog.vue'
import MatchView from './MatchView.vue'
import PersonRow from './PersonRow.vue'
import { fromAddress, toAddress, useFilterChips, type Filters } from './filters'
import { useMe } from './useMe'
import { useOnline } from './useOnline'

const props = defineProps<{ id?: string }>()
const SORTS = ['fit', 'newest'] as const
type Sort = (typeof SORTS)[number]

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { width } = useDisplay()
const online = useOnline()
const { me, refetchMe, isUnapproved, mayLook } = useMe()

const wide = computed(() => width.value > 960)
const alone = computed(() => !!props.id && !wide.value)

// The address keeps what was asked, so that "back" and a reload return to it.
const filters = computed(() => fromAddress(route.query))
const sort = computed<Sort>(() => (route.query.sort === 'newest' ? 'newest' : 'fit'))
const number = computed(() => Math.max(1, Number(route.query.page) || 1))
const search = computed(() => String(route.query.search ?? ''))
const list = computed(() => ({ path: '/profiles', query: route.query }))
const chips = useFilterChips(filters)
const isNarrowed = computed(() => !!(chips.value.length || search.value))
const choosing = ref(false)

/** Asks for something else. Everything but another page starts at the first. */
function go(change: { filters?: Filters; sort?: Sort; page?: number; search?: string }) {
  const next = { filters: filters.value, sort: sort.value, search: search.value, page: 1, ...change }
  return router.replace({
    path: '/profiles',
    query: {
      ...toAddress(next.filters),
      ...(next.search && { search: next.search }),
      ...(next.sort !== 'fit' && { sort: next.sort }),
      ...(next.page > 1 && { page: String(next.page) }),
    },
  })
}

const typed = ref(search.value)
let timer: ReturnType<typeof setTimeout>
watch(typed, (text) => {
  clearTimeout(timer)
  const wanted = (text ?? '').trim()
  timer = setTimeout(() => wanted !== search.value && void go({ search: wanted }), 400)
})
onBeforeUnmount(() => clearTimeout(timer))

const { data: page, isError, refetch } = useQuery({
  queryKey: computed(() => ['matches', toAddress(filters.value), sort.value, search.value, number.value]),
  queryFn: () =>
    matchesApi.list({
      ...toAddress(filters.value),
      sort: sort.value,
      search: search.value || undefined,
      page: number.value,
      size: 20,
    }),
  enabled: computed(() => mayLook.value && !alone.value),
  placeholderData: keepPreviousData,
})
// Beside the list, somebody is always open.
const shown = computed(() => props.id || page.value?.items[0]?.profile.id)

type Wider = NonNullable<MatchPage['wider_ages']>
const widen = ({ age_min, age_max }: Wider) => go({ filters: { ...filters.value, age_min, age_max } })
function widerLabel({ age_min: from, age_max: to }: Wider) {
  if (from && to) return t('matches.widen', { range: t('filters.fromTo', { from, to }) })
  return t('matches.widen', { range: from ? t('filters.from', { from }) : t('filters.upTo', { to }) })
}
</script>

<style scoped>
.offline {
  margin-bottom: 16px;
}

.both {
  display: flex;
  align-items: flex-start;
  gap: 32px;
}

.list {
  flex: 1 1 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.one {
  position: sticky;
  top: 0;
  flex: 1.25 1 0;
  min-width: 0;
  /* All of it is in view below the header, with the button at its foot. */
  max-height: calc(100vh - 150px);
  overflow-y: auto;
  padding: 0 4px;
}

.tools {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.tools .v-btn {
  flex: 1 1 130px;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chips button {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 6px 14px 6px 16px;
  border: 0;
  border-radius: 22px;
  background: var(--vb-blue);
  color: #ffffff;
  font: inherit;
  font-size: 15px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.chips span {
  font-size: 20px;
  line-height: 1;
}

.count {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
}

.people {
  margin-top: -8px;
}

nav {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  font-size: 16px;
}
</style>
