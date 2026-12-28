<!-- Google Play links to this page, for people who no longer have the app. -->
<template>
  <FlowPage :title="t('deleteAccount.title')" listed>
    <h2>{{ t('deleteAccount.inApp') }}</h2>
    <p>{{ t('deleteAccount.inAppText') }}</p>
    <h2>{{ t('deleteAccount.byMail') }}</h2>
    <p>{{ t('deleteAccount.byMailText') }}</p>
    <v-btn color="primary" size="large" :href="mail">{{ t('deleteAccount.write') }}</v-btn>
    <p class="quiet">{{ SUPPORT }}</p>
    <h2>{{ t('deleteAccount.after') }}</h2>
    <ul>
      <li>{{ t('deleteAccount.hidden') }}</li>
      <li>{{ t('deleteAccount.erased') }}</li>
      <li>{{ t('deleteAccount.kept') }}</li>
    </ul>
    <router-link to="/privacy-policy">{{ t('join.privacy') }}</router-link>
  </FlowPage>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import FlowPage from '@/design/FlowPage.vue'
import { SUPPORT, writeTo } from './support'

const { t } = useI18n()
const mail = computed(() => writeTo(t('deleteAccount.subject'), t('deleteAccount.body')))
</script>
