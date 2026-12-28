import type { ProfileStatus } from '@/types'

/** The colour of each state. Rose is only for who waits for the staff. */
export const TAGS: Record<ProfileStatus, 'late' | 'good' | 'plain' | 'blue'> = {
  pending: 'late',
  active: 'good',
  suspended: 'plain',
  draft: 'plain',
  declined: 'plain',
  matched: 'blue',
}
