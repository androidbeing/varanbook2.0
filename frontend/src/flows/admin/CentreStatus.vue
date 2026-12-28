<template>
  <StatusTag :kind="KINDS[state]">{{ t(`centres.state.${state}`) }}</StatusTag>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import StatusTag from '@/design/StatusTag.vue'
import type { Tenant } from '@/types'
import { stateOf } from './useCentres'

const KINDS = { active: 'good', setup: 'blue', off: 'plain' } as const

const props = defineProps<{ centre: Tenant }>()
const { t } = useI18n()
const state = computed(() => stateOf(props.centre))
</script>
