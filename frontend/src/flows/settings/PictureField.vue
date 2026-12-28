<!-- A picture of the centre, such as its logo, that staff can replace. -->
<template>
  <div class="field">
    <img v-if="shown" :src="shown" :alt="name" />
    <div v-else class="empty">{{ t('settings.noPicture') }}</div>
    <div class="side">
      <p>{{ text }}</p>
      <FileButton :label="t(shown ? 'settings.replace' : 'settings.add')" accept="image/jpeg,image/png,image/webp" :busy="busy" @chosen="replace" />
      <p v-if="result" :class="result" :role="result === 'failed' ? 'alert' : 'status'">
        {{ t(result === 'failed' ? 'member.failed' : 'settings.saved') }}
      </p>
    </div>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { filesApi } from '@/api/profiles'
import FileButton from '@/design/FileButton.vue'

const props = defineProps<{
  name: string
  text: string
  purpose: 'tenant_logo' | 'upi_qr'
  /** The key of the present picture. */
  file?: string | null
}>()
const emit = defineEmits<{ saved: [] }>()
const { t } = useI18n()

const added = ref<string>()
const key = computed(() => added.value ?? props.file)
const { data: shown } = useQuery({
  queryKey: ['picture', key],
  queryFn: () => filesApi.presignGet(key.value!).then(({ url }) => url),
  enabled: computed(() => !!key.value),
})

const busy = ref(false)
const result = ref<'saved' | 'failed'>()

async function replace(file: File) {
  busy.value = true
  result.value = undefined
  try {
    const { upload_url, object_key } = await filesApi.presignAvatar({
      file_name: file.name,
      content_type: file.type,
      purpose: props.purpose,
    })
    await filesApi.putToS3(upload_url, file)
    if (props.purpose === 'tenant_logo') await filesApi.registerTenantLogo(object_key)
    else await filesApi.registerTenantUpiQr(object_key)
    added.value = object_key
    result.value = 'saved'
    emit('saved')
  } catch {
    result.value = 'failed'
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.field {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
}

img,
.empty {
  flex: none;
  width: 140px;
  height: 140px;
  border: 1.5px solid var(--vb-line);
  border-radius: 16px;
  object-fit: contain;
}

.empty {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 10px;
  background: var(--vb-pale);
  color: var(--vb-quiet);
  font-size: 15px;
  text-align: center;
}

.side {
  flex: 1 1 200px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}

p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
}

.saved {
  color: var(--vb-green);
  font-weight: 600;
}

.failed {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
