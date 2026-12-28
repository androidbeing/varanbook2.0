import { useQuery } from '@tanstack/vue-query'
import { membershipApi } from '@/api/membership_plans'

/** The member's centre: its name, and how to reach and pay it. Pages do without it. */
export function useCentre() {
  return useQuery({ queryKey: ['payment-info'], queryFn: membershipApi.getPaymentInfo }).data
}
