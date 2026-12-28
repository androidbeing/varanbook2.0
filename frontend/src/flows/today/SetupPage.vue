<!-- C01: getting a new centre ready. Opened alone, it loads the steps itself. -->
<template>
  <PageHeader
    :title="t('setup.title')"
    :subtitle="t('setup.text')"
    :back="setup ? undefined : { title: t('setup.back'), to: '/today' }"
  />
  <div class="vb-page page">
    <PageState v-if="!known" :failed="isError || data === null" @retry="refetch" />
    <template v-else>
      <ol>
        <li v-for="(step, i) in STEPS" :key="step.name">
          <router-link :to="step.to">
            <span :class="['number', { done: known[step.name] }]" aria-hidden="true">
              <AppIcon v-if="known[step.name]" name="check" :size="22" /><template v-else>{{ i + 1 }}</template>
            </span>
            <span class="words">
              <strong>{{ t(`setup.${step.name}`) }}</strong>
              <span>{{ known[step.name] ? t('setup.done') : t(`setup.${step.name}Text`) }}</span>
            </span>
            <AppIcon name="next" :size="20" />
          </router-link>
        </li>
      </ol>
      <InfoPanel :title="t('setup.list')">
        <p>{{ t('setup.listText') }}</p>
        <div><v-btn variant="outlined" color="primary" to="/members/import">{{ t('setup.import') }}</v-btn></div>
      </InfoPanel>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import AppIcon from '@/design/AppIcon.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import type { SetupStep, Today } from '@/types'

const props = defineProps<{ setup?: Today['setup'] }>()
const { t } = useI18n()

const STEPS: { name: SetupStep; to: string }[] = [
  { name: 'logo', to: '/settings/centre' },
  { name: 'payment', to: '/settings/payment' },
  { name: 'communities', to: '/settings/communities' },
  { name: 'prices', to: '/payments/prices' },
  { name: 'joining', to: '/settings/join' },
]

const { data, isError, refetch } = useQuery({
  queryKey: ['today'],
  queryFn: () => centreApi.today(),
  enabled: !props.setup,
  staleTime: 0,
})
const known = computed(() => props.setup ?? data.value?.setup)
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 20px;
  max-width: 700px;
}

ol {
  margin: 0;
  padding: 0;
  list-style: none;
}

li a {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 14px 0;
  border-bottom: 1px solid var(--vb-line);
  color: var(--vb-text);
  text-decoration: none;
}

li a > svg {
  flex: none;
  color: var(--vb-quiet);
}

.number {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 20px;
  background: var(--vb-pale);
  color: var(--vb-deep);
  font-size: 19px;
  font-weight: 700;
}

.number.done {
  background: var(--vb-green);
  color: #ffffff;
}

.words {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  color: var(--vb-quiet);
  font-size: 16px;
  line-height: 1.45;
}

.words strong {
  color: var(--vb-text);
  font-size: 18px;
  font-weight: 600;
}
</style>
