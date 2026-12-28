<template>
  <div>
    <v-btn variant="outlined" color="primary" :loading="busy" @click="open">{{ t('member.openHoroscope') }}</v-btn>
    <p v-if="failed" role="alert">{{ t('member.failed') }}</p>
  </div>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { filesApi } from '@/api/profiles'

const props = defineProps<{ file: string }>()
const { t } = useI18n()
const busy = ref(false)
const failed = ref(false)

async function open() {
  // Opened at once, as browsers block windows that open after a wait.
  const page = window.open('', '_blank')
  busy.value = true
  failed.value = false
  try {
    const { url } = await filesApi.presignGet(props.file)
    if (page) {
      page.opener = null
      page.location.href = url
    } else window.location.href = url
  } catch {
    page?.close()
    failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
p {
  margin: 6px 0 0;
  color: var(--vb-rose);
}
</style>
