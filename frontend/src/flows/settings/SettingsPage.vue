<!-- C12. A phone shows either the list or one part. -->
<template>
  <PageHeader
    :title="isNarrow && part ? t(`settings.${part}`) : t('nav.settings')"
    :back="isNarrow && part ? { title: t('nav.settings'), to: '/settings' } : undefined"
  />
  <div :class="['vb-page', { both: !isNarrow }]">
    <nav v-if="!isNarrow || !part" :aria-label="t('nav.settings')">
      <router-link
        v-for="name in PARTS"
        :key="name"
        :to="`/settings/${name}`"
        :aria-current="shown === name && !isNarrow ? 'page' : undefined"
      >
        <span>{{ t(`settings.${name}`) }}</span>
        <AppIcon v-if="isNarrow" name="next" :size="20" />
      </router-link>
    </nav>
    <section v-if="!isNarrow || part" :aria-label="t(`settings.${shown}`)">
      <h2 v-if="!isNarrow">{{ t(`settings.${shown}`) }}</h2>
      <component :is="pages[shown]" :key="shown" />
    </section>
  </div>
</template>

<script lang="ts" setup>
import { computed, type Component } from 'vue'
import { useDisplay } from 'vuetify'
import { useI18n } from 'vue-i18n'
import AppIcon from '@/design/AppIcon.vue'
import PageHeader from '@/design/PageHeader.vue'
import CentreDetails from './CentreDetails.vue'
import CommunityList from './CommunityList.vue'
import JoinLink from './JoinLink.vue'
import MyAccount from './MyAccount.vue'
import PaymentDetails from './PaymentDetails.vue'
import StaffSettings from './StaffSettings.vue'

const PARTS = ['centre', 'payment', 'join', 'communities', 'staff', 'account'] as const
type Part = (typeof PARTS)[number]
const pages: Record<Part, Component> = {
  centre: CentreDetails,
  payment: PaymentDetails,
  join: JoinLink,
  communities: CommunityList,
  staff: StaffSettings,
  account: MyAccount,
}

const props = defineProps<{ part?: string }>()
const { t } = useI18n()
const { width } = useDisplay()
const isNarrow = computed(() => width.value < 720)
const part = computed(() => PARTS.find((name) => name === props.part))
const shown = computed(() => part.value ?? PARTS[0])
</script>

<style scoped>
.both {
  display: grid;
  grid-template-columns: 230px minmax(0, 640px);
  gap: 32px;
  align-items: start;
}

nav {
  display: flex;
  flex-direction: column;
}

nav a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 50px;
  padding: 8px 14px;
  border-radius: 10px;
  color: var(--vb-text);
  font-size: 17px;
  line-height: 1.35;
  font-weight: 500;
  text-decoration: none;
}

nav a[aria-current] {
  background: var(--vb-pale);
  color: var(--vb-blue);
  font-weight: 600;
}

nav svg {
  flex: none;
  color: var(--vb-quiet);
}

section {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
}

@media (max-width: 719px) {
  nav a {
    min-height: 60px;
    padding: 8px 0;
    border-bottom: 1px solid var(--vb-line);
    border-radius: 0;
  }
}
</style>
