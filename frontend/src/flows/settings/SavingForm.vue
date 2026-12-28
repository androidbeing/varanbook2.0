<!-- Fields with a button, which says whether they were saved. -->
<template>
  <form novalidate @submit.prevent="save">
    <slot :tried="tried" />
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="saved" class="saved" role="status">{{ t('settings.saved') }}</p>
    <div><v-btn type="submit" color="primary" :loading="busy">{{ t('settings.save') }}</v-btn></div>
  </form>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{
  /** Whether everything is filled in right. The fields say what is not. */
  right: boolean
  send: () => Promise<unknown>
  /** Says what went wrong, if it is known. */
  explain?: (error: any) => string | undefined
}>()
const { t } = useI18n()

const tried = ref(false)
const busy = ref(false)
const saved = ref(false)
const error = ref<string>()

async function save() {
  tried.value = true
  saved.value = false
  error.value = undefined
  if (!props.right) return
  busy.value = true
  try {
    await props.send()
    saved.value = true
  } catch (e) {
    error.value = props.explain?.(e) ?? t('member.failed')
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

p {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.error {
  color: var(--vb-rose);
}

.saved {
  color: var(--vb-green);
}
</style>
