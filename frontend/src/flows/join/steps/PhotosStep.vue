<!-- M09 -->
<template>
  <div class="photos">
    <figure v-for="(key, i) in keys" :key="key">
      <img v-if="urls[key]" :src="urls[key]" :alt="t('photos.photo', { number: i + 1 })" />
      <div v-else class="empty" />
      <button type="button" :disabled="busy" :aria-label="t('photos.removeNumber', { number: i + 1 })" @click="remove(key)">
        {{ t('photos.remove') }}
      </button>
    </figure>
    <FileButton
      v-if="keys.length < MOST"
      tile
      class="add"
      :label="t('photos.add')"
      accept="image/jpeg,image/png,image/webp,image/heic"
      :busy="busy"
      @chosen="add"
    />
  </div>
  <p class="quiet">{{ t('photos.hint', { most: MOST }) }}</p>
  <p v-if="failed" class="problem" role="alert">{{ t('photos.failed') }}</p>
  <RadioCards v-model="audience" :label="t('photos.who')" :options="audiences" />
  <p class="phone"><AppIcon name="lock" />{{ t('photos.phoneHidden') }}</p>
</template>

<script lang="ts" setup>
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { filesApi } from '@/api/profiles'
import AppIcon from '@/design/AppIcon.vue'
import FileButton from '@/design/FileButton.vue'
import RadioCards from '@/design/RadioCards.vue'
import type { Profile } from '@/types'
import { uploadFor } from '../upload'

type Audience = 'members' | 'accepted' | 'centre'

const MOST = 10
const props = defineProps<{ profile: Profile }>()
const emit = defineEmits<{ change: [part: Partial<Profile>]; stored: [part: Partial<Profile>] }>()

const { t } = useI18n()
const busy = ref(false)
const failed = ref(false)
const urls = reactive<Record<string, string>>({})
const keys = computed(() => props.profile.photo_keys ?? [])

watch(
  keys,
  (all) => {
    for (const key of all) {
      if (urls[key]) continue
      filesApi.presignGet(key).then(
        ({ url }) => (urls[key] = url),
        () => {}, // The empty frame stays.
      )
    }
  },
  { immediate: true },
)

// Older servers cannot keep photos from the people whom someone accepts, so they
// must not be promised that.
const audiences = computed(() =>
  (['members', 'accepted', 'centre'] as Audience[])
    .filter((who) => who !== 'centre' || props.profile.photos_centre_only != null)
    .map((value) => ({ value, title: t(`photos.${value}`) })),
)
const audience = computed<Audience>({
  get: () => {
    if (props.profile.photos_centre_only) return 'centre'
    return props.profile.photo_visible ? 'members' : 'accepted'
  },
  set: (who) =>
    emit('change', {
      photo_visible: who === 'members',
      ...(props.profile.photos_centre_only != null && { photos_centre_only: who === 'centre' }),
    }),
})

async function working(work: () => Promise<string[]>) {
  busy.value = true
  failed.value = false
  try {
    emit('stored', { photo_keys: await work() })
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}

const add = (file: File) =>
  working(async () => [...keys.value, await uploadFor(props.profile.id, 'profile_photo', file)])

const remove = (key: string) =>
  working(async () => {
    await filesApi.deletePhoto(props.profile.id, key)
    return keys.value.filter((k) => k !== key)
  })
</script>

<style scoped>
.photos {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 10px;
}

figure {
  display: flex;
  flex-direction: column;
  margin: 0;
}

img,
.empty {
  width: 100%;
  height: 128px;
  border-radius: 12px;
  background: var(--vb-pale);
  object-fit: cover;
}

figure button {
  min-height: 44px;
  border: 0;
  background: none;
  color: var(--vb-blue);
  font: inherit;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
}

p {
  margin: 0;
}

.quiet {
  color: var(--vb-quiet);
}

.problem {
  color: var(--vb-rose);
}

.phone {
  display: flex;
  gap: 10px;
}
</style>
