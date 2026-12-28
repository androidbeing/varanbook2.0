import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type {
  Dhosam,
  Gender,
  IncomeRange,
  MaritalStatus,
  ProfileFor,
  Qualification,
  Rashi,
  Star,
} from '@/types'

const RASHIS: Rashi[] = [
  'mesha', 'vrishabha', 'mithuna', 'karka', 'simha', 'kanya',
  'tula', 'vrishchika', 'dhanu', 'makara', 'kumbha', 'meena',
]
const STARS: Star[] = [
  'ashwini', 'bharani', 'krittika', 'rohini', 'mrigashira', 'ardra', 'punarvasu',
  'pushya', 'ashlesha', 'magha', 'purva_phalguni', 'uttara_phalguni', 'hasta',
  'chitra', 'swati', 'vishakha', 'anuradha', 'jyeshtha', 'moola', 'purva_ashadha',
  'uttara_ashadha', 'shravana', 'dhanishtha', 'shatabhisha', 'purva_bhadrapada',
  'uttara_bhadrapada', 'revati',
]
const QUALIFICATIONS: Qualification[] = [
  'below_10th', 'sslc', 'hsc', 'diploma', 'bachelor', 'master', 'doctorate',
  'professional', 'other',
]
const INCOMES: IncomeRange[] = [
  'below_2l', '2_to_5l', '5_to_10l', '10_to_20l', '20_to_50l', 'above_50l',
]
// Stored as these English words, which the present pages also use.
const LANGUAGES = [
  'Tamil', 'Telugu', 'Kannada', 'Malayalam', 'Hindi', 'English', 'Marathi',
  'Bengali', 'Gujarati', 'Punjabi', 'Others',
]

/** The answers to choose from, in the language of the page. */
export function useOptions() {
  const { t } = useI18n()
  const list = <T extends string>(group: string, values: T[]) =>
    computed(() => values.map((value) => ({ value, title: t(`options.${group}.${value}`) })))

  const heights = computed(() =>
    Array.from({ length: 81 }, (_, i) => {
      const cm = 120 + i
      const inches = Math.round(cm / 2.54)
      const title = t('options.height', { cm, feet: Math.floor(inches / 12), inches: inches % 12 })
      return { value: cm, title }
    }),
  )

  return {
    filledFor: list<ProfileFor>('filledFor', ['self', 'daughter', 'son', 'relative']),
    gender: list<Gender>('gender', ['female', 'male']),
    marital: list<MaritalStatus>('marital', [
      'never_married', 'divorced', 'widowed', 'awaiting_divorce',
    ]),
    rashi: list('rashi', RASHIS),
    star: list('star', STARS),
    qualification: list('qualification', QUALIFICATIONS),
    income: list('income', INCOMES),
    dhosam: list<Dhosam>('dhosam', ['none', 'chevvai', 'rahu', 'kethu']),
    motherTongue: list('motherTongue', LANGUAGES),
    heights,
  }
}
