<!-- For the centre's wall, on one page and in both languages. Only printing shows it. -->
<template>
  <Teleport to="body">
    <div class="vb-poster">
      <strong lang="en">{{ centre }}</strong>
      <p v-for="{ code } in languages" :key="code" :lang="code">{{ t('settings.posterLine', {}, { locale: code }) }}</p>
      <QrCode :text="link" :label="link" />
      <span>{{ link }}</span>
    </div>
  </Teleport>
</template>

<script lang="ts" setup>
import { useI18n } from 'vue-i18n'
import { languages } from '@/plugins/i18n'
import QrCode from './QrCode.vue'

defineProps<{ link: string; centre: string }>()
const { t } = useI18n()
</script>

<!-- Not scoped: the rest of the page stands outside of it. -->
<style>
.vb-poster {
  display: none;
}

@media print {
  body:has(.vb-poster) > *:not(.vb-poster) {
    display: none !important;
  }

  .vb-poster {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 7mm;
    padding: 10mm;
    color: #0b3d7a;
    font-family: var(--vb-font);
    font-size: 20pt;
    line-height: 1.4;
    text-align: center;
  }

  .vb-poster strong {
    font-size: 36pt;
    line-height: 1.2;
  }

  .vb-poster p {
    margin: 0;
  }

  .vb-poster svg {
    width: 120mm;
  }

  .vb-poster span {
    color: #14233a;
    font-size: 15pt;
    overflow-wrap: anywhere;
  }
}
</style>
