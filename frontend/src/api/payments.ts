import type { PaginatedResponse, Payment, PaymentDetail, PaymentRow, Subscription } from '@/types'
import client from './client'
import { ifKnown } from './ifKnown'
import { filesApi, profilesApi } from './profiles'

export interface Account {
  id: string
  full_name: string
  phone?: string | null
}

export type PlansShown = 'active' | 'ending' | 'ended'

export const paymentsApi = {
  /** The newest first. Null from an older server, which takes no payments. */
  mine(): Promise<Payment[] | null> {
    return ifKnown(client.get('/payments/mine').then((r) => r.data))
  },

  report(planId: string, reference: string, proofKey: string | null): Promise<Payment> {
    const body = { plan_template_id: planId, reference: reference || null, proof_key: proofKey }
    return client.post('/payments', body).then((r) => r.data)
  },

  /** Returns the key that `report` needs. */
  async uploadProof(file: File): Promise<string> {
    const { upload_url, object_key } = await profilesApi.presign({
      file_name: file.name,
      content_type: file.type,
      upload_purpose: 'payment_proof',
    })
    await filesApi.putToS3(upload_url, file)
    return object_key
  },

  /** The longest waiting first. Null from an older server. */
  waiting(page: number): Promise<PaginatedResponse<PaymentRow> | null> {
    return ifKnown(client.get('/payments', { params: { page } }).then((r) => r.data))
  },

  get(id: string): Promise<PaymentDetail> {
    return client.get(`/payments/${id}`).then((r) => r.data)
  },

  decide(id: string, decision: 'confirm' | 'refuse', note: string): Promise<Payment> {
    return client.post(`/payments/${id}/${decision}`, { note: note || null }).then((r) => r.data)
  },

  /** Every member's account, by name. */
  async accounts(): Promise<Account[]> {
    const load = (page: number) =>
      client.get('/users/members', { params: { page_size: 100, page } }).then((r) => r.data)
    const first = await load(1)
    const others = Array.from({ length: Math.ceil(first.total / 100) - 1 }, (_, i) => load(i + 2))
    const pages = [first, ...(await Promise.all(others))]
    return pages
      .flatMap((page) => page.items as Account[])
      .sort((a, b) => a.full_name.localeCompare(b.full_name))
  },

  /** An older server knows neither the names nor "ended". */
  async plans(
    status: PlansShown,
    { isOld, ...query }: { isOld: boolean; search?: string; page: number },
  ): Promise<PaginatedResponse<Subscription>> {
    const params = { ...query, status: isOld && status === 'ended' ? 'expired' : status }
    const list = await client.get('/subscriptions', { params }).then((r) => r.data)
    if (!isOld || !list.items.length) return list
    const names = new Map((await paymentsApi.accounts()).map((a) => [a.id, a.full_name]))
    return {
      ...list,
      items: list.items.map((plan: Subscription) => ({ ...plan, member_name: names.get(plan.user_id) })),
    }
  },
}
