<!-- The coloured header of a redesigned page: blue for members, deep blue for staff and admin. -->
<template>
  <header :class="['page-header', { staff: auth.isAdmin }]">
    <KolamPattern />
    <div class="row">
      <div class="words">
        <h1>{{ title }}</h1>
        <p v-if="subtitle">{{ subtitle }}</p>
      </div>
      <slot />
    </div>
  </header>
</template>

<script lang="ts" setup>
import { useAuthStore } from '@/stores/auth'
import KolamPattern from './KolamPattern.vue'

defineProps<{ title: string; subtitle?: string }>()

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
