<!-- Call or write to a family that accepted. -->
<template>
  <div v-if="profile.mobile" class="vb-pair">
    <v-btn color="primary" :href="`tel:${profile.mobile}`">
      <AppIcon name="phone" :size="20" class="mr-2" />{{ t('person.callOn', { phone: profile.mobile }) }}
    </v-btn>
    <v-btn variant="outlined" color="primary" :href="`https://wa.me/${whatsapp}`" target="_blank" rel="noopener">WhatsApp</v-btn>
  </div>
  <p v-else>{{ t('person.noPhone') }}</p>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import AppIcon from '@/design/AppIcon.vue'
import type { Profile } from '@/types'

const props = defineProps<{ profile: Profile }>()
const { t } = useI18n()
const whatsapp = computed(() => (props.profile.whatsapp || props.profile.mobile)?.replace(/\D/g, ''))
</script>
