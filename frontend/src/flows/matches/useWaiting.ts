import { useQuery } from '@tanstack/vue-query'
import type { Ref } from 'vue'
import { shortlistApi } from '@/api/shortlist'

/** The families who wait for this member's answer, the newest first. */
export function useWaiting(enabled: Ref<boolean> | boolean = true) {
  return useQuery({
    queryKey: ['waiting'],
    queryFn: () => shortlistApi.receivedInterests(1, 100, 'shortlisted'),
    enabled,
    staleTime: 0,
  })
}
