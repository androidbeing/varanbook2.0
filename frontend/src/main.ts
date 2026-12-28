import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { VueQueryPlugin } from '@tanstack/vue-query'
import { createHead } from '@unhead/vue/client'
import router from './router'
import vuetify from './plugins/vuetify'
import '@mdi/font/css/materialdesignicons.css'
import { i18n } from './plugins/i18n'
import './design/base.css'
import App from './App.vue'
import './plugins/firebase'

const app = createApp(App)
const head = createHead()

app.use(createPinia())
app.use(router)
app.use(vuetify)
app.use(i18n)
app.use(head)
app.use(VueQueryPlugin, {
  queryClientConfig: {
    defaultOptions: {
      queries: { staleTime: 30_000, retry: 1 },
    },
  },
})

app.mount('#app')
