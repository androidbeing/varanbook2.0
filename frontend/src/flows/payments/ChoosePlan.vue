<!-- W03 -->
<template>
  <PageHeader
    :title="t('plan.choose')"
    :subtitle="centre?.tenant_name ? t('plan.pricesBy', { centre: centre.tenant_name }) : undefined"
    :back="route.name === 'choose-plan' ? { title: t('plan.mine'), to: '/membership' } : undefined"
  />
  <form class="vb-page page" @submit.prevent="router.push(chosen === FREE ? '/home' : `/membership/pay/${chosen}`)">
    <RefusedNotice />
    <PageState v-if="!plans" :failed="isError" @retry="refetch" />
    <template v-else>
      <fieldset>
        <legend class="d-sr-only">{{ t('plan.choose') }}</legend>
        <label v-for="option in options" :key="option.id" :class="{ on: option.id === chosen }">
          <input v-model="chosen" type="radio" name="plan" :value="option.id" />
          <span class="top"><strong>{{ option.name }}</strong><strong class="price">{{ rupees(option.price) }}</strong></span>
          <span>{{ option.text }}</span>
          <span v-if="option.more" class="more">{{ option.more }}</span>
        </label>
      </fieldset>
      <v-btn type="submit" color="primary" size="large">{{ t('plan.continue', { plan: name }) }}</v-btn>
    </template>
  </form>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import PageHeader from '@/design/PageHeader.vue'
import PageState from '@/design/PageState.vue'
import { useCentre } from '@/flows/matches/useCentre'
import RefusedNotice from './RefusedNotice.vue'
import { rupees, usePlanWords } from './useMoney'
import { usePlans } from './usePlans'

const FREE = 'free'

const { t } = useI18n()
const words = usePlanWords()
const route = useRoute()
const router = useRouter()
const centre = useCentre()
const { data: plans, isError, refetch } = usePlans()

const options = computed(() => [
  ...(plans.value ?? []).map((plan) => ({
    id: plan.id,
    name: plan.name,
    price: plan.effective_price_inr,
    text: [words.months(plan.duration_months), words.interests(plan.max_interests)]
      .filter(Boolean)
      .join(' · '),
    more: plan.features?.join(' · '),
  })),
  { id: FREE, name: t('plan.free'), price: 0, text: t('plan.freeText'), more: undefined },
])

const picked = ref<string>()
const chosen = computed({ get: () => picked.value ?? options.value[0].id, set: (id) => (picked.value = id) })
const name = computed(() => options.value.find((option) => option.id === chosen.value)?.name)
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 20px;
  max-width: 620px;
}

fieldset {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

label {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 16px 18px;
  border: 1.5px solid #b9c6d8;
  border-radius: 16px;
  font-size: 16px;
  line-height: 1.45;
  cursor: pointer;
}

label.on {
  border-color: var(--vb-blue);
  background: var(--vb-pale);
  box-shadow: inset 0 0 0 1px var(--vb-blue);
}

/* The whole card shows the choice. The keyboard still reaches the button in it. */
input {
  position: absolute;
  opacity: 0;
}

label:focus-within:has(:focus-visible) {
  outline: 3px solid var(--vb-rose);
  outline-offset: 2px;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px 12px;
  font-size: 20px;
}

.top strong {
  font-weight: 700;
}

.top .price {
  font-size: 28px;
  line-height: 1.1;
}

.more {
  color: var(--vb-quiet);
}
</style>
