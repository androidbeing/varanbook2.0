import { computed, type Ref } from 'vue'
import type { LocationQuery } from 'vue-router'
import { useI18n } from 'vue-i18n'

/** What a member narrows the list to. The names are those of the server. */
export interface Filters {
  age_min: number | null
  age_max: number | null
  height_min: number | null
  height_max: number | null
  marital: string[]
  education: string[]
  lives_in: string[]
  dhosam: string[]
  same_community: boolean
  with_photo: boolean
  with_horoscope: boolean
  joined_this_month: boolean
}

export const LISTS = ['marital', 'education', 'dhosam', 'lives_in'] as const
export const ONLY = ['with_photo', 'with_horoscope', 'joined_this_month'] as const
const NUMBERS = ['age_min', 'age_max', 'height_min', 'height_max'] as const
const SWITCHES = ['same_community', ...ONLY] as const

export const noFilters = (): Filters => ({
  age_min: null,
  age_max: null,
  height_min: null,
  height_max: null,
  marital: [],
  education: [],
  lives_in: [],
  dhosam: [],
  same_community: false,
  with_photo: false,
  with_horoscope: false,
  joined_this_month: false,
})

const listed = (value: LocationQuery[string]) =>
  (Array.isArray(value) ? value : [value]).filter((v): v is string => !!v)

export function fromAddress(query: LocationQuery): Filters {
  const filters = noFilters()
  for (const name of NUMBERS) filters[name] = Number(query[name]) || null
  for (const name of LISTS) filters[name] = listed(query[name])
  for (const name of SWITCHES) filters[name] = query[name] === 'true'
  return filters
}

/** Only what is set, for the address and for the server. */
export function toAddress(filters: Filters): Record<string, string | string[]> {
  const set: Record<string, string | string[]> = {}
  for (const name of NUMBERS) if (filters[name]) set[name] = String(filters[name])
  for (const name of LISTS) if (filters[name].length) set[name] = filters[name]
  for (const name of SWITCHES) if (filters[name]) set[name] = 'true'
  return set
}

/** The filters that are on, each with its words and what is left without it. */
export function useFilterChips(filters: Ref<Filters>) {
  const { t, te } = useI18n()

  const range = (from: number | null, to: number | null) =>
    from && to ? t('filters.fromTo', { from, to }) : from ? t('filters.from', { from }) : t('filters.upTo', { to })
  const option = (group: string, value: string) =>
    te(`options.${group}.${value}`, 'en') ? t(`options.${group}.${value}`) : value
  const GROUPS = { marital: 'marital', education: 'qualification', dhosam: 'dhosam' } as const

  return computed(() => {
    const f = filters.value
    const chips: { title: string; without: Filters }[] = []
    const add = (title: string, change: Partial<Filters>) =>
      chips.push({ title, without: { ...f, ...change } })

    if (f.age_min || f.age_max) {
      add(t('filters.ages', { range: range(f.age_min, f.age_max) }), { age_min: null, age_max: null })
    }
    if (f.height_min || f.height_max) {
      const text = t('filters.heights', { range: range(f.height_min, f.height_max) })
      add(text, { height_min: null, height_max: null })
    }
    for (const name of LISTS) {
      for (const value of f[name]) {
        const word = name === 'lives_in' ? value : option(GROUPS[name], value)
        const title = name === 'dhosam' ? t('filters.dhosamIs', { value: word }) : word
        add(title, { [name]: f[name].filter((v) => v !== value) })
      }
    }
    if (f.same_community) add(t('filters.sameCommunity'), { same_community: false })
    for (const name of ONLY) if (f[name]) add(t(`filters.${name}`), { [name]: false })
    return chips
  })
}
