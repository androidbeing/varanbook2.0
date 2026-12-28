import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { profilesApi } from '@/api/profiles'

/** The signed-in member's own profile. */
export function useMe() {
  const query = useQuery({ queryKey: ['my-profile'], queryFn: profilesApi.mine, staleTime: 0, retry: false })
  const status = computed(() => query.data.value?.status)
  return {
    me: query.data,
    refetchMe: query.refetch,
    hasNone: computed(() => (query.error.value as any)?.response?.status === 404),
    isUnapproved: computed(() => status.value === 'pending' || status.value === 'declined'),
    /** Whether to look for others now. If this profile did not load, the server decides. */
    mayLook: computed(() => !query.isPending.value && status.value !== 'pending' && status.value !== 'declined'),
  }
}
