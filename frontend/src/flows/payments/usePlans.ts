import { useQuery } from '@tanstack/vue-query'
import { membershipApi } from '@/api/membership_plans'

/** The plans that a member can buy, with the centre's own prices. */
export function usePlans() {
  return useQuery({ queryKey: ['plans'], queryFn: membershipApi.listPlans, staleTime: 0 })
}
