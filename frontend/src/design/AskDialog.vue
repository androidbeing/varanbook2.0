<!-- Asks before a step that others notice, if needed with a message to write. -->
<template>
  <v-dialog v-model="open" max-width="480" :persistent="busy" :aria-label="title">
    <form class="vb-dialog" @submit.prevent="emit('confirm')">
      <h2>{{ title }}</h2>
      <p>{{ text }}</p>
      <slot />
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <div>
        <v-btn variant="outlined" color="primary" :disabled="busy" @click="open = false">
          {{ t('member.cancel') }}
        </v-btn>
        <v-btn type="submit" :color="serious ? 'error' : 'primary'" :loading="busy">
          {{ button }}
        </v-btn>
      </div>
    </form>
  </v-dialog>
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'

defineProps<{
  title: string
  text: string
  button: string
  busy?: boolean
  serious?: boolean
  error?: string
}>()
const open = defineModel<boolean>({ required: true })
const emit = defineEmits<{ confirm: [] }>()
const { t } = useI18n()
</script>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 24px 20px 20px;
  border-radius: 16px;
  background: #ffffff;
  color: var(--vb-text);
  font-size: 16px;
  line-height: 1.5;
}

h2 {
  margin: 0;
  font-size: 21px;
  line-height: 1.3;
}

p {
  margin: 0;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}

div {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

div .v-btn {
  flex: 1 1 140px;
}
</style>
