<!-- A member's photos, one at a time. -->
<template>
  <figure>
    <img v-if="url" :src="url" :alt="t('member.photoOf', { name })" />
    <div v-else class="none">
      <v-progress-circular v-if="isFetching" indeterminate color="primary" :aria-label="t('loading')" />
      <template v-else><AppIcon name="user" :size="72" />{{ t('member.noPhoto') }}</template>
    </div>
    <figcaption v-if="keys.length > 1">
      <span>{{ t('member.photo', { n: shown + 1, count: keys.length }) }}</span>
      <v-btn variant="text" color="primary" @click="shown = (shown + 1) % keys.length">
        {{ t('member.nextPhoto') }}
      </v-btn>
    </figcaption>
  </figure>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { filesApi } from '@/api/profiles'
import AppIcon from '@/design/AppIcon.vue'

const props = defineProps<{ name: string; keys: string[] }>()
const { t } = useI18n()
const shown = ref(0)
const key = computed(() => props.keys[shown.value])

const { data: url, isFetching } = useQuery({
  queryKey: computed(() => ['file', key.value]),
  queryFn: async () => (await filesApi.presignGet(key.value)).url,
  enabled: computed(() => !!key.value),
})
</script>

<style scoped>
figure {
  margin: 0;
}

img,
.none {
  width: 100%;
  height: 340px;
  border-radius: 16px;
  background: var(--vb-pale);
}

img {
  display: block;
  object-fit: contain;
}

.none {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: var(--vb-quiet);
  font-size: 16px;
}

figcaption {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 4px 12px;
  margin-top: 6px;
  color: var(--vb-quiet);
  font-size: 15px;
}
</style>
