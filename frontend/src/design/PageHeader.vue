<!-- The coloured header of a redesigned page: blue for members, deep blue for staff and admin. -->
<template>
  <header :class="['page-header', { staff: auth.isAdmin }]">
    <KolamPattern />
    <router-link v-if="back" class="back" :to="back.to">
      <AppIcon name="back" :size="20" />{{ back.title }}
    </router-link>
    <div class="row">
      <div class="words">
        <h1>{{ title }}</h1>
        <p v-if="subtitle">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.default" class="actions"><slot /></div>
    </div>
    <div v-if="$slots.below" class="below"><slot name="below" /></div>
  </header>
</template>

<script lang="ts" setup>
import { useAuthStore } from '@/stores/auth'
import type { RouteLocationRaw } from 'vue-router'
import AppIcon from './AppIcon.vue'
import KolamPattern from './KolamPattern.vue'

defineProps<{ title: string; subtitle?: string; back?: { title: string; to: RouteLocationRaw } }>()

const auth = useAuthStore()
</script>

<style scoped>
.page-header {
  position: relative;
  overflow: hidden;
  padding: 30px 36px 28px;
  background: var(--vb-blue);
  color: #ffffff;
}

.staff {
  background: var(--vb-deep);
}

.row {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
}

.back {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  margin: -12px 0 2px;
  color: inherit;
  font-size: 16px;
  font-weight: 600;
  text-decoration: none;
}

.back:focus-visible,
.actions :deep(.v-btn:focus-visible) {
  outline-color: #ffffff;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

/* White buttons on the coloured header. */
.actions :deep(.v-btn) {
  background: #ffffff;
  color: var(--vb-deep);
  font-size: 16px;
  font-weight: 600;
}

.below {
  position: relative;
  margin-top: 24px;
}

.words {
  flex: 1 1 240px;
  min-width: 0;
}

h1 {
  margin: 0;
  font-size: 34px;
  line-height: 1.2;
  font-weight: 700;
}

p {
  margin: 4px 0 0;
  font-size: 17px;
  line-height: 1.4;
}

@media (max-width: 840px) {
  .page-header {
    padding: 24px 16px 22px;
  }

  h1 {
    font-size: 28px;
  }
}
</style>
