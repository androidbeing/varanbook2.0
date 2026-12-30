import { computed } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { centresApi } from '@/api/centres'
import type { Tenant } from '@/types'

const DAY = 86_400_000
export const daysSince = (moment: string) => Math.floor((Date.now() - new Date(moment).getTime()) / DAY)

/** The part of its member limit that a centre uses, from 0 to 1 or more. */
export const used = (centre: Tenant) => centre.active_members_count / centre.max_users
export const isNearLimit = (centre: Tenant) => used(centre) >= 0.9

export type CentreState = 'active' | 'setup' | 'off'
export function stateOf(centre: Tenant): CentreState {
  if (!centre.is_active) return 'off'
  return centre.active_members_count ? 'active' : 'setup'
}

/** Whether nobody of the staff was there for 30 days. Not known from an older server. */
export const isQuiet = (centre: Tenant) => !!centre.staff_seen_at && daysSince(centre.staff_seen_at) >= 30

export function useCentres() {
  return useQuery({ queryKey: ['centres'], queryFn: centresApi.all, staleTime: 0 })
}

/** One of them. The list has everything, and the numbers of an older server only there. */
export function useCentre(id: () => string) {
  const all = useCentres()
  return {
    centre: computed(() => all.data.value?.find((one) => one.id === id())),
    /** Still loading, or it does not exist. */
    failed: computed(() => all.isError.value || (all.isSuccess.value && !all.isFetching.value)),
    refetch: all.refetch,
  }
}

export function useRefreshCentres() {
  const queries = useQueryClient()
  return () =>
    Promise.all(['centres', 'staff', 'activity'].map((key) => queries.invalidateQueries({ queryKey: [key] })))
}
