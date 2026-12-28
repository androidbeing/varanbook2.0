import { useI18n } from 'vue-i18n'

const HOUR = 3_600_000
const hoursSince = (moment: string) => (Date.now() - new Date(moment).getTime()) / HOUR

/** Whatever has waited for two days or more. */
export const isLate = (since: string) => hoursSince(since) >= 48

export function ageOf(born: string | null): number | null {
  if (!born) return null
  const today = new Date()
  const [year, month, day] = born.split('-').map(Number)
  const hadBirthday =
    today.getMonth() + 1 > month || (today.getMonth() + 1 === month && today.getDate() >= day)
  return today.getFullYear() - year - (hadBirthday ? 0 : 1)
}

/** Dates and waiting times in the language of the page. */
export function useDates() {
  const { t, locale } = useI18n()

  const write = (moment: string | Date, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(`${locale.value}-IN`, options).format(new Date(moment))

  return {
    /** A moment, or a day such as "2000-08-09". */
    day: (moment: string) =>
      write(moment.length === 10 ? `${moment}T00:00` : moment, {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      }),
    moment: (moment: string) =>
      write(moment, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }),
    today: () => write(new Date(), { weekday: 'long', day: 'numeric', month: 'long' }),
    /** Such as "2 days ago". */
    since(moment: string): string {
      const hours = Math.floor(hoursSince(moment))
      if (hours < 1) return t('time.justNow')
      const days = Math.floor(hours / 24)
      return days < 1 ? t('time.hoursAgo', { n: hours }, hours) : t('time.daysAgo', { n: days }, days)
    },
    waited(since: string): string {
      const hours = Math.floor(hoursSince(since))
      if (hours < 1) return t('time.justNow')
      return hours < 24
        ? t('time.hours', { n: hours }, hours)
        : t('time.days', { n: Math.floor(hours / 24) }, Math.floor(hours / 24))
    },
  }
}

/** "Kavitha R, 26", or the name alone if the age is not known. */
export function nameAndAge(name: string, born: string | null): string {
  const age = ageOf(born)
  return age === null ? name : `${name}, ${age}`
}
