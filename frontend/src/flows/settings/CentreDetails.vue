<template>
  <PageState v-if="!info.data.value || !link.data.value" :failed="info.isError.value || link.isError.value" @retry="retry" />
  <template v-else>
    <FactList :facts="facts" />
    <p>{{ t('settings.askVaranbook') }}</p>
    <h3>{{ t('settings.logo') }}</h3>
    <PictureField :name="t('settings.logo')" :text="t('settings.logoText')" purpose="tenant_logo" :file="logo" @saved="refresh" />
  </template>
</template>

<script lang="ts" setup>
import { computed } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { joinLinkApi } from '@/api/joinLink'
import { membershipApi } from '@/api/membership_plans'
import { publicApi } from '@/api/public'
import FactList from '@/design/FactList.vue'
import PageState from '@/design/PageState.vue'
import PictureField from './PictureField.vue'

const { t } = useI18n()
const queries = useQueryClient()
const info = useQuery({ queryKey: ['payment-info'], queryFn: membershipApi.getPaymentInfo })
const link = useQuery({ queryKey: ['join-link'], queryFn: joinLinkApi.get })
const retry = () => Promise.all([info.refetch(), link.refetch()])

const slug = computed(() => link.data.value?.join_url_slug)
// Only the page that families see tells the logo. Without it, a new one can still be added.
const { data: seen } = useQuery({
  queryKey: ['centre', slug],
  queryFn: () => publicApi.getTenant(slug.value!),
  enabled: computed(() => !!slug.value),
  staleTime: 0,
})
const logo = computed(() => seen.value?.logo_key)
const facts = computed(() => [
  { name: t('settings.name'), value: info.data.value?.tenant_name },
  { name: t('settings.phone'), value: info.data.value?.contact_number },
])
const refresh = () => queries.invalidateQueries({ queryKey: ['today'] })
</script>

<style scoped>
p {
  margin: 0;
  color: var(--vb-quiet);
  font-size: 16px;
}

h3 {
  margin: 8px 0 0;
  font-size: 18px;
}
</style>
