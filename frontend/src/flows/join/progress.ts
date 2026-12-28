import type { Profile } from '@/types'

export const STEPS = 5

/** The step to go on with, or null if nothing needs the person first. */
export function nextStep(profile: Profile | null): number | null {
  if (!profile) return 1
  if (profile.join_step != null) {
    return profile.join_step < STEPS ? profile.join_step + 1 : null
  }
  // Joined without the steps, and the centre has little to decide on yet.
  return profile.status === 'pending' && !profile.date_of_birth ? 1 : null
}

/** What the centre must know before it can decide, as a key under `steps`. */
export function basicsProblem(profile: Partial<Profile>) {
  return {
    gender: profile.gender ? undefined : 'genderMissing',
    born: bornProblem(profile.date_of_birth),
  }
}

export function bornProblem(born: string | null | undefined): string | undefined {
  if (!born) return 'bornMissing'
  const today = new Date()
  const [year, month, day] = born.split('-').map(Number)
  const hadBirthday =
    today.getMonth() + 1 > month || (today.getMonth() + 1 === month && today.getDate() >= day)
  const age = today.getFullYear() - year - (hadBirthday ? 0 : 1)
  if (age < 18) return 'tooYoung'
  return age > 80 ? 'bornWrong' : undefined
}

/** How much of what families ask for is filled in, in percent. */
export function completion(p: Profile): number {
  const parts = [
    p.date_of_birth && p.height_cm,
    p.caste,
    p.rashi && p.star,
    p.qualification && p.profession,
    p.city || p.current_location,
    p.father_name || p.mother_name,
    p.photo_keys?.length,
    p.horoscope_key,
  ]
  return Math.round((parts.filter(Boolean).length / parts.length) * 100)
}
