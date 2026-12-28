import { useI18n } from 'vue-i18n'

// The same rules as `_check_password` on the server.
export const passwordRules = [
  { label: 'ruleLength', test: (v: string) => v.length >= 8 },
  { label: 'ruleCase', test: (v: string) => /[A-Z]/.test(v) && /[a-z]/.test(v) },
  { label: 'ruleNumber', test: (v: string) => /\d/.test(v) },
  { label: 'ruleSymbol', test: (v: string) => /[!@#$%^&*()\-_=+[\]{}|;:,.<>?]/.test(v) },
]

export function usePasswordRules() {
  const { t } = useI18n()
  /** A field rule: true, or the first thing that is missing. */
  function strong(v: string) {
    const broken = passwordRules.find((rule) => !rule.test(v))
    return !broken || t(`password.${broken.label}`)
  }
  return { rules: passwordRules, strong }
}
