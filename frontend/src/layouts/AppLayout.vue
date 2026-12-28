<!--
  The frame around every page after sign in.

  Above 840 px the menu is on the left. Below that, members get a bottom menu
  like the phone app, and staff and admin get a row that scrolls sideways.
-->
<template>
  <v-app>
    <a class="skip" href="#page">{{ t('nav.skip') }}</a>
    <div :class="['frame', { member: role === 'member' }]">
      <div class="side">
        <div class="top">
          <router-link class="brand" to="/dashboard">
            {{ role === 'super_admin' ? t('admin') : 'Varanbook' }}
          </router-link>
          <AccountMenu v-if="narrow" />
        </div>
        <nav ref="menu" :aria-label="t('nav.label')">
          <router-link
            v-for="item in items"
            :key="item.to"
            :to="item.to"
            :class="{ on: isOpen(item) }"
            :aria-current="isOpen(item) ? 'page' : undefined"
          >
            <AppIcon :name="item.icon" />
            <span>{{ t(`nav.${item.label}`) }}</span>
          </router-link>
        </nav>
        <AccountMenu v-if="!narrow" />
      </div>
      <main id="page" tabindex="-1">
        <router-view v-if="route.meta.redesigned" />
        <v-container v-else fluid class="pa-4 pa-md-6">
          <router-view />
        </v-container>
      </main>
    </div>
  </v-app>
</template>

<script lang="ts" setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useDisplay } from 'vuetify'
import AppIcon from '@/design/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import AccountMenu from './AccountMenu.vue'
import { menus, type MenuItem } from './menu'

const { t, locale } = useI18n()
const route = useRoute()
const auth = useAuthStore()
const { width } = useDisplay()

const menu = ref<HTMLElement>()
const narrow = computed(() => width.value <= 840)
// Unknown until the account has loaded, and then nothing is shown rather than
// another role's menu.
const role = computed(() => auth.user?.role)
const items = computed(() => (role.value ? menus[role.value] : []))

// The longest address that fits, so that /admin/tenants/new opens "Centres".
const open = computed(() =>
  items.value
    .filter((item) => route.path === item.to || route.path.startsWith(`${item.to}/`))
    .sort((a, b) => b.to.length - a.to.length)[0],
)
const isOpen = (item: MenuItem) => item === open.value

// Keeps the open page in view when the menu scrolls sideways.
watch(
  [open, narrow, locale],
  async () => {
    await nextTick()
    const row = menu.value
    const link = row?.querySelector<HTMLElement>('.on')
    if (row && link) {
      row.scrollLeft = link.offsetLeft - (row.clientWidth - link.offsetWidth) / 2
    }
  },
  { immediate: true },
)
</script>

<style scoped>
.skip {
  position: absolute;
  z-index: 10;
  left: 12px;
  top: -80px;
  padding: 12px 18px;
  border-radius: 10px;
  background: #ffffff;
  color: var(--vb-blue);
  font-weight: 600;
}

.skip:focus {
  top: 12px;
}

.frame {
  display: flex;
  min-height: 100vh;
}

.side {
  position: sticky;
  top: 0;
  flex: none;
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 236px;
  height: 100vh;
  overflow-y: auto;
  box-sizing: border-box;
  padding: 24px 14px 14px;
  border-right: 1px solid var(--vb-line);
  background: #ffffff;
}

.brand {
  display: block;
  padding: 0 12px 14px;
  color: var(--vb-deep);
  font-size: 19px;
  line-height: 1.3;
  font-weight: 700;
  text-decoration: none;
}

nav {
  position: relative;
  flex: 1 0 auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

nav a {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 48px;
  box-sizing: border-box;
  padding: 8px 12px;
  border-radius: 10px;
  color: var(--vb-text);
  font-size: 17px;
  line-height: 1.3;
  font-weight: 500;
  text-decoration: none;
}

nav a.on {
  background: var(--vb-pale);
  color: var(--vb-blue);
  font-weight: 600;
}

main {
  flex: 1;
  min-width: 0;
  outline: none;
}

@media (max-width: 840px) {
  .frame {
    flex-direction: column;
  }

  .side {
    position: static;
    width: 100%;
    height: auto;
    overflow: visible;
    padding: 8px 12px;
    border-right: 0;
  }

  .top {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .brand {
    padding: 0 4px;
  }

  nav {
    flex-direction: row;
    overflow-x: auto;
  }

  nav a {
    flex: none;
  }

  .member main {
    padding-bottom: calc(76px + env(safe-area-inset-bottom));
  }

  .member nav {
    position: fixed;
    z-index: 5;
    inset: auto 0 0;
    padding: 6px 8px calc(6px + env(safe-area-inset-bottom));
    border-top: 1px solid var(--vb-line);
    background: #ffffff;
  }

  .member nav a {
    flex: 1;
    flex-direction: column;
    justify-content: center;
    gap: 3px;
    min-width: 0;
    min-height: 56px;
    padding: 4px 0;
    background: transparent;
    color: var(--vb-quiet);
    font-size: 13px;
  }

  .member nav a.on {
    color: var(--vb-blue);
  }
}
</style>
