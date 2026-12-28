<!-- C08: how far the families are, from the first interest to the marriage. -->
<template>
  <PageHeader :title="t('nav.interests')" :subtitle="t('pairs.text')" />
  <div class="vb-page">
    <div class="places">
      <PairColumn v-for="place in PLACES" :key="place" :place="place" @open="open" />
    </div>
  </div>
  <PairDialog v-if="chosen" v-model="asking" :pair="chosen" :is-old="isOld" />
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Pair, PairPlace } from '@/api/pairs'
import PageHeader from '@/design/PageHeader.vue'
import PairColumn from './PairColumn.vue'
import PairDialog from './PairDialog.vue'

const PLACES: PairPlace[] = ['waiting', 'accepted', 'meeting', 'fixed']

const { t } = useI18n()
const chosen = ref<Pair>()
const isOld = ref(false)
const asking = ref(false)

function open(pair: Pair, fromOldServer: boolean) {
  chosen.value = pair
  isOld.value = fromOldServer
  asking.value = true
}
</script>

<style scoped>
.places {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr));
  gap: 28px 20px;
  align-items: start;
}
</style>
