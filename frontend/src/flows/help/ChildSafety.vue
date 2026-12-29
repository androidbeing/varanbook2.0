<!-- Google Play asks apps on which people meet to publish these rules. -->
<template>
  <FlowPage :title="t('childSafety.title')" listed>
    <p>{{ t('childSafety.adults') }}</p>
    <p>{{ t('childSafety.forbidden') }}</p>
    <h2>{{ t('childSafety.check') }}</h2>
    <ul>
      <li>{{ t('childSafety.birthDate') }}</li>
      <li>{{ t('childSafety.approval') }}</li>
    </ul>
    <h2>{{ t('childSafety.report') }}</h2>
    <p>{{ t('childSafety.reportText') }}</p>
    <v-btn color="primary" size="large" :href="mail">{{ t('childSafety.write') }}</v-btn>
    <p class="quiet">{{ SUPPORT }}</p>
    <h2>{{ t('childSafety.act') }}</h2>
    <p>{{ t('childSafety.actText') }}</p>
    <p>{{ t('childSafety.danger') }}</p>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import FlowPage from '@/design/FlowPage.vue'
import { SUPPORT, writeTo } from './support'

const { t } = useI18n()
const mail = computed(() => writeTo(t('childSafety.subject')))
</script>
