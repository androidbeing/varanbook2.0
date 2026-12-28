import type { Tenant, TenantCreate, TenantUpdate } from '@/types'
import client from './client'

/** For the platform's admin. */
export const centresApi = {
  /** Every centre, however many there are. */
  async all(): Promise<Tenant[]> {
    const found: Tenant[] = []
    for (let page = 1; ; page++) {
      const { data } = await client.get('/admin/tenants/', { params: { page, page_size: 100 } })
      found.push(...data.items)
      if (!data.items.length || found.length >= data.total) return found
    }
  },

  create(centre: TenantCreate): Promise<Tenant> {
    return client.post('/admin/tenants/', centre).then((r) => r.data)
  },

  update(id: string, changes: TenantUpdate): Promise<Tenant> {
    return client.patch(`/admin/tenants/${id}`, changes).then((r) => r.data)
  },
}
