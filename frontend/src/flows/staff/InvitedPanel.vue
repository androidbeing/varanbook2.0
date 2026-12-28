<!-- The invitation is ready. Whoever invites sends the link. -->
<template>
  <InfoPanel :title="t('staff.ready', { name: invited.name })">
    <template v-if="invited.token">
      <p>{{ t(invited.email ? 'staff.sentToo' : 'staff.sendIt', { email: invited.email }) }}</p>
      <p>{{ t('staff.private') }}</p>
    </template>
    <template v-else>
      <p>{{ t('add.emailed', { email: invited.email }) }}</p>
      <p>{{ t('add.password', { password: invited.password }) }}</p>
    </template>
    <div v-if="invited.token" class="buttons">
      <v-btn v-if="invited.phone" color="primary" :href="whatsapp" target="_blank" rel="noopener">{{ t('add.whatsapp') }}</v-btn>
      <v-btn :variant="invited.phone ? 'outlined' : 'flat'" color="primary" @click="copy">{{ t(copied ? 'plan.copied' : 'settings.copy') }}</v-btn>
    </div>
    <!-- Some browsers do not let a page copy. -->
    <input v-if="refused" :value="link" readonly :aria-label="t('staff.link')" @focus="($event.target as HTMLInputElement).select()" />
  </InfoPanel>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Invited } from '@/api/staff'
import InfoPanel from '@/design/InfoPanel.vue'

const props = defineProps<{ invited: Invited; centre: string }>()
const { t } = useI18n()

const link = computed(() => `${location.origin}/invitation?token=${props.invited.token}`)
const whatsapp = computed(() => {
  const message = t('staff.message', { name: props.invited.name, centre: props.centre, link: link.value })
  return `https://wa.me/${props.invited.phone?.replace(/\D/g, '')}?text=${encodeURIComponent(message)}`
})

const copied = ref(false)
const refused = ref(false)
async function copy() {
  copied.value = await navigator.clipboard.writeText(link.value).then(
    () => true,
    () => false,
  )
  refused.value = !copied.value
}
</script>

<style scoped>
.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

input {
  min-height: 48px;
  min-width: 0;
  padding: 0 14px;
  border: 1.5px solid #8c9bb1;
  border-radius: 12px;
  background: #ffffff;
  color: var(--vb-text);
  font: inherit;
}
</style>
