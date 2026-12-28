<!-- Opens WhatsApp or a call with the member's centre, if it gave a number. -->
<template>
  <v-btn
    v-if="link"
    :variant="variant ?? 'outlined'"
    color="primary"
    :href="link"
    :target="link.startsWith('https') ? '_blank' : undefined"
    rel="noopener"
  >
    {{ label ?? t('plan.contact') }}
  </v-btn>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { linkToCentre, useCentre } from '@/flows/matches/useCentre'

const props = defineProps<{ message?: string; label?: string; variant?: 'flat' | 'outlined' | 'text' }>()
const { t } = useI18n()
const centre = useCentre()
const link = computed(() => linkToCentre(centre.value, props.message ?? ''))
</script>
