import type { CentrePackage, Tenant } from '@/types'
import { toPhone } from '@/flows/join/phone'

/** What is typed about a centre. */
export interface CentreValues {
  name: string
  slug: string
  contact_person: string
  contact_number: string
  contact_email: string
  address: string
  pin: string
}

export interface PackageValues {
  plan: CentrePackage
  members: string
  staff: string
}

/** Null lets the platform's admin choose the limits. */
export const PACKAGES: Record<CentrePackage, { members: number; staff: number } | null> = {
  starter: { members: 200, staff: 1 },
  growth: { members: 500, staff: 3 },
  enterprise: null,
}

export const valuesOf = (centre?: Tenant): CentreValues => ({
  name: centre?.name ?? '',
  slug: centre?.slug ?? '',
  contact_person: centre?.contact_person ?? '',
  contact_number: centre?.contact_number ?? '',
  contact_email: centre?.contact_email ?? '',
  address: centre?.address ?? '',
  pin: centre?.pin ?? '',
})

export const packageOf = (centre?: Tenant): PackageValues => ({
  plan: centre?.plan ?? 'growth',
  members: String(centre?.max_users ?? PACKAGES.growth!.members),
  staff: String(centre?.max_admins ?? PACKAGES.growth!.staff),
})

const isBetween = (text: string, least: number, most: number) =>
  /^\d+$/.test(text.trim()) && Number(text) >= least && Number(text) <= most

/** The fields that are not right yet, with the same rules as the server. */
export function wrongFields(values: CentreValues): Set<keyof CentreValues> {
  const isRight: Record<keyof CentreValues, boolean> = {
    name: values.name.trim().length >= 2,
    slug: /^[a-z0-9][a-z0-9-]{1,98}[a-z0-9]$/.test(values.slug),
    contact_person: values.contact_person.trim().length >= 2,
    contact_number: !!toPhone(values.contact_number),
    contact_email: /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.contact_email.trim()),
    address: true,
    pin: /^\d{6}$/.test(values.pin.trim()),
  }
  return new Set((Object.keys(isRight) as (keyof CentreValues)[]).filter((name) => !isRight[name]))
}

export function wrongLimits(values: PackageValues): Set<'members' | 'staff'> {
  const wrong = new Set<'members' | 'staff'>()
  if (!isBetween(values.members, 10, 100_000)) wrong.add('members')
  if (!isBetween(values.staff, 1, 500)) wrong.add('staff')
  return wrong
}

export const centreToSend = (values: CentreValues) => ({
  name: values.name.trim(),
  contact_person: values.contact_person.trim(),
  contact_number: toPhone(values.contact_number)!,
  contact_email: values.contact_email.trim(),
  address: values.address.trim(),
  pin: values.pin.trim(),
})

export const packageToSend = (values: PackageValues) => ({
  plan: values.plan,
  max_users: Number(values.members),
  max_admins: Number(values.staff),
})

/** "Sri Murugan Matrimony" becomes "sri-murugan-matrimony". Tamil letters leave nothing. */
export const slugFrom = (name: string) =>
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60)
