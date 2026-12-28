import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { plansApi } from '@/api/plans'

/** The lengths that the server allows, each for one plan. */
const LENGTHS = [3, 6, 12]

export function usePlanTemplates() {
  const { data, isError, refetch } = useQuery({
    queryKey: ['plan-templates'],
    queryFn: plansApi.list,
    staleTime: 0,
  })
  return {
    plans: computed(() => data.value?.slice().sort((a, b) => a.duration_months - b.duration_months)),
    isError,
    refetch,
    /** The lengths without a plan. */
    free: computed(() =>
      data.value ? LENGTHS.filter((n) => !data.value!.some((plan) => plan.duration_months === n)) : [],
    ),
    /** An older server neither tells nor saves how many interests a plan has. */
    knowsInterests: computed(() => !data.value?.some((plan) => plan.max_interests === undefined)),
  }
}
