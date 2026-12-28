import type { PlanTemplate } from '@/types'
import client from './client'

/** The plans of the whole platform, for its admin. */
export const plansApi = {
  list(): Promise<PlanTemplate[]> {
    return client.get('/admin/plan-templates/', { params: { include_inactive: true } }).then((r) => r.data)
  },
  create(plan: Omit<PlanTemplate, 'id'>): Promise<PlanTemplate> {
    return client.post('/admin/plan-templates/', plan).then((r) => r.data)
  },
  update(id: string, changes: Partial<PlanTemplate>): Promise<PlanTemplate> {
    return client.patch(`/admin/plan-templates/${id}`, changes).then((r) => r.data)
  },
}
