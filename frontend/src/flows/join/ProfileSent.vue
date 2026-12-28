<!-- M11: the steps are finished, and the centre looks at the profile. -->
<template>
  <FlowPage :title="t('sent.title')">
    <div class="tick"><AppIcon name="check" :size="44" /></div>
    <p>{{ t('sent.text', { centre: centre?.tenant_name ?? t('sent.yourCentre') }) }}</p>
    <InfoPanel :title="t('sent.wait')">
      <p>{{ t('sent.waitText') }}</p>
      <v-btn color="primary" size="large" to="/my-profile">{{ t('sent.improve') }}</v-btn>
    </InfoPanel>
    <template #foot>
      <v-btn v-if="centre?.contact_number" variant="outlined" color="primary" size="large" :href="`tel:${centre.contact_number}`">
        {{ t('sent.contact') }}
      </v-btn>
      <v-btn variant="text" color="primary" to="/dashboard">{{ t('sent.home') }}</v-btn>
    </template>
  </FlowPage>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { membershipApi } from '@/api/membership_plans'
import AppIcon from '@/design/AppIcon.vue'
import FlowPage from '@/design/FlowPage.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import type { TenantPaymentInfo } from '@/types'

const { t } = useI18n()
const centre = ref<TenantPaymentInfo>()

membershipApi.getPaymentInfo().then(
  (info) => (centre.value = info),
  () => {}, // The text does without the name.
)
</script>

<style scoped>
.tick {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 88px;
  height: 88px;
  border-radius: 44px;
  background: #e2f3e8;
  color: var(--vb-green);
}
</style>
