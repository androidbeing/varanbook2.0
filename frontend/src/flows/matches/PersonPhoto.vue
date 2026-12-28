<!-- Someone's first photo, or a sign in its place. Give it a size. -->
<template>
  <img v-if="photo" :src="photo" alt="" />
  <span v-else><AppIcon name="user" :size="38" /></span>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { filesApi } from '@/api/profiles'
import AppIcon from '@/design/AppIcon.vue'

/** Without `url`, the server is asked where to find the file. */
const props = defineProps<{ url?: string | null; file?: string | null }>()

const { data: asked } = useQuery({
  queryKey: computed(() => ['file', props.file]),
  queryFn: async () => (await filesApi.presignGet(props.file!)).url,
  enabled: computed(() => props.url === undefined && !!props.file),
})
const photo = computed(() => props.url ?? asked.value)
</script>

<style scoped>
img,
span {
  flex: none;
  border-radius: 12px;
  background: var(--vb-pale);
}

img {
  object-fit: cover;
  object-position: top;
}

span {
  display: grid;
  place-items: center;
  color: var(--vb-quiet);
}
</style>
