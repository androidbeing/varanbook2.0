<!-- Where two families stand, and what this one can do about it. -->
<template>
  <InfoPanel v-if="interest?.status === 'accepted'" :title="t('person.bothAccepted', { name })">
    <p>{{ t('person.mayTalk') }}</p>
    <ContactButtons :profile="profile" />
  </InfoPanel>
  <InfoPanel v-else-if="waitsForMe" late :title="t('person.wantsToTalk', { name })">
    <p>{{ words.interest(interest) }}</p>
    <blockquote v-if="interest!.note">{{ interest!.note }}</blockquote>
    <AnswerButtons :interest-id="interest!.id" />
  </InfoPanel>
  <InfoPanel v-else-if="interest?.sent">
    <p>
      <strong>{{ words.interest(interest) }}</strong>
      <template v-if="interest.status === 'shortlisted'"><br />{{ t('person.waiting') }}</template>
    </p>
  </InfoPanel>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import InfoPanel from '@/design/InfoPanel.vue'
import type { MatchInterest, Profile } from '@/types'
import AnswerButtons from './AnswerButtons.vue'
import ContactButtons from './ContactButtons.vue'
import { useWords } from './useWords'

const props = defineProps<{ profile: Profile; name: string; interest: MatchInterest | null }>()
const { t } = useI18n()
const words = useWords()

const waitsForMe = computed(() => props.interest?.status === 'shortlisted' && !props.interest.sent)
</script>

<style scoped>
blockquote {
  margin: 0;
  padding: 12px 14px;
  border-radius: 12px;
  background: #ffffff;
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
