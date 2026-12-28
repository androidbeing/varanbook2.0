import { createI18n } from 'vue-i18n'
import en from '@/locales/en.json'
import ta from '@/locales/ta.json'

export type Language = 'en' | 'ta'

export const languages: { code: Language; name: string }[] = [
  { code: 'ta', name: 'தமிழ்' },
  { code: 'en', name: 'English' },
]

const KEY = 'language'

function remembered(): Language {
  return localStorage.getItem(KEY) === 'ta' ? 'ta' : 'en'
}

/** Whether someone has picked a language on this device. */
export const hasChosenLanguage = () => localStorage.getItem(KEY) !== null

export const i18n = createI18n<[typeof en], Language, false>({
  legacy: false,
  locale: remembered(),
  fallbackLocale: 'en',
  messages: { en, ta },
})

document.documentElement.lang = remembered()

/** Changes the language now, and remembers it on this device. */
export function setLanguage(language: Language) {
  i18n.global.locale.value = language
  localStorage.setItem(KEY, language)
  document.documentElement.lang = language
}
