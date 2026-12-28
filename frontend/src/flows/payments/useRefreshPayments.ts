import { useQueryClient } from '@tanstack/vue-query'

/** Reads again whatever shows payments or plans to the staff. */
export function useRefreshPayments() {
  const queries = useQueryClient()
  return () =>
    Promise.all(
      ['payments', 'today', 'members', 'member'].map((key) => queries.invalidateQueries({ queryKey: [key] })),
    )
}
