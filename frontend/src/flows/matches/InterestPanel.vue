<!-- Where two families stand, and what this one can do about it. -->
<template>
  <InfoPanel v-if="interest?.status === 'accepted'" :title="t('person.bothAccepted', { name })">
    <p>{{ t('person.mayTalk') }}</p>
    <div v-if="profile.mobile" class="pair">
      <v-btn color="primary" :href="`tel:${profile.mobile}`">
        <AppIcon name="phone" :size="20" class="mr-2" />{{ t('person.callOn', { phone: profile.mobile }) }}
      </v-btn>
      <v-btn variant="outlined" color="primary" :href="`https://wa.me/${whatsapp}`" target="_blank" rel="noopener">WhatsApp</v-btn>
    </div>
    <p v-else>{{ t('person.noPhone') }}</p>
  </InfoPanel>
  <InfoPanel v-else-if="waitsForMe" late :title="t('person.wantsToTalk', { name })">
    <p>{{ words.interest(interest) }}</p>
    <blockquote v-if="interest!.note">{{ interest!.note }}</blockquote>
    <p v-if="failed" role="alert">{{ t('member.failed') }}</p>
    <div class="pair">
      <v-btn variant="outlined" color="primary" :disabled="!!busy" @click="answer('rejected')">{{ t('person.decline') }}</v-btn>
      <v-btn color="primary" :loading="busy === 'accepted'" :disabled="!!busy" @click="answer('accepted')">{{ t('person.accept') }}</v-btn>
    </div>
  </InfoPanel>
  <InfoPanel v-else-if="interest?.sent">
    <p>
      <strong>{{ words.interest(interest) }}</strong>
      <template v-if="interest.status === 'shortlisted'"><br />{{ t('person.waiting') }}</template>
    </p>
  </InfoPanel>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { shortlistApi } from '@/api/shortlist'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import type { MatchInterest, Profile } from '@/types'
import { useWords } from './useWords'

const props = defineProps<{ profile: Profile; name: string; interest: MatchInterest | null }>()
const emit = defineEmits<{ answered: [] }>()
const { t } = useI18n()
const words = useWords()

const waitsForMe = computed(() => props.interest?.status === 'shortlisted' && !props.interest.sent)
const whatsapp = computed(() => (props.profile.whatsapp || props.profile.mobile)?.replace(/\D/g, ''))
const busy = ref<'accepted' | 'rejected' | null>(null)
const failed = ref(false)

async function answer(status: 'accepted' | 'rejected') {
  busy.value = status
  failed.value = false
  try {
    await shortlistApi.respond(props.interest!.id, status)
    emit('answered')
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

blockquote {
  margin: 0;
  padding: 12px 14px;
  border-radius: 12px;
  background: #ffffff;
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
