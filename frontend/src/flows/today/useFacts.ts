import { useI18n } from 'vue-i18n'
import type { Fact } from '@/design/FactList.vue'
import { ageOf, useDates } from '@/design/useDates'
import type { Choice, MemberOverview, Profile } from '@/types'

/** What a profile says, in words, for the centre's staff. */
export function useFacts() {
  const { t, te } = useI18n()
  const { day } = useDates()

  const option = (group: string, value: string | null | undefined) => {
    if (!value) return null
    const key = `options.${group}.${value}`
    // Older profiles may have an answer that is no longer offered.
    return te(key, 'en') ? t(key) : value
  }
  const together = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(' · ')
  const fact = (name: string, value: Fact['value']): Fact => ({ name: t(name), value })
  const placeOf = (p: Profile) => p.current_location || [p.city, p.state].filter(Boolean).join(', ')

  function phone(p: Profile, overview?: MemberOverview | null) {
    if (!p.mobile || !overview) return p.mobile
    return t(overview.phone_checked ? 'member.checked' : 'member.notChecked', { phone: p.mobile })
  }

  return {
    placeOf,
    option,

    /** The details that a member can make a choice about. */
    choices(p: Profile): Record<Choice, string | null> {
      const age = ageOf(p.date_of_birth)
      return {
        age: age === null ? null : String(age),
        height: p.height_cm ? t('person.cm', { cm: p.height_cm }) : null,
        weight: p.weight_kg ? t('person.kg', { kg: p.weight_kg }) : null,
        marital: option('marital', p.marital_status),
        education: option('qualification', p.qualification),
        income: option('income', p.income_range),
        lives_in: placeOf(p) || null,
        native_place: p.native_place,
        community: p.caste,
        religion: p.religion,
        dhosam: option('dhosam', p.dhosam),
        rashi: option('rashi', p.rashi),
        star: option('star', p.star),
      }
    },

    /** What the centre looks at before it decides. */
    toDecide(p: Profile, overview?: MemberOverview | null): Fact[] {
      const none = t('member.notAdded')
      return [
        fact('member.filledIn', p.filled_for && t(`member.filledBy.${p.filled_for}`)),
        fact(
          'member.steps',
          p.join_step == null
            ? null
            : p.join_step < 5
              ? t('member.unfinished', { step: p.join_step })
              : t('member.allSteps'),
        ),
        fact('member.mobile', phone(p, overview) ?? none),
        fact('steps.gender', option('gender', p.gender) ?? none),
        fact('steps.born', p.date_of_birth ? day(p.date_of_birth) : none),
        fact('steps.community', p.caste ?? none),
        fact('steps.livesIn', placeOf(p) || none),
        fact(
          'member.workAndEducation',
          together(option('qualification', p.qualification), p.profession) || none,
        ),
        fact('member.horoscope', p.horoscope_key ? null : none),
      ]
    },

    /** Everything, in the order of the steps in which families fill it in. */
    sections(p: Profile, overview?: MemberOverview | null) {
      const height = p.height_cm
        ? t('options.height', {
            cm: p.height_cm,
            feet: Math.floor(Math.round(p.height_cm / 2.54) / 12),
            inches: Math.round(p.height_cm / 2.54) % 12,
          })
        : null
      return [
        {
          title: t('steps.title1'),
          facts: [
            fact('member.mobile', phone(p, overview)),
            fact('steps.gender', option('gender', p.gender)),
            fact('steps.born', p.date_of_birth && day(p.date_of_birth)),
            fact('steps.height', height),
            fact('steps.marital', option('marital', p.marital_status)),
          ],
        },
        {
          title: t('member.birth'),
          facts: [
            fact('steps.motherTongue', option('motherTongue', p.mother_tongue)),
            fact('steps.community', together(p.caste, p.sub_caste)),
            fact('steps.rashi', option('rashi', p.rashi)),
            fact('steps.star', option('star', p.star)),
            fact('member.dhosam', option('dhosam', p.dhosam)),
            fact('steps.birthTime', p.time_of_birth?.slice(0, 5)),
            fact('steps.birthPlace', p.birth_place),
          ],
        },
        {
          title: t('member.family'),
          facts: [
            fact('steps.education', option('qualification', p.qualification)),
            fact('steps.work', together(p.profession, p.working_at)),
            fact('member.income', option('income', p.income_range)),
            fact('steps.livesIn', placeOf(p)),
            fact('member.father', together(p.father_name, p.father_occupation)),
            fact('member.mother', together(p.mother_name, p.mother_occupation)),
            fact('member.siblings', p.siblings_details),
          ],
        },
      ].filter((section) => section.facts.some((f) => f.value))
    },
  }
}
