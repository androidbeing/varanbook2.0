<!-- Someone in a list of matches. As a tile, the photo is above the words on a wide page. -->
<template>
  <router-link :to="to" :class="['person', { tile, on }]" :aria-current="on || undefined">
    <img v-if="photo" :src="photo" alt="" />
    <span v-else class="none"><AppIcon name="user" :size="38" /></span>
    <span class="words">
      <strong>{{ nameAndAge(match.profile.full_name || '—', match.profile.date_of_birth) }}</strong>
      <span v-if="about" class="about">{{ about }}</span>
      <span v-if="note" class="note">{{ note }}</span>
      <FitBars v-else-if="match.fit.length" :fit="match.fit" />
    </span>
    <AppIcon name="next" :size="20" class="next" />
  </router-link>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { filesApi } from '@/api/profiles'
import AppIcon from '@/design/AppIcon.vue'
import { nameAndAge } from '@/design/useDates'
import type { Match } from '@/types'
import FitBars from './FitBars.vue'
import { useWords } from './useWords'

const props = defineProps<{ match: Match; to: RouteLocationRaw; tile?: boolean; on?: boolean; remark?: string }>()
const words = useWords()

const about = computed(() => words.summary(props.match.profile))
const note = computed(() => props.remark ?? words.interest(props.match.interest))

const key = computed(() => props.match.profile.photo_keys?.[0])
const { data: asked } = useQuery({
  queryKey: computed(() => ['file', key.value]),
  queryFn: async () => (await filesApi.presignGet(key.value!)).url,
  enabled: computed(() => props.match.photo_url === undefined && !!key.value),
})
const photo = computed(() => props.match.photo_url ?? asked.value)
</script>

<style scoped>
.person {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 0;
  border-bottom: 1px solid var(--vb-line);
  color: var(--vb-text);
  text-decoration: none;
}

.on {
  padding-inline: 10px;
  border-radius: 12px;
  background: var(--vb-pale);
}

img,
.none {
  flex: none;
  width: 88px;
  height: 108px;
  border-radius: 12px;
  background: var(--vb-pale);
}

img {
  object-fit: cover;
  object-position: top;
}

.none {
  display: grid;
  place-items: center;
  color: var(--vb-quiet);
}

.on .none {
  background: #ffffff;
}

.words {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  overflow-wrap: anywhere;
}

strong {
  font-size: 19px;
  line-height: 1.25;
  font-weight: 600;
}

.about {
  color: var(--vb-quiet);
  font-size: 16px;
  line-height: 1.4;
}

.note {
  font-size: 15px;
  line-height: 1.4;
}

.next {
  color: var(--vb-quiet);
}

@media (min-width: 1100px) {
  .tile {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    padding: 0;
    border: 0;
  }

  .tile img,
  .tile .none {
    width: 100%;
    height: 220px;
    border-radius: 16px;
  }

  .tile .words {
    flex: none;
  }

  .tile .next {
    display: none;
  }
}
</style>
