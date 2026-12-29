<!--
  A page of a flow without the menu: a blue header, one column, and the next
  action at the foot. With `cover`, the header is the tall one with the logo.
  Search engines find only `listed` pages.
-->
<template>
  <v-app>
    <div class="flow">
      <header :class="{ cover }">
        <KolamPattern />
        <div class="column">
          <div class="row">
            <button v-if="back" type="button" class="back" :aria-label="t('back')" @click="emit('back')">
              <AppIcon name="back" :size="26" />
            </button>
            <h1 v-if="!cover" ref="heading" tabindex="-1">{{ title }}</h1>
            <button type="button" class="language" :lang="other.code" @click="setLanguage(other.code)">
              {{ other.name }}
            </button>
          </div>
          <div v-if="cover" class="logo">Varanbook</div>
          <p v-if="subtitle">{{ subtitle }}</p>
          <slot name="header" />
        </div>
      </header>
      <main>
        <div class="column">
          <h1 v-if="cover" ref="heading" class="title" tabindex="-1">{{ title }}</h1>
          <slot />
        </div>
      </main>
      <footer v-if="$slots.foot">
        <div class="column"><slot name="foot" /></div>
      </footer>
    </div>
  </v-app>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useHead } from '@unhead/vue'
import { useI18n } from 'vue-i18n'
import { languages, setLanguage } from '@/plugins/i18n'
import AppIcon from './AppIcon.vue'
import KolamPattern from './KolamPattern.vue'

const props = defineProps<{ title: string; subtitle?: string; back?: boolean; cover?: boolean; listed?: boolean }>()
const emit = defineEmits<{ back: [] }>()

const { t, locale } = useI18n()
const other = computed(() => languages.find((l) => l.code !== locale.value)!)
const heading = ref<HTMLElement>()

useHead(
  computed(() => ({
    title: `${props.title} · Varanbook`,
    meta: [{ name: 'robots', content: props.listed ? 'index, follow' : 'noindex, nofollow' }],
  })),
)

/** For flows that change the page's content in place. */
function toTop() {
  window.scrollTo(0, 0)
  heading.value?.focus({ preventScroll: true })
}

defineExpose({ toTop })
</script>

<style scoped>
.flow {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
  background: #ffffff;
}

.column {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 600px;
  box-sizing: border-box;
  margin: 0 auto;
  padding: 0 20px;
}

header {
  position: relative;
  overflow: hidden;
  padding: 26px 0 22px;
  background: var(--vb-blue);
  color: #ffffff;
}

.row {
  display: flex;
  align-items: flex-start;
  gap: 2px;
}

h1 {
  flex: 1;
  min-width: 0;
  margin: 0;
  font-size: 26px;
  line-height: 1.25;
  font-weight: 700;
  outline: none;
}

header p {
  margin: 4px 0 0;
  font-size: 16px;
  line-height: 1.4;
}

.back,
.language {
  flex: none;
  min-width: 44px;
  height: 44px;
  margin: -6px 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.back {
  display: flex;
  align-items: center;
  justify-content: center;
  margin-left: -12px;
}

.language {
  margin-left: auto;
  padding: 0 8px;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.back:focus-visible,
.language:focus-visible {
  outline-color: #ffffff;
  outline-offset: -2px;
}

.cover .column {
  min-height: 210px;
}

.logo {
  margin: auto;
  padding-bottom: 32px;
  font-size: 40px;
  line-height: 1.1;
  font-weight: 700;
}

main {
  flex: 1;
  padding: 22px 0 24px;
  font-size: 16px;
  line-height: 1.5;
}

main .column {
  gap: 16px;
}

.title {
  font-size: 24px;
  line-height: 1.3;
}

footer {
  position: sticky;
  z-index: 2;
  bottom: 0;
  padding: 14px 0 calc(14px + env(safe-area-inset-bottom));
  border-top: 1px solid var(--vb-line);
  background: #ffffff;
}

footer .column {
  gap: 8px;
}

/* Long Tamil labels wrap instead of being cut off. */
.flow :deep(.v-btn) {
  height: auto;
  min-height: 48px;
  padding-block: 8px;
  font-size: 17px;
  font-weight: 600;
}

.flow :deep(.v-btn__content) {
  white-space: normal;
}

main :slotted(p) {
  margin: 0;
}

main :slotted(ul) {
  margin: 0;
  padding-left: 22px;
}

main :slotted(.quiet) {
  color: var(--vb-quiet);
}
</style>
