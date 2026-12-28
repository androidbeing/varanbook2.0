import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { paymentsApi } from '@/api/payments'

/** What this member has paid, the newest first. */
export function usePayments() {
  const query = useQuery({ queryKey: ['payments', 'mine'], queryFn: paymentsApi.mine, staleTime: 0 })
  const last = computed(() => query.data.value?.[0])
  return {
    ...query,
    waiting: computed(() => (last.value?.status === 'waiting' ? last.value : undefined)),
    refused: computed(() => (last.value?.status === 'refused' ? last.value : undefined)),
    /** Then the proof goes by WhatsApp, as before. */
    isOldServer: computed(() => query.data.value === null),
  }
}
