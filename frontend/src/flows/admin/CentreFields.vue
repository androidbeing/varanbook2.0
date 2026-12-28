<!-- What Varanbook knows about a centre. The address of its page never changes later. -->
<template>
  <TextField v-model="values.name" :label="t('settings.name')" :placeholder="t('centres.nameExample')" maxlength="200" autocomplete="off" :error-messages="say('name', t('required'))" />
  <TextField
    v-if="isNew"
    v-model="values.slug"
    :label="t('centres.link')"
    :prefix="`${host}/join/`"
    maxlength="100"
    autocomplete="off"
    autocapitalize="none"
    spellcheck="false"
    :error-messages="taken ? t('centres.linkTaken') : say('slug', t('centres.linkWrong'))"
    @update:model-value="typed = true"
  />
  <TextField v-model="values.contact_person" :label="t('centres.person')" maxlength="200" autocomplete="off" :error-messages="say('contact_person', t('required'))" />
  <TextField v-model="values.contact_number" :label="t('phone')" type="tel" autocomplete="off" :error-messages="say('contact_number', t('phoneWrong'))" />
  <TextField v-model="values.contact_email" :label="t('centres.email')" type="email" autocomplete="off" :error-messages="say('contact_email', t('emailWrong'))" />
  <TextArea v-if="knowsAddress" v-model="values.address" :label="t('centres.address')" :maxlength="500" />
  <div class="pin"><TextField v-model="values.pin" :label="t('centres.pin')" inputmode="numeric" maxlength="6" autocomplete="off" :error-messages="say('pin', t('centres.pinWrong'))" /></div>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import TextArea from '@/design/TextArea.vue'
import TextField from '@/design/TextField.vue'
import { slugFrom, wrongFields, type CentreValues } from './centreForm'

const props = defineProps<{
  tried: boolean
  isNew?: boolean
  /** Another centre has this link. */
  taken?: boolean
  knowsAddress?: boolean
}>()
const values = defineModel<CentreValues>({ required: true })
const { t } = useI18n()
const host = location.host

const wrong = computed(() => wrongFields(values.value))
const say = (name: keyof CentreValues, text: string) =>
  props.tried && wrong.value.has(name) ? text : undefined

// The link follows the name until someone changes it.
const typed = ref(props.isNew ? values.value.slug !== slugFrom(values.value.name) : true)
watch(
  () => values.value.name,
  (name) => {
    if (!typed.value) values.value.slug = slugFrom(name)
  },
)
</script>

<style scoped>
.pin {
  max-width: 200px;
}

:deep(.v-text-field__prefix) {
  padding-inline-end: 0;
  color: var(--vb-quiet);
  font-size: 17px;
  opacity: 1;
}
</style>
