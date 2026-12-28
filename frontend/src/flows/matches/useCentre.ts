import { useQuery } from '@tanstack/vue-query'
import { membershipApi } from '@/api/membership_plans'
import type { TenantPaymentInfo } from '@/types'

/** The member's centre: its name, and how to reach and pay it. Pages do without it. */
export function useCentre() {
  return useQuery({ queryKey: ['payment-info'], queryFn: membershipApi.getPaymentInfo }).data
}

/** Writes to the centre, or calls it if it has no WhatsApp. */
export function linkToCentre(centre: TenantPaymentInfo | undefined, message: string): string | null {
  const { payment_whatsapp: whatsapp, contact_number: phone } = centre ?? {}
  if (whatsapp) {
    return `https://wa.me/${whatsapp.replace(/\D/g, '')}?text=${encodeURIComponent(message)}`
  }
  return phone ? `tel:${phone}` : null
}
