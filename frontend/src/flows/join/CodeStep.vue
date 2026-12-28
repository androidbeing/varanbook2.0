<!-- M03: the six digits from the SMS. -->
<template>
  <FlowPage ref="page" :title="t('code.title')" :subtitle="t('code.sentTo', { phone })" back @back="emit('change')">
    <v-form :id="form" @submit.prevent="submit">
      <v-otp-input
        v-model="digits"
        :length="6"
        :label="t('code.digit', ['{0}'])"
        :disabled="busy"
        autofocus
        class="digits"
        @finish="tried || submit()"
      />
    </v-form>
    <p v-if="wait > 0" class="quiet">{{ t('code.againIn', { seconds: wait }) }}</p>
    <v-btn v-else variant="text" color="primary" @click="sendAgain">{{ t('code.again') }}</v-btn>
    <v-btn variant="text" color="primary" @click="emit('change')">{{ t('code.changeNumber') }}</v-btn>
    <InfoPanel v-if="problem" late role="alert">
      <p>{{ problem }}</p>
      <slot name="problem" />
    </InfoPanel>
    <template #foot>
      <v-btn type="submit" :form="form" color="primary" size="large" :loading="busy" :disabled="digits.length < 6">
        {{ t('continue') }}
      </v-btn>
    </template>
  </FlowPage>
</template>

<script lang="ts" setup>
import { onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import FlowPage from '@/design/FlowPage.vue'
import InfoPanel from '@/design/InfoPanel.vue'

const props = defineProps<{ phone: string; busy: boolean; problem?: string }>()
const emit = defineEmits<{ submit: [code: string]; again: []; change: [] }>()

const { t } = useI18n()
const form = useId()
const page = ref<InstanceType<typeof FlowPage>>()
const digits = ref('')
// After a wrong code the digits stay. Each corrected digit would send it again,
// so from then on only the button does.
const tried = ref(false)
const wait = ref(30)
const clock = setInterval(() => wait.value--, 1000)

onMounted(() => window.scrollTo(0, 0))
onBeforeUnmount(() => clearInterval(clock))

function submit() {
  if (digits.value.length !== 6 || props.busy) return
  tried.value = true
  emit('submit', digits.value)
}

function sendAgain() {
  wait.value = 30
  digits.value = ''
  tried.value = false
  emit('again')
}
</script>

<style scoped>
.digits {
  padding: 0;
}

.digits :deep(.v-otp-input__content) {
  gap: 8px;
  max-width: none;
  height: 58px;
  padding: 0;
}

.digits :deep(input) {
  font-size: 24px;
  font-weight: 600;
}
</style>
