<!-- What staff can do about a member whom they have decided about. -->
<template>
  <div>
    <StatusTag :kind="TAGS[profile.status]">
      {{ profile.status === 'active' ? t('member.visible') : t(`members.status.${profile.status}`) }}
    </StatusTag>
  </div>
  <div v-if="profile.mobile || whatsapp" class="pair">
    <v-btn v-if="profile.mobile" color="primary" :href="`tel:${profile.mobile}`">
      <AppIcon name="phone" :size="20" class="mr-2" />{{ t('member.call') }}
    </v-btn>
    <v-btn v-if="whatsapp" variant="outlined" color="primary" :href="`https://wa.me/${whatsapp}`" target="_blank" rel="noopener">
      WhatsApp
    </v-btn>
  </div>
  <div v-if="canHide || canShow || canMarry" class="quiet">
    <v-btn v-if="canHide" variant="text" color="primary" :loading="busy === 'suspended'" @click="setStatus('suspended')">
      {{ t('member.hide') }}
    </v-btn>
    <v-btn v-if="canShow" variant="text" color="primary" :loading="busy === 'active'" @click="setStatus('active')">
      {{ t('member.showAgain') }}
    </v-btn>
    <v-btn v-if="canMarry" variant="text" color="primary" @click="asking = true">{{ t('member.marry') }}</v-btn>
  </div>
  <p v-if="failed" role="alert">{{ t('member.failed') }}</p>
  <AskDialog
    v-model="asking"
    :title="t('member.marryTitle', { name })"
    :text="t('member.marryText')"
    :button="t('member.marry')"
    :busy="busy === 'matched'"
    :error="failed ? t('member.failed') : undefined"
    @confirm="setStatus('matched')"
  />
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { profilesApi } from '@/api/profiles'
import AppIcon from '@/design/AppIcon.vue'
import AskDialog from '@/design/AskDialog.vue'
import StatusTag from '@/design/StatusTag.vue'
import type { Profile } from '@/types'
import { TAGS } from './tags'

const props = defineProps<{ profile: Profile; name: string }>()
const { t } = useI18n()
const queries = useQueryClient()

const whatsapp = computed(() => (props.profile.whatsapp || props.profile.mobile)?.replace(/\D/g, ''))
const canHide = computed(() => props.profile.status === 'active')
const canShow = computed(() => ['suspended', 'draft', 'matched'].includes(props.profile.status))
const canMarry = computed(() => ['active', 'suspended', 'draft'].includes(props.profile.status))

type Target = 'active' | 'suspended' | 'matched'
const busy = ref<Target | null>(null)
const asking = ref(false)
const failed = ref(false)

async function setStatus(status: Target) {
  busy.value = status
  failed.value = false
  try {
    const saved = await profilesApi.setStatus(props.profile.id, status)
    queries.setQueryData(['profile', props.profile.id], saved)
    asking.value = false
  } catch {
    failed.value = true
  } finally {
    busy.value = null
  }
}
</script>

<style scoped>
.pair {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.pair .v-btn {
  flex: 1 1 130px;
}

.quiet {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

p {
  margin: 0;
  color: var(--vb-rose);
  font-size: 16px;
  font-weight: 600;
}
</style>
