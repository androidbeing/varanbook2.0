<!-- Loads what the five steps need. With an id, staff fill them in for a member. -->
<template>
  <StepsEditor v-if="loaded" :step="step" :profile="loaded.profile" :wishes="loaded.wishes" :staff="!!id" />
  <FlowPage v-else :title="t(`steps.title${step}`)">
    <InfoPanel v-if="failed" late role="alert">
      <p>{{ t('steps.notLoaded') }}</p>
      <v-btn variant="outlined" color="primary" @click="load">{{ t('tryAgain') }}</v-btn>
    </InfoPanel>
    <v-progress-circular v-else indeterminate color="primary" :aria-label="t('loading')" />
  </FlowPage>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { preferencesApi, profilesApi } from '@/api/profiles'
import FlowPage from '@/design/FlowPage.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import type { PartnerPreference, Profile } from '@/types'
import StepsEditor from './StepsEditor.vue'

const props = defineProps<{ step: number; id?: string }>()

const { t } = useI18n()
const loaded = ref<{ profile: Profile; wishes: PartnerPreference | null }>()
const failed = ref(false)

const mine = () =>
  profilesApi.mine().catch((error) => {
    if (error?.response?.status !== 404) throw error
    return profilesApi.create({})
  })

async function load() {
  failed.value = false
  try {
    const profile = props.id ? await profilesApi.get(props.id) : await mine()
    loaded.value = { profile, wishes: await preferencesApi.get(profile.id) }
  } catch {
    failed.value = true
  }
}
load()
</script>
