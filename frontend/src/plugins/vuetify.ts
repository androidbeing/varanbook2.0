import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'

// The colours approved in specs/005-web-redesign/design.md. The same values are
// in src/design/base.css for plain CSS.
const varanTheme = {
  dark: false,
  colors: {
    primary: '#1565C0',
    'on-primary': '#FFFFFF',
    secondary: '#0B3D7A',
    'on-secondary': '#FFFFFF',
    accent: '#B0154F', // only for what is waiting or late
    'on-accent': '#FFFFFF',
    error: '#B0154F',
    warning: '#B45309',
    info: '#0B3D7A',
    success: '#1B6B3A',
    surface: '#FFFFFF',
    'on-surface': '#14233A',
    background: '#FFFFFF',
    'on-background': '#14233A',
  },
}

export default createVuetify({
  components,
  directives,
  theme: {
    defaultTheme: 'varanTheme',
    themes: { varanTheme },
  },
  defaults: {
    VBtn: { rounded: 'lg' },
    VCard: { rounded: 'lg' },
    VTextField: { rounded: 'lg' },
    VChip: { class: 'ma-1' },
  },
})
