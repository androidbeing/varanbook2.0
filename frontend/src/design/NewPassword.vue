<!-- A new password, typed twice, with what it needs. Put it in a v-form, which checks it. -->
<template>
  <TextField v-model="password" :label="t('password.new')" :type="visible ? 'text' : 'password'" autocomplete="new-password" :rules="[required, strong]" />
  <TextField v-model="again" :label="t('password.again')" :type="visible ? 'text' : 'password'" autocomplete="new-password" :rules="[required, same]" />
  <ul>
    <li v-for="rule in rules" :key="rule.label" :class="{ met: rule.test(password) }">
      <AppIcon name="check" :size="18" />
      <span>{{ t(`password.${rule.label}`) }}</span>
    </li>
  </ul>
  <v-btn variant="text" color="primary" @click="visible = !visible">
    {{ t(visible ? 'password.hide' : 'password.show') }}
  </v-btn>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppIcon from './AppIcon.vue'
import TextField from './TextField.vue'
import { usePasswordRules } from './usePasswordRules'

const { t } = useI18n()
const { rules, strong } = usePasswordRules()
const password = defineModel<string>({ required: true })
/** The other password fields of the form are shown and hidden with these. */
const visible = defineModel<boolean>('visible', { default: false })
const again = ref('')

const required = (v: string) => !!v || t('required')
const same = (v: string) => v === password.value || t('password.different')

defineExpose({ clear: () => (password.value = again.value = '') })
</script>

<style scoped>
.v-btn {
  align-self: flex-start;
}

ul {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  color: var(--vb-quiet);
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
}

li svg {
  visibility: hidden;
}

.met {
  color: var(--vb-green);
}

.met svg {
  visibility: visible;
}
</style>
