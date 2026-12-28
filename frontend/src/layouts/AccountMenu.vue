<!-- Language, password and sign out, for every role. -->
<template>
  <v-menu location="bottom end">
    <template #activator="{ props }">
      <button v-bind="props" type="button" class="account">
        <span class="hidden">{{ t('account.menu') }}</span>
        <span class="initials" aria-hidden="true">{{ initials }}</span>
        <span class="name">{{ auth.user?.full_name }}</span>
      </button>
    </template>
    <v-list min-width="240">
      <v-list-item
        v-if="auth.user?.role === 'member'"
        :title="t('account.plan')"
        :to="{ name: 'membership' }"
      />
      <v-list-item :title="t('account.changePassword')" :to="{ name: 'change-password' }" />
      <v-divider class="my-2" />
      <v-list-subheader>{{ t('account.language') }}</v-list-subheader>
      <v-list-item
        v-for="language in languages"
        :key="language.code"
        :title="language.name"
        :lang="language.code"
        :active="language.code === locale"
        color="primary"
        @click="setLanguage(language.code)"
      />
      <v-divider class="my-2" />
      <v-list-item :title="t('account.signOut')" @click="signOut" />
    </v-list>
  </v-menu>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useQueryClient } from '@tanstack/vue-query'
import { languages, setLanguage } from '@/plugins/i18n'
import { useAuthStore } from '@/stores/auth'
import { useMembershipStore } from '@/stores/membership_plan'
import { useShortlistStore } from '@/stores/shortlist'

const { t, locale } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const shortlist = useShortlistStore()
const membership = useMembershipStore()
const queries = useQueryClient()

const initials = computed(() =>
  (auth.user?.full_name ?? '')
    .split(' ')
    .map((word) => word[0])
    .join('')
    .toUpperCase()
    .slice(0, 2),
)

async function signOut() {
  await auth.logout()
  // Nothing of this person may stay for the next one who signs in here.
  shortlist.reset()
  membership.reset()
  queries.clear()
  router.push({ name: 'login' })
}
</script>

<style scoped>
.account {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 48px;
  padding: 4px 8px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--vb-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.initials {
  flex: none;
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--vb-deep);
  color: #ffffff;
  font-size: 14px;
  font-weight: 600;
}

.name {
  min-width: 0;
  font-size: 16px;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

/* Only for screen readers. */
.hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

@media (max-width: 840px) {
  .name {
    display: none;
  }
}
</style>
