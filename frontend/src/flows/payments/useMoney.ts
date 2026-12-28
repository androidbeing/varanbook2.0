import { useI18n } from 'vue-i18n'

/** "₹3,000" or "₹3,000.50", from a number or a decimal number as text. */
export function rupees(amount: number | string) {
  const minimumFractionDigits = Number.isInteger(Number(amount)) ? 0 : 2
  return `₹${Number(amount).toLocaleString('en-IN', { minimumFractionDigits, maximumFractionDigits: 2 })}`
}

/** Plans in the words of the page. */
export function usePlanWords() {
  const { t } = useI18n()
  return {
    /** "Gold · 6 months" */
    named: (name: string, months: number) => t('member.planMonths', { name, n: months }, months),
    months: (n: number) => t('plan.months', { n }, n),
    /** Undefined if an older server did not say. */
    interests: (most: number | null | undefined) =>
      most === undefined
        ? undefined
        : most === null
          ? t('plan.noLimit')
          : t('plan.interests', { n: most }, most),
  }
}
