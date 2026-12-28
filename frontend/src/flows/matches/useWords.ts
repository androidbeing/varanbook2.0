import { useI18n } from 'vue-i18n'
import { useFacts } from '@/flows/today/useFacts'
import { useDates } from '@/design/useDates'
import type { Choice, Match, MatchInterest, Profile } from '@/types'

/** What the pages say about someone, in short. */
export function useWords() {
  const { t } = useI18n()
  const { since } = useDates()
  const { choices } = useFacts()

  return {
    /** Such as "Engineer · Chennai · 175 cm". */
    summary(p: Profile, height = false): string {
      const place = p.city || p.current_location
      const tall = height && p.height_cm ? t('person.cm', { cm: p.height_cm }) : null
      return [p.profession, place, tall].filter(Boolean).join(' · ')
    },

    interest(interest: MatchInterest | null): string | null {
      if (!interest) return null
      if (interest.status === 'accepted') return t('person.connected')
      const time = since(interest.created_at)
      if (interest.status === 'rejected') return interest.sent ? t('person.notGoing') : null
      return t(interest.sent ? 'person.sent' : 'person.received', { time })
    },

    /** What does not fit, and what the family does not show. */
    misses({ fit, profile }: Match): string[] {
      const values = choices(profile)
      const names = (of: boolean | null) =>
        fit
          .filter((c) => c.fits === of)
          .map(({ choice }) => name(choice, of === false ? values[choice] : null))
          .join(', ')
      const name = (choice: Choice, value?: string | null) =>
        value ? t('person.choiceIs', { choice: t(`person.choice.${choice}`), value }) : t(`person.choice.${choice}`)
      const [wrong, hidden] = [names(false), names(null)]
      return [
        ...(wrong ? [t('person.doesNotFit', { list: wrong })] : []),
        ...(hidden ? [t('person.notShown', { list: hidden })] : []),
      ]
    },
  }
}
